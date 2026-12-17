"""Build a relocatable type-2 AppImage, pin inputs, and collect legal notices."""

import argparse
import email
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from version import VERSION

FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
FONT_NOTICE = Path("/usr/share/doc/fonts-noto-cjk/copyright")
LIB = Path("usr/python/lib/python3.12")
APP = Path("usr/lib/fangcun")


def check(path, digest):
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"缺少文件或校验失败：{path}。请检查固定版本的输入文件。")


def fetch(cache, download):
    cache.mkdir(parents=True, exist_ok=True)
    for line in (HERE / "inputs.tsv").read_text().splitlines():
        name, digest, url = line.split()
        path = cache / name
        if download and not path.exists():
            subprocess.run(
                ["curl", "-fsSL", "--retry", "2", url, "-o", str(path)], check=True
            )
        check(path, digest)
    if download:
        for f in ["unsq-src.tar.gz", "sqfuse-src.tar.gz"]:
            with tarfile.open(cache / f) as source:
                source.extractall(cache, filter="data")
        subprocess.run(
            [sys.executable, str(HERE / "fetch_runtime_sources.py"), str(cache)],
            check=True,
        )
    for line in (HERE / "runtime-libraries.sha256").read_text().splitlines():
        digest, key = line.split()
        check(cache / "sources" / key, digest)


def python_tree(cache, build, folder, wheels):
    with tarfile.open(cache / "python.tar.gz") as bundle:
        bundle.extractall(build, filter="data")
    base = build / "python"
    binary = folder / "usr/python/bin/python3.12"
    binary.parent.mkdir(parents=True)
    shutil.copy2(base / "bin/python3.12", binary)
    shutil.copytree(
        base / "lib/python3.12",
        folder / LIB,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            "_tkinter.*",
            "_dbm.*",
            "tkinter",
            "idlelib",
            "turtledemo",
            "site-packages",
            "ensurepip",
            "test",
            "venv",
            "config-3.12*",
            "_curses*",
            "readline.*",
        ),
    )
    target = folder / LIB / "site-packages"
    subprocess.run(
        [
            str(base / "bin/python3.12"),
            "-I",
            "-m",
            "pip",
            "install",
            "--no-compile",
            "--no-index",
            "--find-links",
            str(wheels),
            "--require-hashes",
            "--only-binary=:all:",
            "--target",
            str(target),
            "-r",
            str(HERE / "linux-x86_64.lock"),
        ],
        check=True,
    )
    if (target / "bin").is_dir():
        shutil.rmtree(target / "bin")
    subprocess.run(
        [
            str(binary),
            "-I",
            "-B",
            "-c",
            "import fastapi, uvicorn, pydantic, openpyxl, pypdf, pypdfium2, docx, sqlite3; from PIL import Image, ImageFont",
        ],
        check=True,
    )


def notice_bundle(folder, cache, build):
    parts = [
        f"""方寸办公工具箱 {VERSION} · Linux x86_64
程序在本机处理所选文件。第三方组件版权和许可各自独立。
发行时请一并提供附带的开源组件对应源码与构建说明。
FFmpeg、ffprobe、Tesseract 作为独立程序调用。
Python 3.12.16 来自 Astral python-build-standalone 20261211。
AppImage 采用 uruntime 0.8.5，内含 squashfuse 0.6.5 和 unsquashfs 4.7.5。
下列清单含部分上游项目附带的可选依赖声明，实际安装请以镜像内文件为准。
"""
    ]

    def add(label, data):
        parts.append(f"\n\n==== {label} ====\n" + data.decode("utf-8", "replace"))

    for name in ["inputs.tsv", "linux-x86_64.lock", "runtime-libraries.sha256"]:
        add(name, (HERE / name).read_bytes())
    add("Noto Sans CJK", FONT_NOTICE.read_bytes())
    add("Python", (folder / LIB / "LICENSE.txt").read_bytes())
    for p in sorted((folder / LIB / "site-packages").glob("*.dist-info")):
        meta = email.message_from_bytes((p / "METADATA").read_bytes())
        parts.append("\n" + meta["Name"] + " " + meta["Version"] + "\n")
        for file in sorted(p.rglob("*")):
            if file.is_file() and any(
                k in str(file.relative_to(p)).lower()
                for k in ("licen", "copying", "notice", "authors")
            ):
                add(str(file.relative_to(p.parent)), file.read_bytes())
    for path in [
        folder / APP / "tessdata",
        folder / "usr/media/licenses",
        folder / "usr/ocr/licenses",
    ]:
        for f in sorted(path.rglob("*")):
            if f.is_file() and f.suffix != ".traineddata":
                add(str(f.relative_to(folder)), f.read_bytes())
    sources = [
        cache / f
        for f in (
            "pbs.tar.gz",
            "uruntime-source.tar.gz",
            "sqfuse-src.tar.gz",
            "unsq-src.tar.gz",
            "squashfs-tools-4.7.5.tar.gz",
            "squashfuse-0.6.5.tar.gz",
        )
    ]
    for archive in sources + sorted((cache / "sources").glob("*.tar.gz")):
        with tarfile.open(archive) as z:
            for item in z:
                key = Path(item.name)
                if (
                    item.isfile()
                    and len(key.parts) == 2
                    and key.name.lower().startswith(
                        ("license", "licence", "copying", "copyright", "notice")
                    )
                ):
                    add(item.name, z.extractfile(item).read())
    notice = folder / APP / "NOTICES.txt"
    notice.write_text("".join(parts), encoding="utf8")
    return notice


