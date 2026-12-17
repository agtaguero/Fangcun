"""首行表头的表格工具。保留数据类型，导出独立的值表，不执行公式。"""

import csv
import io
import re
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from pathlib import Path
from unicodedata import east_asian_width
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def _text(key, label, placeholder="", default=""):
    return {
        "key": key,
        "label": label,
        "type": "text",
        "placeholder": placeholder,
        "default": default,
    }


def _select(key, label, choices):
    return {
        "key": key,
        "label": label,
        "type": "select",
        "options": [list(c) for c in choices],
        "default": choices[0][0],
    }


def _check(key, label, default=True):
    return {"key": key, "label": label, "type": "checkbox", "default": default}


def _tool(key, name, desc, fields, least=1, most=1):
    common = {
        "key": "sheet",
        "label": "工作表名称（选填）",
        "type": "text",
        "default": "",
        "placeholder": "Excel 默认读取首张表，CSV 忽略",
        "help": "首个非空行为表头，列名需唯一。导出数据和已计算的公式结果，不保留原排版。",
    }
    if key != "reconcile":
        fields.append(_select("fmt", "输出格式", [("xlsx", "Excel"), ("csv", "CSV（UTF-8）")]))
    if key in ("reconcile", "lookup"):
        common["label"] = "左表工作表名称（选填）"
        fields.append(common)
        common = _text(
            "right_sheet", "右表工作表名称（选填）", "默认沿用左表设置，均留空则各取首张表"
        )
    return {
        "id": "sheet_" + key,
        "name": name,
        "desc": desc,
        "fields": fields + [common],
        "accept": ".xlsx,.csv",
        "min": least,
        "max": most,
    }


def _keys():
    return [
        _text("left_key", "左表匹配列（第一个文件）", "默认首列，多列用逗号分隔"),
        _text("right_key", "右表匹配列（第二个文件）", "默认首列，多列按对应顺序填写"),
    ]


def _columns(label="处理列"):
    return _text("columns", label, "默认全部列，多个列名用逗号分隔")


def _column():
    return _text("column", "依据列", "填写列名，默认首列")


