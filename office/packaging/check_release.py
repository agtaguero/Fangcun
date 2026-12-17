"""Exercise the shipped artifact. All desktop files, user data and downloads are temporary."""

import argparse
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request


def check(image, captures):
    from playwright.sync_api import sync_playwright, expect
    from openpyxl import load_workbook

    network = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with tempfile.TemporaryDirectory(prefix="fc-launch-") as tmp:
        root = Path(tmp)
        exe = root / "方寸 Office.AppImage"
        import shutil

        shutil.copy2(image, exe)
        tools = root / "bin"
        tools.mkdir()
        # Capture the application URL instead of touching the user's browser session.
        opener = tools / "xdg-open"
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/opened"\n')
        opener.chmod(0o700)
        env = dict(
            HOME=tmp,
            LANG="C",
            XDG_RUNTIME_DIR=tmp,
            XDG_DATA_HOME=tmp + "/data",
            PATH=str(tools) + ":/usr/bin:/bin",
        )

        def run(*args):
            p = subprocess.run(
                [exe, *args], cwd=root, env=env, capture_output=True, timeout=90
            )
            assert p.returncode == 0, p.stderr[-1000:]
            return p.stdout.decode()

        assert "2.0.0" in run("--version")
        assert "2.0.0" in run("--appimage-extract-and-run", "--version")
        run("--install-desktop")
        link = root / "data/applications/io.fangcun.Office.desktop"
        assert str(exe) in link.read_text()
        subprocess.run(["desktop-file-validate", link], check=True)
        run("--remove-desktop")
        assert not link.exists()
        print("Version, forced extraction, menu install and remove OK", flush=True)
        (root / "输入.txt").write_text(" 行一\n行一\n\n行二\n")
        run("cli", "--tool", "file_lines", "输入.txt")
        assert (root / "results/输入.txt").read_text() == "行一\n行二\n"
        assert (root / "输入.txt").read_text().startswith(" ")
        print("CLI with Chinese relative paths OK", flush=True)
        with socket.socket() as busy:
            try:
                busy.bind(("127.0.0.1", 3000))
                busy.listen()
            except OSError:
                pass
            log = (root / "log").open("wb")
            child = subprocess.Popen(
                [exe], cwd=root, env=env, stdout=log, stderr=log, start_new_session=True
            )
            try:
                for _ in range(300):
                    if (root / "opened").exists():
                        break
                    if child.poll() is not None:
                        break
                    time.sleep(0.1)
                assert (root / "opened").exists(), (root / "log").read_bytes()[-1200:]
                url = (root / "opened").read_text().strip()
                assert (
                    url.startswith("http://127.0.0.1:")
                    and url != "http://127.0.0.1:3000/"
                )
                print("Desktop browser dispatch and port fallback OK", url, flush=True)
                assert url in run("--no-browser")
                catalog = json.load(network.open(url + "api/tools", timeout=10))
                assert (
                    catalog["desktop"]
                    and len(catalog["tools"]) == 47
                    and catalog["media"]
                )
                assert {"eng", "chi_sim"} <= set(catalog["ocr"])
                notices = network.open(url + "licenses", timeout=10).read()
                assert all(
                    item in notices
                    for item in [b"Tesseract", b"FFmpeg", b"uruntime", b"Python"]
                )
                print("Bundled engines, reuse and notices OK", flush=True)
                with sync_playwright() as p:
                    browser = p.chromium.launch(
                        executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium")
                    )
                    page = browser.new_page(viewport={"width": 1440, "height": 970})
                    page.set_default_timeout(30000)
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(url)
                    page.wait_for_selector(".tool")
                    if captures:
                        page.screenshot(path=captures / "desktop.png")
                    page.locator("[data-id=sheet_reconcile]").first.click()
                    page.click("#sample")
                    page.wait_for_selector(".fileline")
                    expect(page.locator("#panel")).to_contain_text(
                        "A001", timeout=20000
                    )
                    page.locator("[data-key=trace]").check()
                    if captures:
                        page.screenshot(path=captures / "input.png")
                    page.click("#run")
                    page.wait_for_selector("#download")
                    expect(page.locator("#panel")).to_contain_text(
                        "A002", timeout=20000
                    )
                    expect(page.locator("#rollup")).to_contain_text("81", timeout=20000)
                    if captures:
                        page.screenshot(path=captures / "result.png")
                    with page.expect_download() as download:
                        page.click("#download")
                    with download.value.path().open("rb") as src:
                        workbook = load_workbook(src)
                        assert (
                            len(workbook.sheetnames) == 4
                            and workbook["差异明细"].max_row == 5
                        )
                        assert "异常定位" in workbook.sheetnames
                    page.click("#close")
                    page.set_viewport_size({"width": 390, "height": 844})
                    if captures:
                        page.screenshot(path=captures / "mobile.png")
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    )
                    page.set_viewport_size({"width": 1440, "height": 970})
                    page.locator('a[href="/station"]').last.click()
                    page.wait_for_selector("#demo")
                    if captures:
                        page.screenshot(path=captures / "station-initial.png")
                    page.click("#demo")
                    page.locator("#detail").get_by_text("查看任务").click()
                    download_link = page.locator(
                        '#queue a[href*="/api/station/result/"]'
                    ).first
                    expect(download_link).to_be_visible(timeout=45000)
                    with page.expect_download() as dl:
                        download_link.click()
                    with dl.value.path().open("rb") as src:
                        demo = load_workbook(src)
                        assert tuple(demo["差异明细"].values)[1][0] == "A002"
                        demo.close()
                    page.locator('[data-page="overview"]').first.click()
                    expect(page.locator("#quickRules")).to_contain_text("订单与结算")
                    page.mouse.move(2, 2)
                    if captures:
                        page.screenshot(path=captures / "station.png")
                    page.goto(url)
                    page.locator('a[href="/privacy/"]').first.click()
                    page.click("#textExample")
                    page.click("#redact")
                    expect(page.locator("#textSave")).to_be_enabled(timeout=20000)
                    clean = page.locator("#cleanText").input_value()
                    assert clean and "sample@example.invalid" not in clean
                    if captures:
                        page.screenshot(path=captures / "privacy.png")
                    print(
                        "Station demo download and integrated privacy form OK",
                        flush=True,
                    )
                    page.goto(url)
                    page.wait_for_selector(".tool")
                    page.click("#about")
                    page.once("dialog", lambda d: d.accept())
                    page.click("#quit")
                    expect(page.locator("#modalTitle")).to_contain_text("方寸已退出")
                    assert not errors, errors
                    browser.close()
                assert child.wait(timeout=40) == 0
                print("Real workbook roundtrip, previews and quit OK", flush=True)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGTERM)
                    child.wait(timeout=15)
                log.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("image", type=Path)
    p.add_argument("--captures", type=Path)
    args = p.parse_args()
    if args.captures:
        args.captures.mkdir(exist_ok=True, parents=True)
    check(args.image.resolve(), args.captures)