def package(args, work):
    folder = work / "Fangcun.AppDir"
    folder.mkdir()
    cache = args.cache
    python_tree(cache, work, folder, args.wheels)
    app = folder / APP
    app.mkdir(parents=True)
    for f in [
        "version.py",
        "app.py",
        "engine.py",
        "cli.py",
        "launcher.py",
        "workspace_api.py",
        *sorted(p.name for p in ROOT.glob("station*.py")),
        "tests/smoke.py",
    ]:
        (app / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, app / f)
    for name in ["plugins", "static", "tessdata"]:
        shutil.copytree(
            ROOT / name,
            app / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".*", "*.bak"),
        )
    # The privacy toolbox is also usable as a standalone source project.
    privacy = ROOT.parent / "privacy"
    if not (privacy / "app.py").is_file():
        privacy = ROOT / "privacy"
    shutil.copytree(
        privacy / "static",
        app / "privacy/static",
        ignore=shutil.ignore_patterns(".*", "*.bak"),
    )
    for file in privacy.glob("*.py"):
        shutil.copy2(file, app / "privacy" / file.name)
    for name, path, commands in [
        ("media", args.media, ["ffmpeg", "ffprobe"]),
        ("ocr", args.ocr, ["tesseract"]),
    ]:
        for cmd in commands:
            if not (path / "bin" / cmd).is_file():
                raise SystemExit(f"缺少 {path}/bin/{cmd}")
        if not any((path / "licenses").rglob("*")):
            raise SystemExit(f"缺少 {name} 许可证")
        shutil.copytree(path, folder / "usr" / name)
    (app / "fonts").mkdir()
    shutil.copy2(FONT, app / "fonts" / FONT.name)
    shutil.copy2(HERE / "AppRun", folder / "AppRun")
    shutil.copy2(
        HERE / "io.fangcun.Office.desktop", folder / "io.fangcun.Office.desktop"
    )
    shutil.copy2(app / "static/logo.svg", folder / "io.fangcun.Office.svg")
    (folder / ".DirIcon").symlink_to("io.fangcun.Office.svg")
    (folder / "usr/bin").mkdir()
    (folder / "usr/bin/fangcun").symlink_to("../../AppRun")
    py = str(folder / "usr/python/bin/python3.12")
    # Emit the registry from the actual bundled modules.
    subprocess.run(
        [
            py,
            "-I",
            "-B",
            "-c",
            "import json,sys; sys.path.insert(0, sys.argv[1]); import engine, app, station, privacy.app; "
            'assert len(engine.TOOLS)==47; engine.manifest.write_text(json.dumps(engine.TOOLS,ensure_ascii=False),encoding="utf8")',
            str(app),
        ],
        check=True,
    )
    subprocess.run(
        [
            py,
            "-I",
            "-m",
            "compileall",
            "-q",
            "-j",
            "1",
            "--invalidation-mode",
            "unchecked-hash",
            "-s",
            str(folder),
            "-p",
            "/",
            str(folder / LIB),
            str(app),
        ],
        check=True,
    )
    notice = notice_bundle(folder, cache, work)
    for p in [folder, *folder.rglob("*")]:
        if not p.is_symlink():
            p.chmod(
                0o755
                if p.is_dir() or (p.stat().st_mode & 0o111) or p.name == "AppRun"
                else 0o644
            )
    subprocess.run([str(folder / "AppRun"), "--version"], check=True)
    tool = work / "appimagetool"
    shutil.copyfile(cache / "appimagetool", tool)
    tool.chmod(0o700)
    subprocess.run(
        [str(tool), "--appimage-extract", "usr/bin/mksquashfs"],
        cwd=work,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    fs = work / "image.sqfs"
    subprocess.run(
        [
            str(work / "squashfs-root/usr/bin/mksquashfs"),
            str(folder),
            str(fs),
            "-noappend",
            "-no-xattrs",
            "-comp",
            "zstd",
            "-Xcompression-level",
            "13",
            "-b",
            "256K",
            "-all-root",
            "-processors",
            "2",
            "-no-progress",
            "-quiet",
        ],
        check=True,
    )
    target = args.output / f"Fangcun-{VERSION}-x86_64.AppImage"
    partial = target.with_suffix(".partial")
    with partial.open("wb") as out:
        for f in (cache / "uruntime", fs):
            with f.open("rb") as src:
                shutil.copyfileobj(src, out)
    partial.chmod(0o755)
    partial.replace(target)
    shutil.copy2(notice, args.output / "THIRD-PARTY-NOTICES.txt")
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--wheels", type=Path, required=True)
    p.add_argument("--media", type=Path, required=True)
    p.add_argument("--ocr", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--download", action="store_true")
    args = p.parse_args()
    for k, v in vars(args).items():
        if isinstance(v, Path):
            setattr(args, k, v.resolve())
    fetch(args.cache, args.download)
    args.output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="fangcun-build-") as tmp:
        package(args, Path(tmp))


if __name__ == "__main__":
    main()