TOOLS = [
    _tool(
        "reconcile",
        "两表对账",
        "按订单号等汇总笔数和金额，可扣除手续费，定位差异所在的原始行。",
        _keys()
        + [
            _text("left_amount", "左表金额列", "两边都留空时仅核对笔数"),
            _text("right_amount", "右表金额列", "留空使用另一表的金额列名"),
            _text("tolerance", "允许的金额差（含边界）", "例如 0.01", "0"),
            {
                "key": "fee_rate",
                "type": "text",
                "label": "左表手续费率（%）",
                "default": "0",
                "placeholder": "例如 0.6 或 0.6%",
                "help": "按左表每笔金额计算，手续费四舍五入到分，退款按相同比例退费。填 0 不扣费。",
            },
            _check("trace", "附异常定位表，逐笔列出来源与原始行号", False),
        ],
        2,
        2,
    ),
    _tool(
        "merge",
        "合并表格",
        "按列名合并不同顺序的表格，补齐各文件缺少的列。",
        [_check("source", "附加来源文件名")],
        2,
        50,
    ),
    _tool(
        "split",
        "拆分表格",
        "按列值或固定行数分成多个文件，每份保留表头，最多 100 份。",
        [
            _select("mode", "拆分方式", [("group", "按列值"), ("rows", "按行数")]),
            _column(),
            {
                "key": "n",
                "label": "每份数据行数（按行数时）",
                "type": "number",
                "default": 1000,
                "min": 1,
                "max": 100000,
            },
        ],
    ),
    _tool(
        "dedupe",
        "表格去重",
        "按整行或指定列去重，比较时忽略首尾空白，也可单独找出重复记录。",
        [
            _columns("判断重复的列"),
            _select(
                "keep",
                "保留规则",
                [
                    ("first", "保留首次出现"),
                    ("last", "保留最后一次"),
                    ("unique", "只保留没有重复的行"),
                    ("duplicates", "列出重复组的所有行"),
                ],
            ),
        ],
    ),
    _tool(
        "filter",
        "筛选行",
        "按关键词、空白或数值条件提取符合要求的记录。",
        [
            _column(),
            _select(
                "op",
                "条件",
                [
                    ("contains", "包含"),
                    ("exclude", "不包含"),
                    ("eq", "文本等于"),
                    ("ne", "文本不等于"),
                    ("starts", "开头是"),
                    ("ends", "结尾是"),
                    ("empty", "为空"),
                    ("filled", "不为空"),
                    ("gt", "数值大于"),
                    ("ge", "数值大于等于"),
                    ("lt", "数值小于"),
                    ("le", "数值小于等于"),
                ],
            ),
            _text("value", "比较值", "判断空白时可留空"),
            _check("ignore_case", "忽略英文字母大小写"),
        ],
    ),
    _tool(
        "convert",
        "表格格式转换",
        "批量转换 Excel 和 CSV，自动识别常见中文编码及分隔符。",
        [],
        1,
        50,
    ),
    _tool(
        "summary",
        "分组汇总报表",
        "按一个或多个维度统计笔数、合计、均值及最大最小值。",
        [
            _text("columns", "分组列", "默认首列，多个列名用逗号分隔"),
            _text("amount", "数值列", "留空只统计笔数，均值保留两位小数"),
        ],
    ),
    _tool(
        "lookup",
        "匹配补全列",
        "按匹配列将右表信息补到左表，标明未匹配行。右表匹配值需唯一。",
        _keys() + [_text("columns", "从右表补入的列", "默认除匹配列外全部，多个列名用逗号分隔")],
        2,
        2,
    ),
    _tool(
        "columns",
        "提取与重排列",
        "按指定顺序提取列或移除多余列，可同时重命名。",
        [
            _select("mode", "处理方式", [("keep", "按顺序提取"), ("drop", "删除指定列")]),
            _text("columns", "列名", "例如 订单号,客户,金额"),
            _text("rename", "输出列的新名称（选填）", "按输出顺序填写全部新列名，用逗号分隔"),
        ],
    ),
    _tool(
        "clean",
        "清理表格文本",
        "去除首尾空白、零宽空格，批量整理复制来的文本。",
        [
            _columns(),
            _check("collapse", "把连续空白和换行合为一个空格", False),
            _check("narrow", "全角字母、数字和标点转半角", False),
        ],
    ),
]


@dataclass
class Table:
    name: str
    header: list
    rows: list
    status_col: int | None = None
    row_numbers: list[int] = field(default_factory=list)
    sheet_name: str = ""


@dataclass
class Budget:
    cells: int = 0
    chars: int = 0
    rows: int = 0

    def add(self, row):
        self.cells += len(row)
        self.rows += 1
        self.chars += sum(len(x) for x in row if isinstance(x, str))
        if (
            len(row) > 512
            or self.cells > 1_500_000
            or self.rows > 250_000
            or self.chars > 20_000_000
        ):
            raise ValueError(
                "表格过大，请分批处理。每批最多 512 列、25 万行、150 万个单元格及 2000 万字符。"
            )


def _str(v):
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _csv_rows(path):
    if path.stat().st_size > 48_000_000:
        raise ValueError("单个 CSV 文件过大，请拆分至 48 MB 以内。")
    with path.open("rb") as stream:
        bom = stream.read(2)
    if bom in (b"\xff\xfe", b"\xfe\xff"):
        encoding = "utf-16"
    else:
        # Validate UTF-8 throughout the file before emitting any rows.
        encoding = "utf-8-sig"
        try:
            with path.open(encoding=encoding) as stream:
                while stream.read(131072):
                    pass
        except UnicodeDecodeError:
            encoding = "gb18030"
    with path.open(encoding=encoding, newline="") as stream:
        sample = stream.read(65536).lstrip("\r\n")
        stream.seek(0)
        # Compare the first logical row, ignoring delimiters inside quotes.
        sep = max(
            ",\t;",
            key=lambda ch: len(next(csv.reader(io.StringIO(sample, newline=""), delimiter=ch), [])),
        )
        yield from csv.reader(stream, delimiter=sep, strict=True)


