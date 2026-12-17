"""Local receipt ledger. Every input page survives, including possible duplicates."""

import hashlib
import io
import math
import re
import time
import unicodedata
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

import pypdfium2 as pdfium
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from PIL import Image

from . import img

TOOLS = [
    {
        "id": "receipt_ledger",
        "group": "img",
        "name": "票据识别与去重台账",
        "desc": "混选 PDF 和图片，提取票号、日期、商家与金额候选，标记重复文件和疑似同号票据。",
        "accept": ".pdf," + img._ACCEPT,
        "min": 1,
        "max": 30,
        "fields": [
            {
                **img._select(
                    "pdf_mode",
                    "PDF 识别方式",
                    auto="优先文字层，必要时本地识别",
                    ocr="逐页使用 OCR",
                    text="只读 PDF 文字层",
                ),
                "help": "每页按一张票据登记，整批最多 40 页。图片始终用 OCR。",
            },
            img._select(
                "lang",
                "OCR 语言",
                auto="使用本机语言包",
                chi_sim="简体中文与英文",
                eng="英文与数字",
            ),
            {
                "key": "attach_text",
                "type": "checkbox",
                "label": "附识别原文节选",
                "default": True,
                "help": "节选可能含个人信息。关闭后仍保留候选字段的原文依据。所有结果请对照原件复核。",
            },
        ],
    }
]

_PAGE_MAX = 40
_TEXT_MAX = 50000
# Recognize explicit labels only. A customer name, a tax ID and a line-item price
# are not interchangeable with the merchant, document number and grand total.
_NUMBER = re.compile(
    r"(?:发票号码|发票编号|发票号|票据编号|票据号码|收据编号|收据号码|收据号|小票号|票号|"
    r"\b(?:invoice|receipt)\s*(?:no\.?|number|#))\s*[:#]?\s*"
    r"([a-z0-9][a-z0-9/-]{2,38}[a-z0-9])(?=$|[\s,;|\u4e00-\u9fff])",
    re.IGNORECASE,
)
_DATE = re.compile(
    r"(?:开票日期|交易日期|收款日期|消费日期|日期|开票时间|交易时间|\bdate|issued on)\s*:?\s*"
    r"((?:19|20)\d{2})\s*(?:[-./年]\s*(\d{1,2})\s*[-./月]\s*(\d{1,2})|(\d{2})(\d{2}))(?!\d)",
    re.IGNORECASE,
)
_SELLER = re.compile(
    r"(?:销售方|销售单位|销方|卖方|(?:商家|商户|店铺)名称|^(?:商家|商户|店铺)\s*:|店名|收款单位|开票单位|"
    r"\b(?:merchant|seller|vendor|supplier)\b)(?:信息)?\s*:?\s*(?:名称|name)?\s*:?\s*"
    r"(?!编号|单号|号|代码|收据|识别号|税号)(.{2,100}?)"
    r"(?=\s*(?:纳税人|统一社会信用|地址|电话|税号|开户行|购买方|发票号|收据号|日期|开票日期|"
    r"交易日期|价税合计|含税合计|\bdate\b|\binvoice\b|\btotal\b|[|;]|$))",
    re.IGNORECASE,
)
_STRONG = re.compile(
    r"价税合计|含税合计|含税总额|价税总计|合计\s*\(含税\)|总计\s*\(含税\)|\btotal incl(?:uding)?\.? tax\b",
    re.IGNORECASE,
)
_EXCLUDE_TOTAL = re.compile(
    r"不含税|未税|未含税|税额合计|合计税额|税款合计|\b(?:vat|tax|sub)\s*total\b", re.IGNORECASE
)
_TOTAL = re.compile(
    r"合计金额|金额合计|实收金额|实付金额|实收合计|实付合计|支付合计|应付合计|实付|实收|"
    r"(?<!税额)(?<!小)(?<!未税)(?<!不含税)合计|总计|"
    r"(?<!sub )\b(?:grand total|total(?: amount| due| paid)?|amount paid)\b",
    re.IGNORECASE,
)
_AMOUNT = re.compile(
    r"^\s*[:=]?\s*([(]?)\s*([-+]?)\s*(人民币|RMB|CNY|USD|HKD|EUR|GBP|￥|¥|\$|€|£)?\s*"
    r"([-+]?)\s*((?:\d{1,3}(?:,\d{3}){1,3}|\d{1,12})(?:\.\d{1,2})?)"
    r"\s*(元|圆|RMB|CNY|USD|HKD|EUR|GBP)?\s*([)]?)\s*$",
    re.IGNORECASE,
)
_CURRENCY = {"人民币": "CNY", "RMB": "CNY", "元": "CNY", "圆": "CNY", "€": "EUR", "£": "GBP"}
_BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_KEYS = ("票号", "日期", "商家", "金额")


