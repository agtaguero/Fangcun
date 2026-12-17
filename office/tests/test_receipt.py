"""Checks for local extraction, duplicate flags and review-ready spreadsheets."""

import hashlib
import shutil
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import openpyxl
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter

from plugins import receipt

SAMPLES = Path(__file__).resolve().parents[1] / "static" / "examples"
SHOP = SAMPLES / "receipt-shop.pdf"
COPY = SAMPLES / "receipt-copy.pdf"
SCAN = SAMPLES / "receipt-scan.png"


class CandidateTests(unittest.TestCase):
    def parse(self, text):
        return receipt._parse(text, "PDF 文字层")

    def test_chinese_tax_invoice_and_negative_amount(self):
        result = self.parse(
            "发 票 号 码：００００ ０１２３ ９９８８\n"
            "购买方名称：虚构采购处 销售方名称：模拟商户甲 纳税人识别号：12345678\n"
            "开票日期：2024年2月29日\n税额合计：10.25\n合计：100.00\n"
            "价税合计（大写）负壹仟元整\n（小写）人民币 -1,000.00 元"
        )
        self.assertEqual(
            result.values,
            {
                "票号": "000001239988",
                "日期": date(2024, 2, 29),
                "商家": "模拟商户甲",
                "金额": Decimal(-1000),
                "币种": "CNY",
            },
        )
        self.assertIn("小写", result.evidence["金额"])

    def test_english_and_non_tax_total(self):
        result = self.parse(
            "Receipt No. r-00089\nSeller: Fiction Paper\nDate: 2026/3/12\n"
            "Subtotal: 10\nVAT total: 1\nGrand Total: (USD 11.00)"
        )
        self.assertEqual(result.values["金额"], Decimal("-11.00"))
        self.assertEqual(result.values["票号"], "R-00089")
        self.assertEqual(result.values["商家"], "Fiction Paper")
        self.assertEqual(result.values["币种"], "USD")
        self.assertIn("含税口径", "".join(result.notes))

    def test_missing_and_invalid_stay_blank(self):
        page = self.parse(
            "订单号：12345678\n商户编号：998877\n开票日期：2023年2月29日\n"
            "销售方纳税人识别号：912345\n购买方名称：收货人\n"
            "税额合计：300.00\n不含税合计：168.00\n小计 900.00\n"
            "合计：1234,56.00\n含税合计：12.345\nDue date: 2026-01-02"
        )
        self.assertEqual(page.values, {})

    def test_conflicting_candidates_stay_blank_with_evidence(self):
        page = self.parse(
            "发票号码：00012345\n发票号码：00012349\n含税合计：100 元\n含税合计：180 元"
        )
        self.assertNotIn("金额", page.values)
        self.assertNotIn("票号", page.values)
        self.assertIn("00012349", page.evidence["票号"])
        self.assertIn("180", page.evidence["金额"])
        self.assertIn("多个", "".join(page.notes))

    def test_zero_is_not_missing_and_symbols_are_ambiguous(self):
        candidate = self.parse("合计金额：$0.00")
        self.assertEqual(candidate.values["金额"], 0)
        self.assertIn("请确认币种", candidate.notes)
        self.assertNotIn("币种", self.parse("品名单价 123.45").values)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def ledger(self, *files, **options):
        output = Path(tempfile.mkdtemp(dir=self.root))
        (path,) = receipt.run("receipt_ledger", list(files), options, output)
        self.assertEqual(path.parent, output)
        book = openpyxl.load_workbook(path)
        self.addCleanup(book.close)
        return book

    def mixed_pdf(self):
        raster = self.root / "scan.pdf"
        with Image.open(SCAN) as image:
            image.save(raster, "PDF", quality=93, resolution=180)
        merged = self.root / "混合.pdf"
        with PdfWriter() as writer:
            writer.append(SHOP)
            writer.append(raster)
            writer.write(merged)
        return merged

    def test_text_files_and_byte_duplicate_are_distinct(self):
        other = self.root / "收据副本.pdf"
        shutil.copyfile(SHOP, other)
        with patch.object(receipt.img, "_tesseract", side_effect=AssertionError("unexpected OCR")):
            book = self.ledger(SHOP, COPY, other)
        sheet = book["票据台账"]
        self.assertEqual(sheet.max_row, 4)
        self.assertEqual(
            [sheet[f"B{i}"].value for i in range(2, 5)], ["疑似同票号", "疑似同票号", "文件重复"]
        )
        self.assertEqual(sheet["C2"].value, "000026051801")
        self.assertEqual(sheet["C2"].data_type, "s")
        self.assertEqual(sheet["D2"].value.date(), date(2026, 5, 18))
        self.assertEqual(sheet["E2"].value, "晴岚文具社")
        self.assertEqual(sheet["F2"].value, 128)
        self.assertEqual(sheet["J4"].value, "1")
        self.assertEqual(sheet["K4"].value, other.name)
        self.assertEqual(sheet.freeze_panes, "C2")
        self.assertEqual(sheet.auto_filter.ref, "A1:N4")
        self.assertTrue(sheet.data_validations.count)
        self.assertEqual(
            book["字段依据"]["G4"].value, hashlib.sha256(other.read_bytes()).hexdigest()
        )
        self.assertIn("收据编号", book["识别原文"]["D2"].value)
        counts = dict(list(book["批次概览"].values)[i][:2] for i in range(1, 7))
        self.assertEqual(counts["重复文件"], 1)
        self.assertEqual(counts["疑似同票号组"], 1)

    def test_formula_safety_and_optional_text(self):
        renamed = self.root / "=1+1.png"
        shutil.copyfile(SCAN, renamed)
        raw = "=SUM(A1:A2)\n商户名称：=HYPERLINK(123)\n收据编号：00012345\n总计：10.00"
        with patch.object(receipt.img, "_tesseract", side_effect=["eng", raw]):
            book = self.ledger(renamed)
        self.assertEqual(book["票据台账"]["E2"].value, "=HYPERLINK(123)")
        self.assertEqual(book["票据台账"]["K2"].value, renamed.name)
        self.assertTrue(book["识别原文"]["D2"].value.startswith("="))
        for sheet in book:
            for row in sheet:
                for cell in row:
                    self.assertNotEqual(cell.data_type, "f")
                    self.assertIsNone(cell.hyperlink)
        self.assertNotIn("识别原文", self.ledger(SHOP, attach_text=False).sheetnames)

    def test_pdf_text_only_and_multi_page_copies(self):
        pdf = self.mixed_pdf()
        with patch.object(receipt.img, "_tesseract", side_effect=AssertionError("unexpected OCR")):
            book = self.ledger(pdf, pdf, pdf_mode="text")
        rows = list(book["票据台账"].values)[1:]
        self.assertEqual(len(rows), 4)
        self.assertEqual([r[11] for r in rows], [1, 2, 1, 2])
        self.assertEqual([r[9] for r in rows], [None, None, "1", "2"])
        self.assertIsNone(rows[1][5])
        self.assertIn("未提取到文字", rows[1][-1])

    def test_forced_ocr_and_exact_duplicate_cache(self):
        fake = "Receipt No. 00039987\nDate: 2026-03-04\nMerchant: Demo\nTotal: USD 13.50"
        with patch.object(receipt.img, "_tesseract", side_effect=["eng", fake]) as ocr:
            sheet = self.ledger(SHOP, SHOP, pdf_mode="ocr", lang="eng").active
        self.assertEqual(ocr.call_count, 2)  # One language query and one recognition call.
        self.assertEqual(sheet["M2"].value, "PDF 扫描识别")
        self.assertEqual(sheet["C2"].value, "00039987")
        self.assertEqual(sheet["C3"].value, "00039987")
        self.assertEqual(sheet["B3"].value, "文件重复")

    def test_bad_files_and_missing_local_ocr_keep_evidence(self):
        broken = self.root / "坏文件.pdf"
        broken.write_bytes(b"not a pdf")
        with patch.object(receipt.img, "_tesseract", return_value="eng"):
            book = self.ledger(broken, SCAN, SHOP, lang="chi_sim")
        rows = list(book["票据台账"].values)[1:]
        self.assertEqual(len(rows), 3)
        self.assertIsNone(rows[0][11])
        self.assertIn("读取失败", rows[0][-1])
        self.assertIn("语言包", rows[1][-1])
        self.assertEqual(rows[2][5], 128)

    def test_page_and_file_limits(self):
        with self.assertRaisesRegex(ValueError, "30"):
            self.ledger(*([SHOP] * 31))
        pdf = self.root / "超页数.pdf"
        with PdfWriter() as doc:
            for _ in range(41):
                doc.add_blank_page(width=100, height=100)
            doc.write(pdf)
        with self.assertRaisesRegex(ValueError, "40"):
            self.ledger(pdf)

    @unittest.skipUnless(shutil.which("tesseract"), "需要本机 Tesseract")
    def test_packaged_chinese_ocr_image_and_scanned_pdf(self):
        if "chi_sim" not in receipt.img._tesseract(["--list-langs"]).splitlines():
            self.skipTest("需指定包含 chi_sim 的 TESSDATA_PREFIX")
        pdf = self.mixed_pdf()
        book = self.ledger(pdf, SCAN, lang="chi_sim")
        rows = list(book["票据台账"].values)[1:]
        self.assertEqual([r[12] for r in rows], ["PDF 文字层", "PDF 扫描识别", "图片 OCR"])
        self.assertEqual([r[5] for r in rows], [128, 128, 128])
        self.assertEqual([r[1] for r in rows], ["未发现重复", "疑似同票号", "疑似同票号"])
        self.assertEqual(rows[2][2], "000026051802")
        self.assertEqual(rows[2][4], "青屿纸品社")

    @unittest.skipUnless(shutil.which("tesseract"), "需要本机 Tesseract")
    def test_local_english_ocr(self):
        path = self.root / "english.png"
        image = Image.new("RGB", (1100, 390), "white")
        font = ImageFont.truetype("DejaVuSans.ttf", 50)
        ImageDraw.Draw(image).multiline_text(
            (40, 28),
            "Merchant: Maple Store\nInvoice No: 2567834\nDate: 2026-02-18\nTotal: USD 55.30",
            fill="black",
            font=font,
            spacing=20,
        )
        image.save(path)
        target = self.ledger(path, lang="eng")["票据台账"]
        self.assertEqual(target["C2"].value, "2567834")
        self.assertEqual(target["F2"].value, 55.30)


if __name__ == "__main__":
    unittest.main()