def _xlsx_rows(path, sheet, names):
    with ZipFile(path) as archive:
        info = archive.infolist()
        if len(info) > 5000 or sum(item.file_size for item in info) > 128_000_000:
            raise ValueError("Excel 解压后过大，请复制所需数据到新工作簿。")

    with ExitStack() as stack:

        def rows(values):
            book = load_workbook(path, read_only=True, data_only=values, keep_links=False)
            stack.callback(book.close)
            if not values:
                names.extend(ws.title for ws in book.worksheets)
            if not names:
                raise ValueError("未找到可读取的工作表。")
            if sheet and sheet not in names:
                raise ValueError(f"找不到工作表「{sheet}」。")
            ws = book[sheet] if sheet else book.worksheets[0]
            ws.reset_dimensions()  # Do not trust dimensions stored by other spreadsheet programs.
            iterator = ws.iter_rows()
            stack.callback(iterator.close)
            return iterator

        # Most sheets need only one pass. Read cached values lazily if we encounter a formula.
        cached = None
        pos = 0
        for n, cells in enumerate(rows(False), 1):
            result = []
            for j, cell in enumerate(cells):
                if cell.data_type == "f":
                    if cached is None:
                        cached = rows(True)
                    while pos < n:
                        values = next(cached)
                        pos += 1
                    cell = values[j]
                    if cell.value is None:
                        raise ValueError(
                            f"{cell.coordinate} 的公式缺少结果，请先在 Excel 中重新计算并保存。"
                        )
                value = cell.value
                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and value >= 0
                    and re.fullmatch(r"0{2,30}", cell.number_format or "")
                ):
                    value = str(value).zfill(len(cell.number_format))
                result.append(value)
            yield result


_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _read(path, sheet, budget, *, limit=None, names=None):
    if path.suffix.lower() not in (".csv", ".xlsx"):
        raise ValueError("仅支持 Excel（.xlsx）与 CSV 表格。")
    if names is None:
        names = []
    header, rows, numbers = [], [], []
    source = _csv_rows(path) if path.suffix.lower() == ".csv" else _xlsx_rows(path, sheet, names)
    try:
        for i, row in enumerate(source, 1):
            if len(row) > 512 or i > 300000:
                raise ValueError("单表超过 30 万行或 512 列，请删去多余的空白区域后重试。")
            if not row or not any(_str(v) for v in row):
                continue
            if any(isinstance(v, str) and (len(v) > 32767 or _ILLEGAL_XML.search(v)) for v in row):
                raise ValueError(f"第 {i} 行有非法字符或单元格超过 32767 个字符。")
            if not header:
                header = [_str(v) for v in row]
                while not header[-1]:
                    header.pop()
                if "" in header or len(set(header)) != len(header):
                    raise ValueError("表头有空白或重复列名，请补全并确保列名唯一。")
                budget.add(header)
                continue
            if any(_str(v) for v in row[len(header) :]):
                raise ValueError(f"第 {i} 行的列数超过表头，请检查分隔符或补全列名。")
            padded = tuple(row[: len(header)]) + (None,) * max(0, len(header) - len(row))
            budget.add(padded)
            rows.append(padded)
            numbers.append(i)
            if limit is not None and len(rows) >= limit:
                break
    except (csv.Error, UnicodeError) as e:
        raise ValueError(f"{path.name} 不是有效的 CSV，请检查分隔符、引号和编码。") from e
    except ValueError as e:
        raise ValueError(f"{path.name}：{e}") from e
    except Exception as e:
        raise ValueError(f"无法读取 {path.name}，请检查文件格式、加密或损坏情况。") from e
    finally:
        source.close()
    if not header:
        raise ValueError(f"{path.name} 没有表头或数据。")
    selected = (sheet or names[0]) if names else ""
    return Table(path.name, header, rows, row_numbers=numbers, sheet_name=selected)