@dataclass
class Page:
    source: str
    text: str = ""
    values: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


@dataclass
class Entry:
    seq: int
    filename: str
    digest: str
    page_no: int | None
    page: Page
    exact: int = 0
    same_no: list = field(default_factory=list)


def _amount(tail):
    tail = re.sub(r"^.*?(?:\(小写\)|小写)", "", tail, flags=re.IGNORECASE)
    m = _AMOUNT.fullmatch(tail)
    if not m:
        return None
    left, first, prefix, second, value, suffix, right = m.groups()
    if bool(left) != bool(right) or sum(map(bool, (left, first, second))) > 1:
        return None
    codes = {str(v).upper() for v in (prefix, suffix) if v}
    codes = {_CURRENCY.get(v, v) for v in codes}
    if "CNY" in codes:
        codes.discard("¥")
    if "USD" in codes or "HKD" in codes:
        codes.discard("$")
    if len(codes) > 1:
        return None
    amount = Decimal(value.replace(",", ""))
    if left or "-" in (first, second):
        amount = -amount
    return amount, next(iter(codes), None)


def _parse(text, source):
    text = _BAD_XML.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    result = Page(source, text)
    raw = [s.strip() for s in text.splitlines() if s.strip()]
    # Limit individual runs of OCR noise before applying the label expressions.
    lines = []
    for s in raw:
        normalized = unicodedata.normalize("NFKC", s[:800])
        normalized = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", normalized)
        lines.append(" ".join(normalized.split()))
    hits = {k: defaultdict(dict) for k in _KEYS}
    for i, line in enumerate(lines):
        excerpt = raw[i][:240]
        if i + 1 < len(raw) and re.fullmatch(
            r"(?:销售方(?:信息)?|销方|商户名称|商家|发票号码|收据编号|日期|开票日期|含税合计|价税合计)\s*:?",
            line,
        ):
            line += " " + lines[i + 1]
            excerpt += " / " + raw[i + 1][:200]
        for m in _NUMBER.finditer(re.sub(r"(?<=\d)\s+(?=\d)", "", line)):
            identifier = m[1]
            if any(x.isdigit() for x in identifier):
                hits["票号"][1][identifier.upper()] = excerpt
        for m in _DATE.finditer(line):
            try:
                day = date(int(m[1]), int(m[2] or m[4]), int(m[3] or m[5]))
            except ValueError:
                continue
            if not re.search(r"到期|截止|出生|due\s*$", line[: m.start()], re.IGNORECASE):
                hits["日期"][1][day] = excerpt
        for m in _SELLER.finditer(line):
            seller = m[1].strip(" :")
            if seller and not re.match(
                r"(?:编号|收据|税号|纳税人|统一社会|识别号|单号|账号|日期|名称$|地址|电话|开户行|ID\b)",
                seller,
                re.IGNORECASE,
            ):
                hits["商家"][1][seller] = excerpt
        if _EXCLUDE_TOTAL.search(line):
            continue
        explicit = _STRONG.search(line)
        label = explicit or _TOTAL.search(line)
        if label:
            value = _amount(line[label.end() :])
            if not value and explicit and i + 1 < len(lines) and re.match(r"\(?小写", lines[i + 1]):
                value = _amount(lines[i + 1])
                excerpt += " / " + raw[i + 1][:200]
            if value is not None:
                hits["金额"][2 if explicit else 1][value] = excerpt

    for key, candidates in hits.items():
        if not candidates:
            continue
        level = max(candidates)
        choices = candidates[level]
        result.evidence[key] = " ／ ".join(dict.fromkeys(choices.values()))[:600]
        if len(choices) > 1:
            result.notes.append(f"多个{key}候选，已留空")
            continue
        value = next(iter(choices))
        if key == "金额":
            value, currency = value
            result.values["币种"] = currency
            if not currency or currency in ("$", "¥"):
                result.notes.append("请确认币种")
            if level == 1:
                result.notes.append("仅找到合计或实付，含税口径待核")
        result.values[key] = value
    if not text.strip():
        result.notes.append("未提取到文字")
    return result


