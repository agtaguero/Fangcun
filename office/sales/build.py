"""在 office 源码目录内运行 python -B sales/build.py 重建产品单页和对账样品。

额外制作用依赖为 Playwright、系统 Chromium 与 Noto Sans CJK 简体中文字体。
HTML 源文件也可独立打开，编辑后直接打印为 A4 PDF。
"""

import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import normalize

import pypdfium2 as pdfium
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HTML = HERE / "方寸办公-产品单页.html"
PDF = HTML.with_suffix(".pdf")
PNG = HTML.with_suffix(".png")
XLSX = HERE / "方寸办公-两表对账样例.xlsx"


def workbook(tmp):
    sys.path.insert(0, str(ROOT))
    from plugins import sheet

    sources = [ROOT / "static" / "examples" / filename for filename in ("a.csv", "b.csv")]
    (report,) = sheet.run("sheet_reconcile", sources, {"left_amount": "金额", "trace": True}, tmp)
    book = load_workbook(report, read_only=True)
    try:
        assert book.sheetnames == ["差异明细", "全部明细", "对账概览", "异常定位"]
        metrics = dict(book["对账概览"].values)
        assert metrics["匹配值总组数"] == 8 and metrics["差异组数"] == 4
        assert metrics["总差额（左减右）"] == 81
        assert metrics["左表金额合计"] == 826.2 and metrics["右表金额合计"] == 745.2
        assert [(r[0], r[4], r[5], r[6]) for r in list(book["差异明细"].values)[1:]] == [
            ("A002", 238, 228, 10),
            ("A003", 166.5, 166.5, 0),
            ("A006", 120, 0, 120),
            ("A008", 0, 49, -49),
        ]
        assert [(r[0], r[3], r[5], r[6]) for r in list(book["异常定位"].values)[1:]] == [
            ("A002", "a.csv", 3, 238),
            ("A002", "b.csv", 3, 228),
            ("A003", "a.csv", 4, 186.5),
            ("A003", "a.csv", 5, -20),
            ("A003", "b.csv", 4, 166.5),
            ("A006", "a.csv", 8, 120),
            ("A008", "b.csv", 8, 49),
        ]
    finally:
        book.close()
    return report


def searchable_chinese(path):
    # Chromium sometimes maps common Chinese characters to identical-looking
    # Kangxi radicals in ToUnicode. Fix only those mappings for search and copy.
    def replace(match):
        char = normalize("NFKC", chr(int(match[2], 16)))
        return match[1] + f"<{ord(char):04X}>".encode()

    writer = PdfWriter(clone_from=PdfReader(path))
    fonts = writer.pages[0]["/Resources"]["/Font"].get_object()
    for ref in fonts.values():
        font = ref.get_object()
        if "/ToUnicode" not in font:
            continue
        stream = font["/ToUnicode"]
        data = stream.get_data()
        fixed = re.sub(rb"(?mi)^(<[a-f0-9]+> +)<(2f[a-f0-9]{2})>$", replace, data)
        if fixed != data:
            stream.set_data(fixed)
    writer.write(path)


def flyer(tmp):
    target = tmp / PDF.name
    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        try:
            page = browser.new_page(offline=True, viewport={"width": 794, "height": 1123})
            page.emulate_media(media="print")
            page.set_content(HTML.read_text(encoding="utf8"))
            page.evaluate("document.fonts.ready")
            bounds = page.locator(".page > *").evaluate_all(
                "els=>els.map(e=>[e.tagName, e.getBoundingClientRect().y, e.getBoundingClientRect().bottom])"
            )
            assert bounds[-1][-1] < 1100, bounds
            page.pdf(
                path=target,
                format="A4",
                prefer_css_page_size=True,
                print_background=True,
                display_header_footer=False,
            )
        finally:
            browser.close()
    searchable_chinese(target)
    reader = PdfReader(target)
    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    for token in ("A003", "81.00", "166.50", "x86_64", "46", "方寸"):
        assert token in "".join(text.split()), (token, text)
    return target


def gallery(pdf):
    """Render the exact same page for marketplaces that accept images only."""
    target = pdf.with_suffix(".png")
    with pdfium.PdfDocument(pdf) as doc:
        doc[0].render(scale=2.5).to_pil().save(target, optimize=True)
    return target


if __name__ == "__main__":
    with TemporaryDirectory(dir=HERE) as tmpdir:
        tmp = Path(tmpdir)
        report, page = workbook(tmp), flyer(tmp)
        picture = gallery(page)
        report.replace(XLSX)
        page.replace(PDF)
        picture.replace(PNG)
        print(XLSX.name, PDF.name, PNG.name)