def preview(path: Path, sheet: str = "") -> dict:
    """Read a bounded sample using the very same header, encoding and formula rules as run()."""
    names = []
    sheet = sheet.strip()
    limit = 20 if sheet == "对账概览" and path.suffix.lower() == ".xlsx" else 6
    try:
        t = _read(path, sheet, Budget(), limit=limit, names=names)
    except ValueError as exc:
        # A cover page may not have a usable table. Point to the other tabs without
        # silently previewing a different worksheet than the one run() would process.
        if len(names) > 1:
            raise ValueError(f"{exc} 可选工作表包括「{'」「'.join(names[:8])}」。") from exc
        raise
    if sum(map(len, t.header)) > 65536 or any(len(h) > 8192 for h in t.header):
        raise ValueError("表头过长，无法预览。请缩短列名后重试。")

    def display(value):
        s = value if isinstance(value, str) else _str(value)
        return s if len(s) <= 240 else s[:239] + "…"

    return {
        "headers": t.header,
        "sheets": names,
        "rows": [[display(value) for value in row] for row in t.rows],
    }


def _names(value):
    return [x.strip() for x in re.split("[,，\n]", value) if x.strip()]


def _indices(table, columns, default=None):
    names = [columns.strip()] if columns.strip() in table.header else _names(columns)
    if not names:
        if default is None:
            raise ValueError("请填写列名。")
        return list(default)
    if len(set(names)) != len(names):
        raise ValueError("输入的列名不能重复。")
    result = []
    for name in names:
        if name not in table.header:
            raise ValueError(
                f"{table.name} 找不到列「{name}」。现有列包括 {'、'.join(table.header[:12])}。"
            )
        result.append(table.header.index(name))
    return result


def _one(table, column):
    idx = _indices(table, column, [0])
    if len(idx) != 1:
        raise ValueError("此处只需填写一个列名。")
    return idx[0]


def _extra(header, *names):
    result = list(header)
    for base in names:
        name = base
        i = 2
        while name in result:
            name = f"{base}_{i}"
            i += 1
        result.append(name)
    return result


def _key(row, cols):
    return tuple(_str(row[i]) for i in cols)


_MONEY_CHARS = str.maketrans(
    "０１２３４５６７８９，．＋－（）−￥＄\u00a0\u202f\u3000",
    "0123456789,.+-()-¥$   ",
)
_MONEY = re.compile(
    r"(?P<first>[+-]?) *(?:(?:人民币|CNY|RMB|USD|EUR|HKD) *)?"
    r"(?:(?:HK\$|[¥$€£]) *)?(?P<second>[+-]?) *"
    r"(?P<amount>(?:(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?: \d{3})+|\d+)(?:\.\d*)?|\.\d+)"
    r"(?:[eE][+-]?\d+)?) *(?:元|圆|人民币|美元|CNY|RMB|USD|EUR|HKD)?(?P<trailing>-?)",
    re.IGNORECASE,
)


def _number(value, where):
    original = _str(value)
    s = original.translate(_MONEY_CHARS)
    enclosing = s.startswith("(") and s.endswith(")")
    if enclosing:
        s = s[1:-1].strip()
    match = _MONEY.fullmatch(s) if len(s) <= 128 else None
    if match:
        sign = ("-" if enclosing else "") + match["first"] + match["second"] + match["trailing"]
    if not match or len(sign) > 1:
        raise ValueError(f"{where} 的「{original[:32] or '空白'}」不是有效数值。")
    try:
        number = Decimal(sign + match["amount"].replace(",", "").replace(" ", ""))
    except InvalidOperation as exc:
        raise ValueError(f"{where} 数值无效。") from exc
    if number.adjusted() > 24 or number.as_tuple().exponent < -15:
        raise ValueError(f"{where} 数值位数超出支持范围，请检查数据。")
    return number


def _fee_rate(value):
    text = (_str(value) or "0").translate(_MONEY_CHARS).replace("％", "%").removesuffix("%").strip()
    if not re.fullmatch(r"(?:\d{1,3}(?:\.\d{1,6})?|\.\d{1,6})", text) or Decimal(text) > 100:
        raise ValueError("左表手续费率应在 0% 到 100% 之间，最多 6 位小数，例如 0.6%。")
    return Decimal(text) / 100


