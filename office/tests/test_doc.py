from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from docx import Document
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from plugins.doc import TOOLS, run


def pdf(path, widths, password=False):
    writer = PdfWriter()
    for number, width in enumerate(widths, 1):
        page = writer.add_blank_page(width, 144)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        text = DecodedStreamObject()
        text.set_data(f"BT /F1 10 Tf 5 50 Td (Page {number}) Tj ET".encode() + b" " * 3000)
        page.replace_contents(text)
    if password:
        writer.encrypt("test")
    writer.write(path)
    return path


def widths(path):
    return [int(p.mediabox.width) for p in PdfReader(path).pages]


class DocTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.first = pdf(self.root / "测试文档.pdf", [100, 110, 120])
        self.second = pdf(self.root / "第二份.pdf", [130, 140])
        self.image = self.root / "小图.png"
        Image.new("RGB", (40, 30), "#cde").save(self.image)
        doc = Document()
        line = doc.add_paragraph()
        line.add_run("甲公").bold = True
        line.add_run("司甲").italic = True
        line.add_run("公司 完成")
        doc.add_picture(str(self.image))
        doc.add_picture(str(self.image))
        table = doc.add_table(1, 2)
        table.cell(0, 0).text = "甲公司"
        table.cell(0, 1).text = "100"
        doc.sections[0].header.paragraphs[0].text = "甲公司"
        doc.sections[0].footer.paragraphs[0].text = "甲公司"
        self.word = self.root / "测试文档.docx"
        doc.save(self.word)
        self.calls = 0

    def process(self, name, files=None, **options):
        self.calls += 1
        out = self.root / f"out{self.calls}"
        out.mkdir()
        files = files or [self.first]
        before = [f.read_bytes() for f in files]
        results = run("doc_" + name, files, options, out)
        self.assertTrue(results)
        self.assertEqual(set(results), set(out.iterdir()))
        self.assertTrue(all(f.parent == out and f.is_file() for f in results))
        self.assertEqual(before, [f.read_bytes() for f in files])
        return results

    def test_catalog(self):
        self.assertEqual(len({item["id"] for item in TOOLS}), len(TOOLS))
        for item in TOOLS:
            self.assertTrue(item["id"].startswith("doc_"))
            self.assertTrue(1 <= item["min"] <= item["max"] <= 100)
            for field in item["fields"]:
                self.assertIn("default", field)

    def test_merge_and_bookmarks(self):
        (file,) = self.process("merge", [self.second, self.first])
        self.assertEqual(widths(file), [130, 140, 100, 110, 120])
        self.assertEqual([x.title for x in PdfReader(file).outline], ["第二份", "测试文档"])

    def test_split_and_extract(self):
        parts = self.process("split", step=2)
        self.assertEqual([widths(p) for p in parts], [[100, 110], [120]])
        (result,) = self.process("extract", pages="3-2， 1 , 3")
        self.assertEqual(widths(result), [120, 110, 100, 120])

    def test_rotate_batch(self):
        a, b = self.process("rotate", [self.first, self.second], pages="2,2", angle="270")
        self.assertEqual([p.rotation for p in PdfReader(a).pages], [0, 270, 0])
        self.assertEqual([p.rotation for p in PdfReader(b).pages], [0, 270])

    def test_compress_text(self):
        (result,) = self.process("compress")
        self.assertLess(result.stat().st_size, self.first.stat().st_size)
        self.assertEqual(widths(result), [100, 110, 120])
        self.assertIn("Page 3", PdfReader(result).pages[2].extract_text())

    def test_compress_images(self):
        source = self.root / "photo.pdf"
        Image.effect_noise((500, 500), 100).convert("RGB").save(source, quality=98)
        (target,) = self.process("compress", [source], quality="55")
        self.assertLess(target.stat().st_size, source.stat().st_size)
        self.assertEqual(PdfReader(target).pages[0].images[0].image.size, (500, 500))

    def test_render(self):
        a, b = self.process("render", fmt="jpg", pages="3,1", dpi="144")
        with Image.open(a) as image:
            self.assertEqual(image.size, (240, 288))
            self.assertEqual(image.format, "JPEG")
            self.assertNotEqual(image.getextrema()[0], (255, 255))
        with Image.open(b) as image:
            self.assertEqual(image.size, (200, 288))
        (png,) = self.process("render", pages="1")
        with Image.open(png) as image:
            self.assertEqual(image.format, "PNG")

    def test_text_mixed_inputs_same_stem(self):
        text1, text2 = self.process("text", [self.word, self.first])
        self.assertIn("甲公司\t100", text1.read_text(encoding="utf-8"))
        self.assertEqual(text2.read_text(encoding="utf-8"), "Page 1\n\nPage 2\n\nPage 3")

    def test_pdf_word(self):
        (result,) = self.process("pdf_word", pages="3,1")
        self.assertEqual(
            [p.text for p in Document(result).paragraphs if p.text], ["Page 3", "Page 1"]
        )

    def test_word_replace_split_runs(self):
        (result,) = self.process("replace", [self.word], find="甲公司", replace="乙方")
        doc = Document(result)
        self.assertEqual(doc.paragraphs[0].text, "乙方乙方 完成")
        self.assertTrue(doc.paragraphs[0].runs[0].bold)
        self.assertTrue(doc.paragraphs[0].runs[1].italic)
        self.assertEqual(doc.tables[0].cell(0, 0).text, "乙方")
        self.assertEqual(doc.sections[0].header.paragraphs[0].text, "乙方")
        self.assertEqual(doc.sections[0].footer.paragraphs[0].text, "乙方")
        self.assertEqual(len(doc.inline_shapes), 2)
        self.assertIn("5处", result.name)

    def test_word_images(self):
        (only,) = self.process("word_images", [self.word])
        self.assertEqual(only.read_bytes(), self.image.read_bytes())

    def test_word_nested_and_merged_cells(self):
        doc = Document()
        table = doc.add_table(2, 2)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "合并标题"
        nested = table.cell(1, 0).add_table(1, 1)
        nested.cell(0, 0).text = "内部条目"
        doc.save(self.word)
        (result,) = self.process("text", [self.word])
        text = result.read_text(encoding="utf-8")
        self.assertEqual(text.count("合并标题"), 1)
        self.assertIn("内部条目", text)

    def test_word_delete_without_crossing_paragraphs(self):
        doc = Document()
        doc.add_paragraph("合同甲")
        doc.add_paragraph("公司甲公司")
        doc.save(self.word)
        (result,) = self.process("replace", [self.word], find="甲公司")
        self.assertEqual([p.text for p in Document(result).paragraphs], ["合同甲", "公司"])

    def test_invalid_office_file(self):
        self.word.write_bytes(b"broken input")
        with self.assertRaisesRegex(ValueError, "文档"):
            self.process("word_images", [self.word])

    def test_page_errors(self):
        for spec in ("0", "1-4", "1,,3", "", "abc", "1-99999999"):
            with self.subTest(spec=spec), self.assertRaisesRegex(ValueError, "页"):
                self.process("extract", pages=spec)
        with self.assertRaisesRegex(ValueError, "分辨率"):
            self.process("render", [pdf(self.root / "huge.pdf", [40000])])

    def test_encrypted_and_empty(self):
        locked = pdf(self.root / "locked.pdf", [100], password=True)
        for tool in ("text", "render", "split"):
            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, "加密"):
                self.process(tool, [locked])
        blank = self.root / "blank.pdf"
        Image.new("RGB", (80, 80), "white").save(blank)
        with self.assertRaisesRegex(ValueError, "扫描"):
            self.process("pdf_word", [blank])
        with self.assertRaisesRegex(ValueError, "查找"):
            self.process("replace", [self.word], find="")