class _Recognition:
    def __init__(self, opts):
        self.opts = opts
        self.languages = None
        self.deadline = time.monotonic() + 235
        self.pixels = 0

    def language(self):
        if self.languages is None:
            self.languages = set(img._tesseract(["--list-langs"]).splitlines())
        wanted = self.opts["lang"]
        names = ("eng",) if wanted == "eng" else ("chi_sim", "eng")
        available = [s for s in names if s in self.languages]
        if not available or (wanted != "auto" and len(names) != len(available)):
            raise ValueError("本机缺少所选 OCR 语言包")
        return "+".join(available)

    def scan(self, image, method):
        if time.monotonic() > self.deadline:
            raise ValueError("已达本批 OCR 时限，请分批重试")
        lang = self.language()
        image.thumbnail((3200, 3200), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img._flatten(image).convert("L").save(buf, "PNG", compress_level=1)
        text = img._tesseract(["stdin", "stdout", "-l", lang, "--psm", "6"], buf.getvalue())
        if len(text) > _TEXT_MAX:
            raise ValueError("识别文字过多，请裁剪后重试")
        page = _parse(text, method)
        if self.opts["lang"] == "auto" and lang == "eng":
            page.notes.append("仅有英文语言包")
        return page

    def pdf_page(self, page):
        mode = self.opts["pdf_mode"]
        layer = None
        if mode != "ocr":
            try:
                with closing(page.get_textpage()) as text:
                    if text.count_chars() > _TEXT_MAX:
                        return Page("PDF 文字层", notes=["文字过多，请拆分或裁剪"])
                    layer = _parse(text.get_text_bounded(), "PDF 文字层")
            except (pdfium.PdfiumError, UnicodeError):
                if mode == "text":
                    return Page("PDF 文字层", notes=["读取文字层失败，请改用逐页 OCR"])
            if layer and (mode == "text" or sum(k in layer.values for k in _KEYS) >= 2):
                return layer
        try:
            w, h = page.get_size()
            if not math.isfinite(w * h) or min(w, h) <= 0 or max(w, h) > 32000:
                raise ValueError("PDF 页面尺寸异常")
            scale = min(220 / 72, 3200 / max(w, h), math.sqrt(7_000_000 / (w * h)))
            if min(w, h) * scale < 8:
                raise ValueError("PDF 页面过窄")
            with (
                closing(page.render(scale=scale, limit_image_cache=True)) as bitmap,
                bitmap.to_pil() as im,
            ):
                ocr = self.scan(im, "PDF 扫描识别")
        except (ValueError, pdfium.PdfiumError, OSError) as exc:
            if layer and layer.text:
                layer.notes.append("扫描补识别不可用")
                return layer
            return Page("PDF 扫描识别", notes=[_error(exc)])
        if (
            layer
            and layer.text
            and sum(k in layer.values for k in _KEYS) >= sum(k in ocr.values for k in _KEYS)
        ):
            return layer
        return ocr

    def read(self, path, remaining):
        if path.suffix.lower() != ".pdf":
            w, h = img._inspect(path)
            self.pixels += w * h
            if self.pixels > img._MAX_BATCH:
                raise _Limit("图片总像素超出 1.6 亿，请分批处理。")
            with img._load(path) as im:
                return [self.scan(im, "图片 OCR")]
        with pdfium.PdfDocument(path) as pdf:
            if len(pdf) > remaining:
                raise _Limit("整批图片与 PDF 合计最多 40 页，请分批处理。")
            pages = []
            for i in range(len(pdf)):
                try:
                    with closing(pdf[i]) as page:
                        pages.append(self.pdf_page(page))
                except (ValueError, pdfium.PdfiumError, OSError) as exc:
                    pages.append(Page("页面未读取", notes=[_error(exc)]))
            return pages or [Page("空 PDF", notes=["文件没有页面"])]


class _Limit(ValueError):
    pass


def _error(exc):
    if isinstance(exc, ValueError) and re.search(r"[\u4e00-\u9fff]", str(exc)):
        return str(exc)[:160]
    return "读取失败，请检查格式、文件完整性或 PDF 密码"


def _records(files, options):
    reader = _Recognition(options)
    cache = {}
    entries = []
    for path in files:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024**2), b""):
                digest.update(block)
        key = digest.hexdigest()
        if key not in cache:
            try:
                pages = reader.read(path, _PAGE_MAX - len(entries))
            except _Limit:
                raise
            except (
                OSError,
                ValueError,
                Image.DecompressionBombError,
                pdfium.PdfiumError,
                SyntaxError,
                OverflowError,
                IndexError,
            ) as exc:
                pages = [Page("未读取", notes=[_error(exc)])]
            cache[key] = (pages, len(entries) + 1)
        pages, first = cache[key]
        if len(entries) + len(pages) > _PAGE_MAX:
            raise _Limit("整批图片与 PDF 合计最多 40 页，请分批处理。")
        duplicate = first <= len(entries)
        for pos, page in enumerate(pages, 1):
            page_number = None if page.source in ("空 PDF", "未读取") else pos
            entries.append(
                Entry(
                    len(entries) + 1,
                    path.name,
                    key,
                    page_number,
                    page,
                    first + pos - 1 if duplicate else 0,
                )
            )
    by_number = defaultdict(list)
    for e in entries:
        ticket = e.page.values.get("票号")
        if ticket and not e.exact:
            by_number[ticket].append(e)
    for group in by_number.values():
        if len(group) > 1:
            for e in group:
                e.same_no = [other.seq for other in group if other is not e]
    return entries