def _fee(value, rate):
    # Round on individual transactions, including reversals, before grouping by the key.
    return (value * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _match_cols(tables, o):
    left, right = tables
    a = _indices(left, o["left_key"], [0])
    b = _indices(right, o["right_key"], [0])
    if len(a) != len(b):
        raise ValueError("两表的匹配列数量必须相同，请按相同顺序填写。")
    return a, b


@dataclass
class Group:
    count: int = 0
    total: Decimal = Decimal(0)
    low: Decimal = Decimal(0)
    high: Decimal = Decimal(0)
    fee: Decimal = Decimal(0)


def _records(table, cols, amount):
    amount_idx = _one(table, amount) if amount else None
    for line, row in zip(table.row_numbers, table.rows):
        value = Decimal(0)
        if amount_idx is not None:
            value = _number(row[amount_idx], f"{table.name} 第 {line} 行「{amount}」")
        yield _key(row, cols), line, value


def _stats(table, cols, amount, strict=False, rate=0):
    groups = {}
    for key, line, value in _records(table, cols, amount):
        if strict and "" in key:
            raise ValueError(f"{table.name} 第 {line} 行的匹配值为空，请补全后再对账。")
        if key not in groups:
            groups[key] = Group(low=value, high=value)
        g = groups[key]
        g.count += 1
        g.total += value
        g.low = min(g.low, value)
        g.high = max(g.high, value)
        if rate:
            g.fee += _fee(value, rate)
    return groups


def _trace(tables, cols, amounts, rate, keys, diffs):
    statuses = {row[: len(keys)]: row[len(keys)] for row in diffs}
    header = _extra(keys, "核对结果", "来源", "文件名", "工作表", "原始行号")
    if amounts[0]:
        header = _extra(header, "原始金额")
    if rate:
        header = _extra(header, "左表手续费", "左表扣费后")

    def records():
        for side, t, indices, amount in zip(("左表", "右表"), tables, cols, amounts):
            for key, line, value in _records(t, indices, amount):
                if key not in statuses:
                    continue
                row = key + (statuses[key], side, t.name, t.sheet_name or "CSV", line)
                if amount:
                    row += (value,)
                if rate and side == "左表":
                    fee = _fee(value, rate)
                    row += (fee, value - fee)
                elif rate:
                    row += (None, None)
                yield row

    rows = list(_bounded(records(), header))
    rows.sort(key=lambda r: r[: len(keys)])
    return Table("异常定位", header, rows, len(keys))


def _reconcile(tables, o):
    left, right = tables
    a, b = _match_cols(tables, o)
    am = o["left_amount"].strip() or o["right_amount"].strip()
    bm = o["right_amount"].strip() or am
    tol = _number(o["tolerance"] or "0", "金额容差")
    if tol < 0:
        raise ValueError("允许的金额差不能为负数。")
    rate = _fee_rate(o["fee_rate"])
    if rate and not am:
        raise ValueError("启用手续费时请填写金额列，或将费率设为 0。")
    x, y = _stats(left, a, am, True, rate), _stats(right, b, bm, True)
    keys = [left.header[i] for i in a]
    header = _extra(keys, "核对结果", "左表笔数", "右表笔数")
    if am:
        header = _extra(header, "左表金额", "右表金额", "差额（左减右）")
    if rate:
        header = _extra(header, "左表手续费", "左表扣费后", "差额（扣费后减右）")
    details, diffs = [], []
    counts = Counter()
    missing = Group()
    for key in dict.fromkeys([*x, *y]):
        lgroup, rgroup = x.get(key, missing), y.get(key, missing)
        c1, c2 = lgroup.count, rgroup.count
        s1, s2 = lgroup.total, rgroup.total
        fee = lgroup.fee
        diff = s1 - fee - s2
        if not c1 or not c2:
            status = "仅左表" if c1 else "仅右表"
        elif abs(diff) > tol:
            status = "金额和笔数不符" if c1 != c2 else "金额不符"
        else:
            status = "笔数不符" if c1 != c2 else "一致"
        row = key + (status, c1, c2)
        if am:
            row += (s1, s2, s1 - s2)
        if rate:
            row += (fee, s1 - fee, diff)
        counts[status] += 1
        details.append(row)
        if status != "一致":
            diffs.append(row)
    info = [
        ("左表", left.name),
        ("右表", right.name),
        ("左表笔数", len(left.rows)),
        ("右表笔数", len(right.rows)),
        ("匹配值总组数", len(details)),
        ("一致组数", counts["一致"]),
        ("差异组数", len(diffs)),
    ]
    if am:
        sums = [sum(v.total for v in group.values()) for group in (x, y)]
        info += [
            ("左表金额合计", sums[0]),
            ("右表金额合计", sums[1]),
            ("总差额（左减右）", sums[0] - sums[1]),
            ("允许的金额差", tol),
        ]
        if rate:
            fees = sum(v.fee for v in x.values())
            info += [
                ("左表费率", f"{(rate * 100).normalize():f}%"),
                ("左表手续费合计", fees),
                ("左表扣费后合计", sums[0] - fees),
                ("总差额（扣费后减右）", sums[0] - fees - sums[1]),
            ]
    for label in ("仅左表", "仅右表", "金额不符", "笔数不符", "金额和笔数不符"):
        info.append((label + "组数", counts[label]))
    report = [
        Table("差异明细", header, diffs, len(a)),
        Table("全部明细", header, details, len(a)),
        Table("对账概览", ["项目", "结果"], info),
    ]
    if o["trace"]:
        report.append(_trace(tables, (a, b), (am, bm), rate, keys, diffs))
    return report


def _summary(t, o):
    cols = _indices(t, o["columns"], [0])
    amount = o["amount"].strip()
    header = _extra([t.header[i] for i in cols], "笔数")
    rows = []
    if amount:
        header = _extra(header, f"{amount}合计", "平均值", "最小值", "最大值")
    for key, group in _stats(t, cols, amount).items():
        metrics = ()
        if amount:
            mean = (group.total / group.count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            metrics = (group.total, mean, group.low, group.high)
        rows.append(key + (group.count,) + metrics)
    return Table("分组汇总", header, rows)


def _bounded(rows, header):
    budget = Budget()
    budget.add(header)
    for row in rows:
        budget.add(row)
        yield row


def _merge(tables, o):
    columns = list(dict.fromkeys(name for t in tables for name in t.header))
    header = _extra(columns, "来源文件") if o["source"] else columns

    def combined():
        for t in tables:
            by_name = {v: i for i, v in enumerate(t.header)}
            indices = [by_name.get(c) for c in columns]
            suffix = (t.name,) if o["source"] else ()
            for row in t.rows:
                yield tuple(row[j] if j is not None else None for j in indices) + suffix

    return Table("合并结果", header, list(_bounded(combined(), header)))


def _lookup(tables, o):
    left, right = tables
    a, b = _match_cols(tables, o)
    add = _indices(right, o["columns"], [i for i in range(len(right.header)) if i not in b])
    mapping = {}
    for line, row in zip(right.row_numbers, right.rows):
        key = _key(row, b)
        if "" in key:
            raise ValueError(f"右表第 {line} 行的匹配值为空，请先补全。")
        if key in mapping:
            raise ValueError(f"右表第 {line} 行的匹配值「{' / '.join(key)[:80]}」重复，请先去重。")
        mapping[key] = tuple(row[i] for i in add)
    header = _extra(left.header, *(right.header[i] for i in add), "匹配结果")

    def joined():
        for row in left.rows:
            match = mapping.get(_key(row, a))
            if match is None:
                yield row + (None,) * len(add) + ("未匹配",)
            else:
                yield row + match + ("已匹配",)

    return Table("匹配结果", header, list(_bounded(joined(), header)), -1)


def _split(t, o):
    if not t.rows:
        raise ValueError("表头下没有可拆分的数据。")
    groups = {}
    column = _one(t, o["column"]) if o["mode"] == "group" else None
    for i, row in enumerate(t.rows):
        key = _str(row[column]) if column is not None else f"第{i // int(o['n']) + 1}份"
        groups.setdefault(key, []).append(row)
        if len(groups) > 100:
            raise ValueError("拆分结果超过 100 份，请调整依据列或增加每份行数。")
    return [Table(key or "空白", t.header, rows) for key, rows in groups.items()]


def _dedupe(t, o):
    cols = _indices(t, o["columns"], range(len(t.header)))
    keys = [_key(r, cols) for r in t.rows]
    if o["keep"] in ("unique", "duplicates"):
        counts = Counter(keys)
        rows = [r for r, key in zip(t.rows, keys) if (counts[key] == 1) == (o["keep"] == "unique")]
    else:
        seq = range(len(keys))
        if o["keep"] == "first":
            seq = reversed(seq)
        indices = {keys[i]: i for i in seq}
        rows = [t.rows[i] for i in sorted(indices.values())]
    return Table("去重结果", t.header, rows)


def _filter(t, o):
    col = _one(t, o["column"])
    op = o["op"]
    target = o["value"].strip()
    if not target and op not in ("empty", "filled"):
        raise ValueError("请填写比较值，或选择判断空白。")
    if o["ignore_case"]:
        target = target.casefold()
    numeric = op in ("gt", "ge", "lt", "le")
    if numeric:
        threshold = _number(target, "比较值")

    def matches(i, row):
        v = _str(row[col])
        if numeric:
            if not v:
                return False
            n = _number(v, f"第 {t.row_numbers[i - 1]} 行")
            return {
                "gt": n > threshold,
                "ge": n >= threshold,
                "lt": n < threshold,
                "le": n <= threshold,
            }[op]
        if o["ignore_case"]:
            v = v.casefold()
        return {
            "contains": target in v,
            "exclude": target not in v,
            "eq": v == target,
            "ne": v != target,
            "starts": v.startswith(target),
            "ends": v.endswith(target),
            "empty": not v,
            "filled": bool(v),
        }[op]

    return Table("筛选结果", t.header, [r for i, r in enumerate(t.rows, 1) if matches(i, r)])


def _columns_result(t, o):
    cols = _indices(t, o["columns"])
    if o["mode"] == "drop":
        cols = [i for i in range(len(t.header)) if i not in cols]
    if not cols:
        raise ValueError("请至少保留一列。")
    header = _names(o["rename"]) or [t.header[i] for i in cols]
    if len(header) != len(cols) or len(set(header)) != len(header):
        raise ValueError("新列名须唯一，数量须与输出列数相同。")
    return Table("提取结果", header, [tuple(r[i] for i in cols) for r in t.rows])


def _clean(t, o):
    cols = set(_indices(t, o["columns"], range(len(t.header))))
    trans = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}

    def clean(v):
        if not isinstance(v, str):
            return v
        v = (
            v.replace("\u200b", "")
            .replace("\ufeff", "")
            .replace("\xa0", " ")
            .replace("\u3000", " ")
            .strip()
        )
        if o["collapse"]:
            v = " ".join(v.split())
        return v.translate(trans) if o["narrow"] else v

    return Table(
        "清理结果",
        t.header,
        [tuple(clean(v) if j in cols else v for j, v in enumerate(row)) for row in t.rows],
    )


def _transform(tool, tables, o):
    if tool == "sheet_reconcile":
        return _reconcile(tables, o)
    if tool == "sheet_convert":
        return [Table(Path(t.name).stem, t.header, t.rows) for t in tables]
    if tool == "sheet_split":
        return _split(tables[0], o)
    if tool == "sheet_lookup":
        return [_lookup(tables, o)]
    if tool == "sheet_merge":
        return [_merge(tables, o)]
    single = {
        "sheet_dedupe": _dedupe,
        "sheet_filter": _filter,
        "sheet_summary": _summary,
        "sheet_columns": _columns_result,
        "sheet_clean": _clean,
    }
    return [single[tool](tables[0], o)]


def _csv_value(value):
    # CSV has no text type. Quote possible formulas for spreadsheet readers.
    if isinstance(value, str):
        s = value.lstrip().lstrip("\ufeff\u200b").lstrip()
        if s.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) and not re.fullmatch(
            r"[+-]?\d+(?:\.\d+)?", s
        ):
            return "'" + value
    return value


