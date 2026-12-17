from playwright.sync_api import sync_playwright
import os
from openpyxl import load_workbook
from pypdf import PdfReader
import json

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"), headless=True)
    page = b.new_page(viewport={"width": 1380, "height": 960})
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda ex: errors.append(str(ex)))
    page.on("console", lambda msg: print("console", msg.text) if msg.type == "error" else None)
    page.goto("http://127.0.0.1:" + os.getenv("PORT", "3000") + "/")
    page.wait_for_selector(".tool")

    def click(selector):
        page.locator(selector).first.click()

    def run():
        click("#run")
        page.wait_for_selector("#download,#alert:not([hidden])", timeout=50000)
        assert page.locator("#download").count(), page.locator("#alert").inner_text()
        with page.expect_download() as dl:
            click("#download")
        return dl.value.path()

    click("#try")
    page.wait_for_selector(".fileline")
    assert len(PdfReader(run()).pages) == 2
    click("#close")
    click("[data-star=sheet_reconcile]")
    click("[data-tab=star]")
    click("[data-id=sheet_reconcile]")
    click("#sample")
    page.wait_for_selector(".fileline")
    download = run()
    with download.open("rb") as f:
        wb = load_workbook(f)
        print(wb.sheetnames)
        assert len(wb.sheetnames) == 3
    click("#close")
    click("#create")
    click("dialog [data-id=file_merge]")
    page.select_option("#more", "file_lines")
    click("#save")
    page.fill("#flowName", "测试工作流")
    click("#saveNow")
    click("#close")
    click("[data-tab=flow]")
    with page.expect_download() as dl:
        click('[data-export="0"][data-saved=true]')
    path = dl.value.path()
    assert len(json.loads(path.read_text())["steps"]) == 2
    page.reload()
    click("[data-tab=flow]")
    click('[data-open="0"][data-saved=true]')
    page.set_input_files("#picker", ["static/examples/a.txt", "static/examples/b.txt"])
    assert "方寸项目周报" in run().read_text()
    click("#close")
    page.fill("#q", "转 GIF")
    click("[data-id=media_gif]")
    click("#sample")
    page.wait_for_selector(".fileline")
    assert run().read_bytes().startswith(b"GIF")
    click("#close")
    print("desktop checks passed", errors)
    assert not errors
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto("http://127.0.0.1:" + os.getenv("PORT", "3000") + "/")
    page.wait_for_selector(".tool")
    click("#menu")
    click("[data-tab=img]")
    click("[data-id=img_ocr]")
    click("#sample")
    page.wait_for_selector(".fileline")
    assert page.evaluate(
        'document.documentElement.scrollWidth<=innerWidth && document.querySelector("dialog").scrollWidth<=innerWidth'
    )
    text = run().read_text()
    assert "90.00" in text, text
    print("mobile passed", errors)
    assert not errors
    click("#close")
    if os.getenv("ALL_SAMPLES") == "1":
        page.set_viewport_size({"width": 1340, "height": 890})
        catalog = page.evaluate("fetch('/api/tools').then(r=>r.json())")
        for tool in catalog["tools"]:
            page.fill("#q", tool["id"])
            click("[data-id=" + tool["id"] + "]")
            click("#sample")
            page.wait_for_selector(".fileline")
            assert run().stat().st_size > 0
            click("#close")
            print("OK", tool["id"], flush=True)
        assert not errors
    b.close()