_TEAL = "105E60"
_ORANGE = "A34413"
_BLUE = "27537F"
_PALE = "EDF7F6"
_AMBER = "FFF1DA"
_RED = "FDE9E5"


def _write(ws, row, column, value, bg, fg="233E44", bold=False, wrap=False):
    cell = ws.cell(row, column)
    if isinstance(value, str):
        # Store even leading =, +, - and @ as literal OOXML strings.
        cell.value = _BAD_XML.sub("", value)[:32000]
        cell.data_type = "s"
    else:
        cell.value = value
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(name="等线", size=11, bold=bold, color=fg)
    cell.alignment = Alignment(
        vertical="center",
        wrap_text=wrap,
        horizontal="right" if isinstance(value, Decimal) else "left",
        indent=1,
    )
    if isinstance(value, Decimal):
        cell.number_format = "#,##0.00;[Red](#,##0.00);0.00"
    if isinstance(value, date):
        cell.number_format = "yyyy-mm-dd"
    return cell


def _sheet(book, name, labels, widths, length, color, freeze="B2"):
    sheet = book.create_sheet(name)
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 90
    sheet.sheet_properties.tabColor = color
    sheet.freeze_panes = freeze
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(labels))}{length + 1}"
    sheet.row_dimensions[1].height = 33
    sheet.print_title_rows = "1:1"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    for col, (label, width) in enumerate(zip(labels, widths), 1):
        sheet.column_dimensions[get_column_letter(col)].width = width
        _write(sheet, 1, col, label, color, "FFFFFF", True)
    return sheet


def _row(sheet, idx, values, height, accents=None):
    sheet.row_dimensions[idx].height = height
    stripe = "FFFFFF" if idx % 2 == 0 else "F1F6F7"
    for col, value in enumerate(values, 1):
        bg, fg = (accents or {}).get(col, (stripe, "233E44"))
        _write(sheet, idx, col, value, bg, fg, col == 1 or col in (accents or {}), True)