def _xlsx(path, tables):
    book = Workbook(write_only=True)
    fill = PatternFill("solid", fgColor="16546A")
    font = Font(bold=True, color="FFFFFF")
    align = Alignment(vertical="center")
    highlight = PatternFill("solid", fgColor="FCE2CF")
    match = PatternFill("solid", fgColor="D6F1E1")
    pale = PatternFill("solid", fgColor="EEF5F6")
    key_font = Font(bold=True, color="12485D")
    tabs = {"差异明细": "DF7959", "全部明细": "41958C", "对账概览": "16546A", "异常定位": "C48B37"}
    for t in tables:
        ws = book.create_sheet(t.name if len(tables) > 1 else "数据")
        overview = ws.title == "对账概览"
        ws.freeze_panes = "B2" if t.status_col is not None else "A2"
        ws.row_dimensions[1].height = 25
        if ws.title in tabs:
            ws.sheet_properties.tabColor = tabs[ws.title]
            ws.print_title_rows = "1:1"
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.page_setup.fitToWidth = 1
            ws.page_setup.fitToHeight = 0
            ws.page_setup.orientation = "portrait" if overview else "landscape"
        if overview:
            ws.sheet_view.showGridLines = False
            ws.sheet_format.defaultRowHeight = 22
        for i, title in enumerate(t.header):
            width = max(
                sum(2 if east_asian_width(c) in ("W", "F") else 1 for c in _str(r[i])[:44])
                for r in [t.header, *t.rows[:25]]
            )
            ws.column_dimensions[get_column_letter(i + 1)].width = min(
                44, max(25 if overview else 13, width + 4)
            )

        def cell(value, heading=False, ws=ws):
            if isinstance(value, Decimal) and len(value.as_tuple().digits) > 15:
                value = format(value, "f")
            c = WriteOnlyCell(ws, value=value)
            if isinstance(value, str):
                c.data_type = "s"  # Untrusted text, including =... and #REF!, must stay literal.
            elif isinstance(value, Decimal):
                places = min(15, max(2, -value.as_tuple().exponent))
                c.number_format = "#,##0.00" + "#" * (places - 2)
            if heading:
                c.fill, c.font, c.alignment = fill, font, align
            return c

        ws.append([cell(value, True) for value in t.header])
        for n, row in enumerate(t.rows):
            values = [cell(v) if isinstance(v, (str, Decimal)) else v for v in row]
            if t.status_col is not None:
                status = values[t.status_col]
                status.fill = match if status.value in ("一致", "已匹配") else highlight
            if overview:
                values = [cell(v) for v in row]
                if row[0] == "差异组数" or row[0].startswith("总差额"):
                    for c in values:
                        c.fill = highlight if row[1] else match
                        c.font = key_font
                elif n % 2 == 0:
                    for c in values:
                        c.fill = pale
            ws.append(values)
        ws.auto_filter.ref = f"A1:{get_column_letter(len(t.header))}{len(t.rows) + 1}"
    book.save(path)


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    meta = next((t for t in TOOLS if t["id"] == tool_id), None)
    if not meta or not meta["min"] <= len(files) <= meta["max"]:
        raise ValueError("工具或输入文件数量不正确。")
    o = {f["key"]: options.get(f["key"], f["default"]) for f in meta["fields"]}
    budget = Budget()
    first_sheet = o["sheet"].strip()
    second_sheet = o.get("right_sheet", "").strip() or first_sheet
    tables = [
        _read(path, first_sheet if i == 0 else second_sheet, budget) for i, path in enumerate(files)
    ]
    with localcontext() as ctx:
        ctx.prec = 55
        result = _transform(tool_id, tables, o)
    output_budget = Budget()
    for t in result:
        output_budget.add(t.header)
        if any(len(name) > 32767 or _ILLEGAL_XML.search(name) for name in t.header):
            raise ValueError("输出列名过长或包含非法字符，请先修改列名。")
        for row in t.rows:
            output_budget.add(row)

    separate = tool_id in ("sheet_split", "sheet_convert")
    batches = [[t] for t in result] if separate else [result]
    paths = []
    for i, batch in enumerate(batches, 1):
        stem = meta["name"]
        if separate:
            name = re.sub(r"[^\w.-]", "_", batch[0].name).strip(" ._")[:45] or "数据"
            stem = f"{i:03d}_{name}"
        if o.get("fmt") == "csv":
            path = out / (stem + ".csv")
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(map(_csv_value, batch[0].header))
                writer.writerows(map(_csv_value, row) for row in batch[0].rows)
        else:
            path = out / (stem + ".xlsx")
            _xlsx(path, batch)
        paths.append(path)
    return paths
