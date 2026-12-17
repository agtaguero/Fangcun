import csv
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook

from plugins import sheet


class TestSheet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.i = 0

    def csv(self, content, name="左表.csv", encoding="utf-8"):
        path = self.root / name
        path.write_text(content, encoding=encoding)
        return path

    def apply(self, tool, *paths, **opts):
        self.i += 1
        out = self.root / f"out-{self.i}"
        out.mkdir()
        results = sheet.run("sheet_" + tool, list(paths), opts, out)
        for path in results:
            self.assertTrue(path.is_file())
            self.assertEqual(path.resolve().parent, out)
        return results

    @staticmethod
    def rows(path, title=None):
        if path.suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                return list(map(tuple, csv.reader(stream)))
        book = load_workbook(path)
        try:
            return list((book[title] if title else book.active).values)
        finally:
            book.close()

    def test_examples(self):
        base = Path(__file__).resolve().parents[1] / "static" / "examples"
        (path,) = self.apply("reconcile", base / "a.csv", base / "b.csv", left_amount="金额")
        self.assertEqual(dict(self.rows(path, "对账概览"))["总差额（左减右）"], 81)
        self.assertEqual(
            [r[1] for r in self.rows(path)[1:]], ["金额不符", "笔数不符", "仅左表", "仅右表"]
        )

    def test_compound_reconcile_tolerance_and_refunds(self):
        a = self.csv(
            '编号,日期,实收\n01,周一,0.10\n01,周一,0.20\n01,周二,"￥1,200"\n02,周一,(8.5)\n'
        )
        b = self.csv(
            "时间,流水号,结算\n周一,01,0.2\n周一,01,0.11\n周二,01,1000\n周一,02,-8.50\n", "右.csv"
        )
        (path,) = self.apply(
            "reconcile",
            a,
            b,
            left_key="编号，日期",
            right_key="流水号,时间",
            left_amount="实收",
            right_amount="结算",
            tolerance="0.01",
        )
        self.assertEqual(self.rows(path)[1:], [("01", "周二", "金额不符", 1, 1, 1200, 1000, 200)])
        self.assertEqual(
            self.rows(path, "全部明细")[1], ("01", "周一", "一致", 2, 2, 0.3, 0.31, -0.01)
        )
        self.assertEqual(self.rows(path, "全部明细")[-1][2], "一致")

    def test_reconcile_keys_only_and_invalid_numbers(self):
        a = self.csv("id,金额\n001,no\n001,23\n")
        b = self.csv("id,金额\n001,0\n", "b.csv")
        (path,) = self.apply("reconcile", a, b)
        self.assertEqual(self.rows(path)[1], ("001", "笔数不符", 2, 1))
        with self.assertRaisesRegex(ValueError, "有效数值"):
            self.apply("reconcile", a, b, left_amount="金额")
        with self.assertRaisesRegex(ValueError, "为空"):
            self.apply("reconcile", self.csv("id,金额\n,12\n"), b)
        with self.assertRaisesRegex(ValueError, "不能为负"):
            self.apply("reconcile", a, b, tolerance="-0.01")

    def test_merge_reorders_and_keeps_numbers(self):
        a = self.csv("姓名,编号\n小明,3\n", encoding="gb18030")
        b = self.root / "b.xlsx"
        wb = Workbook()
        wb.active.append(["编号", "金额", "姓名"])
        wb.active.append([2, 12.5, "小王"])
        wb.active["A2"].number_format = "0000"
        wb.save(b)
        (path,) = self.apply("merge", a, b)
        self.assertEqual(
            self.rows(path),
            [
                ("姓名", "编号", "金额", "来源文件"),
                ("小明", "3", None, "左表.csv"),
                ("小王", "0002", 12.5, "b.xlsx"),
            ],
        )

    def test_split_groups_paths_and_fixed_size(self):
        p = self.csv("客户,金额\n../../A,1\nA,2\n../../A,3\n,4\n")
        results = self.apply("split", p, fmt="csv")
        self.assertEqual(len(set(results)), 3)
        self.assertEqual(
            self.rows(results[0]), [("客户", "金额"), ("../../A", "1"), ("../../A", "3")]
        )
        pieces = self.apply("split", p, mode="rows", n=3)
        self.assertEqual([len(self.rows(f)) for f in pieces], [4, 2])
        with self.assertRaisesRegex(ValueError, "100 份"):
            self.apply("split", self.csv("id\n" + "\n".join(map(str, range(101)))))

    def test_dedupe_stable_order(self):
        p = self.csv("名称,序号\nA,1\nB,2\nA,3\n")
        for mode, expected in [
            ("first", ["1", "2"]),
            ("last", ["2", "3"]),
            ("unique", ["2"]),
            ("duplicates", ["1", "3"]),
        ]:
            with self.subTest(mode=mode):
                (path,) = self.apply("dedupe", p, columns="名称", keep=mode)
                self.assertEqual([r[1] for r in self.rows(path)[1:]], expected)

    def test_filter_text_numbers_and_blank(self):
        p = self.csv('名称,金额\nAPPLE,"1,000.50"\napple,\nBarry,31\n')
        for op, col, value, expected in [
            ("contains", "名称", "pp", ["APPLE", "apple"]),
            ("empty", "金额", "", ["apple"]),
            ("ge", "金额", "1000.5", ["APPLE"]),
        ]:
            (path,) = self.apply("filter", p, column=col, value=value, op=op)
            self.assertEqual([r[0] for r in self.rows(path)[1:]], expected)

    def test_convert_utf16_and_csv_formula_escape(self):
        p = self.csv("编号\t备注\n001\t=1+2\n002\t @abc\n003\t-3.00\n", encoding="utf-16")
        (xlsx,) = self.apply("convert", p)
        wb = load_workbook(xlsx)
        self.assertEqual(wb.active["B2"].data_type, "s")
        self.assertEqual(wb.active["A2"].value, "001")
        wb.close()
        (path,) = self.apply("convert", xlsx, fmt="csv")
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            self.rows(path)[1:], [("001", "'=1+2"), ("002", "' @abc"), ("003", "-3.00")]
        )

    def test_missing_and_cached_formulas(self):
        path = self.root / "input.xlsx"
        wb = Workbook()
        ws = wb.create_sheet("指定")
        ws.append(["金额"])
        ws.append(["=1+2"])
        wb.save(path)
        with self.assertRaisesRegex(ValueError, "重新计算"):
            self.apply("convert", path, sheet="指定")
        saved = self.root / "cached.xlsx"
        with ZipFile(path) as source, ZipFile(saved, "w") as target:
            for item in source.infolist():
                data = source.read(item)
                if item.filename.endswith("sheet2.xml"):
                    data = data.replace(b"<v></v>", b"<v>3</v>")
                target.writestr(item, data)
        (result,) = self.apply("convert", saved, sheet="指定")
        self.assertEqual(self.rows(result), [("金额",), (3,)])

    def test_summary_precise_average(self):
        p = self.csv("地区,渠道,金额\n华北,门店,3.005\n华北,门店,0.005\n华北,网店,8.20\n")
        (path,) = self.apply("summary", p, columns="地区,渠道", amount="金额")
        self.assertEqual(self.rows(path)[1], ("华北", "门店", 2, 3.01, 1.51, 0.005, 3.005))
        (counts,) = self.apply("summary", p)
        self.assertEqual(self.rows(counts)[1], ("华北", 3))

    def test_lookup_different_keys_duplicate_and_missing(self):
        a = self.csv("姓名,编号\n甲,1\n乙,2\n")
        b = self.csv("id,姓名\n1,张三\n", "右.csv")
        (result,) = self.apply("lookup", a, b, left_key="编号")
        self.assertEqual(
            self.rows(result),
            [
                ("姓名", "编号", "姓名_2", "匹配结果"),
                ("甲", "1", "张三", "已匹配"),
                ("乙", "2", None, "未匹配"),
            ],
        )
        with self.assertRaisesRegex(ValueError, "重复"):
            self.apply("lookup", a, self.csv("id,列\n1,a\n1,b\n", "右.csv"), left_key="编号")

    def test_clean_then_select(self):
        p = self.csv('id;姓名;类型\n01;"  Ａ　Ｂ\nＣ\u200b";  保留  \n')
        (clean,) = self.apply("clean", p, columns="姓名", collapse=True, narrow=True)
        (selected,) = self.apply("columns", clean, columns="类型,姓名", rename="类别,客户")
        self.assertEqual(self.rows(selected), [("类别", "客户"), ("  保留  ", "A B C")])
        (dropped,) = self.apply("columns", clean, columns="姓名", mode="drop")
        self.assertEqual(self.rows(dropped)[0], ("id", "类型"))

    def test_invalid_data(self):
        for value, error in [
            ("", "表头"),
            ("a,a\n1,2", "重复"),
            ("a,b\n1,2,3", "超过表头"),
            ("a,b\n1,\x00", "非法字符"),
            ("a,b\n1," + "A" * 32768, "32767"),
        ]:
            with self.assertRaisesRegex(ValueError, error):
                self.apply("convert", self.csv(value))
        with self.assertRaisesRegex(ValueError, "找不到"):
            self.apply("summary", self.csv("a,b\n1,2\n"), columns="不存在")
        with self.assertRaisesRegex(ValueError, "无法读取"):
            self.apply("convert", self.csv("hello", "broken.xlsx"))

    def test_preview_csv_limited_and_padded(self):
        p = self.csv(
            "\n 编号 ;金额;备注\n001;1\n002;2;  保留  \n003;3;=1+1\n\n004;4;;\n005;5;甲\n"
            + "006;6;"
            + "长" * 400
            + "\n007;7;超出预览;多余列\n",
            encoding="gb18030",
        )
        data = sheet.preview(p)
        self.assertEqual(data["headers"], ["编号", "金额", "备注"])
        self.assertEqual(data["sheets"], [])
        self.assertEqual(len(data["rows"]), 6)
        self.assertEqual(data["rows"][0], ["001", "1", ""])
        self.assertEqual(data["rows"][1][-1], "  保留  ")
        self.assertEqual(data["rows"][2][-1], "=1+1")
        self.assertEqual(data["rows"][-1][-1], "长" * 239 + "…")
        with self.assertRaisesRegex(ValueError, "超过表头"):
            self.apply("convert", p)

    def test_preview_excel_selection_and_limits(self):
        p = self.root / "预览.xlsx"
        wb = Workbook()
        wb.active.title = "示例"
        wb.active.append(["序号", "是否"])
        wb.active.append([1, False])
        wb.active["A2"].number_format = "00000"
        ws = wb.create_sheet("对账概览")
        ws.append(["项目", "结果"])
        for i in range(29):
            ws.append([str(i), i + 1])
        ws = wb.create_sheet("详情")
        ws.append(["项目"])
        for i in range(6):
            ws.append([i])
        ws.append(["=1+1"])
        wb.save(p)
        self.assertEqual(
            sheet.preview(p),
            {
                "headers": ["序号", "是否"],
                "sheets": ["示例", "对账概览", "详情"],
                "rows": [["00001", "False"]],
            },
        )
        self.assertEqual(len(sheet.preview(p, "详情")["rows"]), 6)
        self.assertEqual(len(sheet.preview(p, "对账概览")["rows"]), 20)
        with self.assertRaisesRegex(ValueError, "找不到工作表.*详情"):
            sheet.preview(p, "缺失")
        with self.assertRaisesRegex(ValueError, "重新计算"):
            self.apply("convert", p, sheet="详情")

    def test_preview_rejects_unsupported_and_malformed_files(self):
        for data, name, message in [
            ("a,b\n", "数据.txt", "仅支持"),
            ("abc", "数据.xlsx", "无法读取"),
            ("a,a\n", "数据.csv", "重复列名"),
            ("\n\n", "数据.csv", "没有表头"),
            ("x" * 8193, "数据.csv", "表头过长"),
        ]:
            with (
                self.subTest(name=name, error=message),
                self.assertRaisesRegex(ValueError, message),
            ):
                sheet.preview(self.csv(data, name))

    def test_reconcile_fee_per_payment_refund_and_tolerance(self):
        a = self.csv("订单号,金额\nA,0.5\nA,0.5\nB,-0.50\nC,100\nD,100\n")
        b = self.csv("订单号,入账\nA,0.49\nA,0.49\nB,-0.49\nC,98.99\nD,98.98\n", "右.csv")
        for fee_rate in ("1%", "1", "１％"):
            (path,) = self.apply(
                "reconcile",
                a,
                b,
                left_amount="金额",
                right_amount="入账",
                fee_rate=fee_rate,
                tolerance="0.01",
                trace=True,
            )
            all_rows = self.rows(path, "全部明细")
            self.assertEqual(all_rows[1], ("A", "一致", 2, 2, 1, 0.98, 0.02, 0.02, 0.98, 0))
            self.assertEqual(all_rows[2][-3:], (-0.01, -0.49, 0))
            self.assertEqual(all_rows[3][1], "一致")
            self.assertEqual(
                self.rows(path)[1:], [("D", "金额不符", 1, 1, 100, 98.98, 1.02, 1, 99, 0.02)]
            )
            overview = dict(sheet.preview(path, "对账概览")["rows"])
            self.assertEqual(len(overview), 20)
            self.assertEqual(overview["左表费率"], "1%")
            self.assertEqual(overview["左表手续费合计"], "2.01")
            self.assertEqual(overview["总差额（左减右）"], "2.04")
            self.assertEqual(overview["总差额（扣费后减右）"], "0.03")
            self.assertEqual(overview["金额不符组数"], "1")
            source = self.rows(path, "异常定位")
            self.assertEqual(len(source), 3)
            self.assertEqual(source[1][-4:], (6, 100, 1, 99))
            self.assertEqual(source[2][-4:], (6, 98.98, None, None))

    def test_different_sheet_names_and_trace_real_rows(self):
        def book(name, title, amount):
            path = self.root / name
            wb = Workbook()
            ws = wb.create_sheet(title)
            ws["A3"], ws["B3"] = "流水", "金额"
            ws["A9"], ws["B9"] = "A01", amount
            wb.save(path)
            return path

        a = book("a.xlsx", "订单", 10)
        b = book("b.xlsx", "流水", 8)
        (path,) = self.apply(
            "reconcile", a, b, sheet="订单", right_sheet="流水", left_amount="金额", trace=True
        )
        self.assertEqual(
            self.rows(path, "异常定位")[1:],
            [
                ("A01", "金额不符", "左表", "a.xlsx", "订单", 9, 10),
                ("A01", "金额不符", "右表", "b.xlsx", "流水", 9, 8),
            ],
        )
        (lookup,) = self.apply("lookup", a, b, sheet="订单", right_sheet="流水")
        self.assertEqual(self.rows(lookup)[1], ("A01", 10, 8, "已匹配"))

    def test_trace_csv_gaps_and_quoted_line_breaks(self):
        a = self.csv('id,备注\nA,"一\n二"\n\nA,三\nB,四\n')
        b = self.csv("id\nB\nC\n", "b.csv")
        (path,) = self.apply("reconcile", a, b, trace=True)
        self.assertEqual([r[-1] for r in self.rows(path, "异常定位")[1:]], [2, 4, 3])
        counts = dict(self.rows(path, "对账概览"))
        self.assertEqual(counts["仅左表组数"], 1)
        self.assertEqual(counts["仅右表组数"], 1)
        self.assertEqual(counts["一致组数"], 1)

    def test_money_formats_and_ambiguous_input(self):
        a = self.csv(
            "业务;金额\nA;人民币 ￥１，２３４．５６ 元\nB;（CNY 1 234.56）\n"
            "C;¥ −1.25\nD;1\u202f000.55-\nE;USD 300.50\n"
        )
        (path,) = self.apply("summary", a, amount="金额")
        self.assertEqual(
            [r[2] for r in self.rows(path)[1:]], [1234.56, -1234.56, -1.25, -1000.55, 300.5]
        )
        for value in ("1,23", "1 23", "(-5)", "-5-", "10%", "零", "NaN", ""):
            a = self.csv(f"业务;金额\n\nA;{value}\n")
            with self.assertRaisesRegex(ValueError, "第 3 行.*有效数值"):
                self.apply("summary", a, amount="金额")

    def test_bad_fee_settings(self):
        a = self.csv("id,金额\nA,10\n")
        b = self.csv("id,金额\nA,10\n", "b.csv")
        with self.assertRaisesRegex(ValueError, "填写金额列"):
            self.apply("reconcile", a, b, fee_rate="0.6")
        for value in ("0.5%%", "100.01", "-0.5", "零", "0.0000001"):
            with self.assertRaisesRegex(ValueError, "费率"):
                self.apply("reconcile", a, b, left_amount="金额", fee_rate=value)