def _workbook(entries, files, attach, path):
    book = Workbook()
    book.remove(book.active)
    book.properties.title = "票据去重台账 · 候选信息待复核"
    book.properties.creator = "方寸办公工具箱"
    main = _sheet(
        book,
        "票据台账",
        [
            "序号",
            "查重提示",
            "票号候选",
            "日期候选",
            "商家候选",
            "合计候选",
            "币种",
            "人工核对",
            "人工备注",
            "关联序号",
            "来源文件",
            "页码",
            "提取方式",
            "复核要点",
        ],
        [10, 18, 27, 16, 30, 17, 12, 16, 30, 22, 32, 10, 19, 48],
        len(entries),
        _TEAL,
        "C2",
    )
    choices = DataValidation(
        type="list", formula1='"待核对,已核对,需补件,不计入"', allow_blank=False
    )
    choices.showErrorMessage = True
    choices.error = "请从选择列表更新人工核对状态。"
    main.add_data_validation(choices)
    choices.add(f"H2:H{len(entries) + 1}")
    detail = _sheet(
        book,
        "字段依据",
        ["序号", "文件与页码", "票号原文", "日期原文", "商家原文", "金额原文", "文件 SHA-256"],
        [10, 28, 35, 34, 38, 47, 54],
        len(entries),
        _BLUE,
        "C2",
    )
    if attach:
        raw = _sheet(
            book,
            "识别原文",
            ["序号", "文件与页码", "提取方式", "原文节选（每页最多 4,000 字）"],
            [10, 32, 22, 98],
            len(entries),
            "597982",
        )
    missing = 0
    for e in entries:
        i = e.seq + 1
        page = e.page
        vals = page.values
        absent = [k for k in _KEYS if k not in vals]
        notes = list(page.notes)
        if absent:
            missing += 1
            notes.insert(0, "缺少" + "、".join(absent))
        if e.exact:
            flag, tone, related = "文件重复", (_RED, "A23626"), str(e.exact)
        elif e.same_no:
            flag, tone, related = "疑似同票号", (_AMBER, _ORANGE), "、".join(map(str, e.same_no))
        else:
            flag, tone, related = (
                "未发现重复" if vals.get("票号") else "仅比对文件",
                (_PALE, _TEAL),
                "",
            )
        accents = {2: tone, 8: ("E8F2FC", _BLUE), 9: ("F2F8FF", _BLUE)}
        for k, col in zip(_KEYS, (3, 4, 5, 6)):
            if k in absent:
                accents[col] = (_AMBER, _ORANGE)
        if notes:
            accents[14] = (_AMBER, _ORANGE)
        number, day, vendor, total = (vals.get(k) for k in _KEYS)
        _row(
            main,
            i,
            [
                e.seq,
                flag,
                number,
                day,
                vendor,
                total,
                vals.get("币种"),
                "待核对",
                None,
                related,
                e.filename,
                e.page_no,
                page.source,
                "。".join(notes) or "对照原件确认四项候选与币种",
            ],
            53,
            accents,
        )
        ref = f"{e.filename} · 第 {e.page_no} 页" if e.page_no else e.filename
        _row(detail, i, [e.seq, ref, *(page.evidence.get(k) for k in _KEYS), e.digest], 78)
        if attach:
            text = page.text[:4000] + ("\n…原文较长，已截取。" if len(page.text) > 4000 else "")
            _row(
                raw,
                i,
                [e.seq, ref, page.source, text],
                min(365, max(66, 19 * (text.count("\n") + 2))),
            )
    unique = len({e.digest for e in entries})
    numbers = {e.page.values.get("票号") for e in entries if e.same_no}
    summary = [
        ("输入文件", len(files), "按上传顺序处理。每张静态图片、每个 PDF 页分别登记。"),
        ("台账记录", len(entries), "保留全部记录，候选字段不构成验真或报销结论。"),
        (
            "重复文件",
            len(files) - unique,
            "按文件 SHA-256 比对，首份不计重复。关联序号指向首份对应页。",
        ),
        ("疑似同票号组", len(numbers), "排除文件副本后比较票号。不同开票方可能使用相同编号。"),
        (
            "疑似同票号记录",
            sum(bool(e.same_no) for e in entries),
            "保留同号组的全部非副本行。相同金额不会触发查重。",
        ),
        ("候选字段不全", missing, "四项中至少一项缺失或冲突。请核对原件并在蓝色栏登记处理情况。"),
        (
            "金额口径",
            "逐票核对",
            "优先价税合计或含税总额。通用合计、实付金额另作提示。未汇总未核金额。",
        ),
        ("人工核对", "初始快照", "先按查重提示筛选，再按序号查看字段依据。修改状态不会重算本页。"),
    ]
    summary_sheet = _sheet(
        book, "批次概览", ["指标", "结果", "说明与复核方法"], [26, 21, 82], len(summary), _TEAL
    )
    for i, row in enumerate(summary, 2):
        _row(summary_sheet, i, row, 44, {2: (_PALE, _TEAL)})
    book.save(path)
    book.close()


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    spec = TOOLS[0]
    if tool_id != spec["id"] or not 1 <= len(files) <= spec["max"]:
        raise ValueError("请为票据台账选择 1 至 30 个文件。")
    if any(f.suffix.lower() not in spec["accept"].split(",") for f in files):
        raise ValueError("仅支持 PDF 或常见静态图片。")
    if sum(f.stat().st_size for f in files) > 200 * 1024**2:
        raise ValueError("输入总量超过 200 MiB，请分批处理。")
    opts = {f["key"]: options.get(f["key"], f["default"]) for f in spec["fields"]}
    entries = _records(files, opts)
    target = out / "票据去重台账.xlsx"
    _workbook(entries, files, opts["attach_text"], target)
    return [target]
