"""Linux desktop launcher for the read-only Fangcun AppImage."""

import argparse
import errno
import fcntl
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser

from version import VERSION

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"


def desktop_entry(install):
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    target = home / "applications/io.fangcun.Office.desktop"
    brand = home / "icons/hicolor/scalable/apps/io.fangcun.Office.svg"
    if not install:
        for item in (target, brand):
            item.unlink(missing_ok=True)
        print("已移除方寸菜单入口，原软件和用户数据不变。")
        return
    source = os.environ.get("APPIMAGE")
    if not source or not Path(source).is_file():
        raise ValueError("请使用 AppImage 安装菜单入口。")
    path = str(Path(source).resolve())
    if any(c in path for c in '\n\r"\\$`%'):
        raise ValueError("请把 AppImage 移至不含特殊符号的路径后重试。")
    for item in (target, brand):
        item.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "static/logo.svg", brand)
    target.write_text(
        "[Desktop Entry]\nType=Application\nName=方寸办公工具箱\n"
        "Comment=本地批量处理表格、文档、图片、文件和音视频\n"
        f'Exec="{path}"\nIcon=io.fangcun.Office\nCategories=Office;\nTerminal=false\n'
        "StartupNotify=false\n",
        encoding="utf-8",
    )
    print(f"已安装菜单入口 {target}。移动 AppImage 后请重新安装。")


def listener(preferred):
    for port in (
        [preferred] if preferred is not None else [3000, 43120, 43121, 43122, 0]
    ):
        sock = socket.socket()
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((HOST, port))
            sock.listen(64)
            return sock
        except OSError as exc:
            sock.close()
            if exc.errno != errno.EADDRINUSE or preferred is not None:
                raise


def open_browser(url):
    try:
        if shutil.which("xdg-open"):
            # Use the desktop's own browser and native library search path.
            env = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(
                    ("APPIMAGE", "URUNTIME", "PYTHON", "TESSDATA", "APPDIR")
                )
            }
            env["PATH"] = env.pop("FANGCUN_SYSTEM_PATH", os.defpath)
            opened = subprocess.run(
                ["xdg-open", url],
                cwd=Path.home(),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
            if opened.returncode == 0:
                return
        if webbrowser.open(url, new=2):
            return
    except (OSError, subprocess.SubprocessError, webbrowser.Error):
        pass
    print("请用本机浏览器访问 " + url, flush=True)


def serve(options):
    import uvicorn
    from app import app

    page = "station" if options.station else "privacy/" if options.privacy else ""

    base = (
        Path(
            os.environ.get("XDG_RUNTIME_DIR")
            or os.environ.get("XDG_CACHE_HOME")
            or Path.home() / ".cache"
        )
        / "fangcun"
    )
    base.mkdir(exist_ok=True, parents=True, mode=0o700)
    lock = base / (
        "desktop-v2-"
        + (str(options.port) if options.port is not None else "default")
        + ".lock"
    )
    with lock.open("a+", encoding="ascii") as session:
        try:
            fcntl.flock(session.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Never open a URL read verbatim from disk.
            for _ in range(50):
                session.seek(0)
                port = session.read(8)
                if port.isdecimal() and 0 < int(port) < 65536:
                    url = f"http://{HOST}:{port}/{page}"
                    print("复用运行中的方寸 " + url, flush=True)
                    if not options.no_browser:
                        open_browser(url)
                    return
                time.sleep(0.1)
            raise ValueError("已有实例正在启动，请稍后再试。") from None
        session.truncate(0)
        with listener(options.port) as sock:
            port = sock.getsockname()[1]
            url = f"http://{HOST}:{port}/{page}"
            config = uvicorn.Config(
                app,
                host=HOST,
                port=port,
                access_log=False,
                log_level="warning",
                proxy_headers=False,
                ws="none",
            )
            server = uvicorn.Server(config)

            def shutdown():
                server.should_exit = True

            app.state.quit = shutdown

            def announce():
                for _ in range(200):
                    if server.started:
                        session.write(str(port))
                        session.flush()
                        print(f"方寸办公工具箱 {VERSION}  {url}", flush=True)
                        if not options.no_browser:
                            open_browser(url)
                        return
                    time.sleep(0.05)

            threading.Thread(target=announce, daemon=True).start()
            try:
                server.run(sockets=[sock])
            finally:
                app.state.quit = None
                session.truncate(0)


def main():
    os.umask(0o077)
    if len(sys.argv) > 1 and sys.argv[1] in ("cli", "--cli"):
        import cli

        del sys.argv[1]
        cli.main()
        return
    parser = argparse.ArgumentParser(
        description="方寸办公工具箱。使用 cli --list 列出批处理工具。"
    )
    parser.add_argument(
        "--version", action="version", version="方寸办公工具箱 " + VERSION
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="只启动服务并打印本机地址"
    )
    parser.add_argument("--port", type=int, help="指定端口，0 表示动态分配")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--install-desktop", action="store_true", help="添加当前用户应用菜单入口"
    )
    actions.add_argument(
        "--remove-desktop", action="store_true", help="仅移除应用菜单入口"
    )
    actions.add_argument(
        "--self-test", action="store_true", help="运行全部内置示例与工作流"
    )
    actions.add_argument("--licenses", action="store_true", help="列出第三方许可")
    actions.add_argument("--station", action="store_true", help="直接打开自动化工作站")
    actions.add_argument(
        "--privacy", action="store_true", help="直接打开隐私脱敏工具箱"
    )
    options = parser.parse_args()
    if options.port is not None and not 0 <= options.port <= 65535:
        parser.error("端口必须在 0 到 65535 之间。")
    try:
        if options.install_desktop or options.remove_desktop:
            desktop_entry(options.install_desktop)
        elif options.self_test:
            runpy.run_path(str(ROOT / "tests/smoke.py"), run_name="__main__")
        elif options.licenses:
            print((ROOT / "NOTICES.txt").read_text(encoding="utf8"))
        else:
            serve(options)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
