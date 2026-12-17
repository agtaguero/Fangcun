"""Browser checks for sheet setup, downloadable previews and desktop controls."""

import base64
import os
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:" + os.getenv("PORT", "3000")
SAMPLES = Path(__file__).resolve().parents[1] / "static" / "examples"


def workbook(name, headers, sheet):
    stream = BytesIO()
    book = Workbook()
    book.active.append(headers)
    book.active.append(["A001", "100.00"])
    second = book.create_sheet(sheet)
    second.append(headers)
    second.append(["A003", "100.00"])
    book.save(stream)
    return {"name": name + ".xlsx", "mimeType": "application/octet-stream", "buffer": stream.getvalue()}


def check():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"))
        page = browser.new_page(viewport={"width": 1366, "height": 800})
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        if os.getenv("CHECK_VISUAL"):
            page.on("pageerror", lambda exc: print("Error", str(exc), flush=True))
            page.on("response", lambda r: print("API", r.url, r.status, flush=True) if "/api/" in r.url else None)
        page.goto(BASE)
        page.wait_for_selector(".tool")

        def shot(name):
            if os.getenv("CHECK_VISUAL"):
                print(name + " " + base64.b64encode(page.screenshot()).decode("ascii"), flush=True)

        def fits():
            for selector in ("html", "#box", "#panel"):
                assert page.locator(selector).evaluate(
                    "el => el.scrollWidth <= el.clientWidth + 1"
                ), selector

        def open_tool(tool):
            page.locator(f"[data-id={tool}]").first.click()

        def option(key):
            return page.locator(f"#option-0-{key}")

        def run():
            page.click("#run")
            page.wait_for_selector("#download,#alert:not([hidden])", timeout=50000)
            assert page.locator("#download").count(), page.locator("#alert").inner_text()

        page.click("#about")
        expect(page.locator(".app-info")).to_contain_text("2.0.0")
        expect(page.locator("a[href='/licenses']")).to_be_visible()
        if not page.evaluate("fetch('/api/tools').then(r => r.json()).then(x => x.desktop)"):
            expect(page.locator("#quit")).to_have_count(0)
        fits()
        page.click("#close")
        open_tool("sheet_reconcile")
        page.set_input_files("#picker", [SAMPLES / "a.csv", SAMPLES / "b.csv"])
        page.wait_for_selector("#inputPreview table,.preview-warning,#alert:not([hidden])",timeout=35000)
        if page.locator(".preview-warning").count():
            raise AssertionError(page.locator(".preview-warning").text_content())
        expect(page.locator("#inputPreview tbody tr")).to_have_count(6, timeout=20000)
        expect(option("left_key")).to_have_value("订单号", timeout=20000)
        expect(option("right_amount")).to_have_value("金额")
        fits()
        shot("input")
        page.select_option("#showSource", "1")
        expect(page.locator("#inputPreview table")).to_contain_text("228.00")
        page.click("#countOnly")
        expect(option("left_amount")).to_have_value("")
        page.click("#useAmounts")
        expect(option("right_amount")).to_have_value("金额")
        option("trace").check()
        run()
        expect(page.locator("#rollup")).to_contain_text("81", timeout=20000)
        expect(page.locator("#resultTable tbody tr")).to_have_count(4)
        fits()
        shot("result")
        page.select_option("#resultSheet", "全部明细")
        expect(page.locator("#resultTable tbody tr")).to_have_count(6, timeout=20000)
        page.set_viewport_size({"width": 375, "height": 812})
        fits()
        shot("narrow-result")
        page.click("#back")
        expect(option("right_amount")).to_have_value("金额")
        fits()
        shot("narrow-input")
        page.click("#clear")
        page.set_viewport_size({"width": 1366, "height": 800})
        page.click("#close")
        open_tool("sheet_reconcile")
        page.set_input_files("#picker", [
            workbook("左表", ["订单编号", "订单金额"], "左记录"),
            workbook("右表", ["交易单号", "到账金额"], "右记录"),
        ])
        expect(option("left_key")).to_have_value("订单编号", timeout=20000)
        expect(option("right_key")).to_have_value("交易单号")
        expect(option("right_amount")).to_have_value("到账金额")
        page.select_option("[data-choose=right_sheet]", "右记录")
        expect(page.locator("#run")).to_be_enabled(timeout=20000)
        page.select_option("[data-choose=sheet]", "左记录")
        expect(page.locator("#run")).to_be_enabled(timeout=20000)
        expect(page.locator("#inputPreview table")).to_contain_text("A003")
        option("fee_rate").fill("0.6")
        run()
        expect(page.locator("#rollup")).to_contain_text("扣费后差额", timeout=20000)
        expect(page.locator("#rollup")).to_contain_text("-0.6")
        page.click("#close")

        # Text that resembles markup must stay plain text in all previews.
        open_tool("sheet_reconcile")
        name = '<img src=x onerror=alert(1)>'
        value = f"编号,{name}\n1,{name}\n".encode()
        page.set_input_files("#picker", [{"name":"test.csv", "mimeType":"text/csv", "buffer":value}])
        expect(page.locator("#inputPreview table")).to_contain_text(name, timeout=20000)
        expect(page.locator("#inputPreview img")).to_have_count(0)
        page.click("#close")

        open_tool("img_compress")
        page.set_input_files("#picker", [SAMPLES / "bill.png"])
        run()
        expect(page.locator("#resultPreview img")).to_be_visible()
        fits()
        page.click("#close")
        open_tool("file_rename")
        page.set_input_files("#picker", [{"name":"test.txt", "mimeType":"text/plain", "buffer":value}])
        run()
        expect(page.locator("#resultPreview pre")).to_contain_text(name)
        expect(page.locator("#resultPreview img")).to_have_count(0)
        page.click("#close")

        # Never terminate a user session. Simulate the desktop-only quit endpoint.
        quit_calls = []

        def desktop(route):
            data = route.fetch().json()
            route.fulfill(json={**data, "desktop": True})

        def quit_stub(route):
            req = route.request
            assert req.method == "POST" and req.headers["x-fangcun"] == "1"
            assert not req.post_data
            quit_calls.append(req.url)
            route.fulfill(json={"ok": True})

        page.route("**/api/tools", desktop)
        page.route("**/api/quit", quit_stub)
        page.reload()
        page.click("#about")
        page.once("dialog", lambda d: d.dismiss())
        page.click("#quit")
        assert not quit_calls
        page.once("dialog", lambda d: d.accept())
        page.click("#quit")
        expect(page.locator("#modalTitle")).to_have_text("方寸已退出")
        assert len(quit_calls) == 1
        assert not errors, errors
        browser.close()
        print("Worksheet, preview, narrow layout and desktop checks passed.")


if __name__ == "__main__":
    check()
