import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont, ImageStat
from pypdf import PdfReader

from plugins import img


class ImageToolsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.red = self.make("测试.png", (120, 60), "red")
        self.blue = self.make("测试.bmp", (60, 120), "blue")
        self.clear = self.make("透明.png", (240, 140), (255, 0, 0, 0), "RGBA")

    def make(self, name, size, color, mode="RGB", **kwargs):
        path = self.root / name
        Image.new(mode, size, color).save(path, **kwargs)
        return path

    def process(self, name, *paths, **opts):
        out = Path(tempfile.mkdtemp(dir=self.root))
        results = img.run("img_" + name, list(paths), opts, out)
        self.assertTrue(results)
        self.assertEqual(len(results), len(set(results)))
        for path in results:
            self.assertEqual(path.parent, out)
            self.assertGreater(path.stat().st_size, 0)
        return results

    def one(self, *args, **kwargs):
        (path,) = self.process(*args, **kwargs)
        with Image.open(path) as image:
            return image.copy()

    def test_resize_batch_order_and_modes(self):
        before = self.red.read_bytes()
        first, second = self.process("resize", self.red, self.blue, width=60, height=60)
        with Image.open(first) as a, Image.open(second) as b:
            self.assertEqual(a.size, (60, 30))
            self.assertEqual(b.size, (30, 60))
            self.assertEqual(a.getpixel((0, 0)), (255, 0, 0))
            self.assertEqual(b.getpixel((0, 0)), (0, 0, 255))
        for mode, expected in (
            ("down", (120, 60)),
            ("fit", (200, 100)),
            ("cover", (200, 200)),
            ("stretch", (200, 200)),
        ):
            result = self.one("resize", self.red, mode=mode, width=200, height=200)
            self.assertEqual(result.size, expected)
        self.assertEqual(self.red.read_bytes(), before)

    def test_convert_and_compress(self):
        for fmt, expected in (
            ("png", "PNG"),
            ("jpg", "JPEG"),
            ("bmp", "BMP"),
            ("webp", "WEBP"),
            ("tiff", "TIFF"),
        ):
            (path,) = self.process("convert", self.clear, fmt=fmt)
            with Image.open(path) as image:
                self.assertEqual(image.format, expected)
                if fmt in ("jpg", "bmp"):
                    self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))
                else:
                    self.assertEqual(image.getpixel((0, 0))[3], 0)
        image = self.one("compress", self.clear, side=120, quality=45, fmt="webp")
        self.assertEqual(image.size, (120, 70))
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        original = self.root / "noise.bmp"
        Image.effect_noise((240, 240), 55).save(original)
        (result,) = self.process("compress", original)
        self.assertLess(result.stat().st_size, original.stat().st_size)

    def test_crop_rotate_and_exif(self):
        trimmed = self.one("crop", self.red, left=10, right=20, top=10, bottom=10)
        self.assertEqual(trimmed.size, (84, 48))
        with self.assertRaisesRegex(ValueError, "裁剪"):
            self.process("crop", self.red, left=60, right=40)
        exif = Image.Exif()
        exif[274] = 6
        photo = self.make("横拍.jpg", (80, 40), "red", exif=exif)
        self.assertEqual(self.one("convert", photo).size, (40, 80))
        self.assertEqual(self.one("rotate", photo, action="ccw").size, (80, 40))

    def test_16bit_scanner_grayscale(self):
        source = self.make("灰度.tif", (10, 10), 32768, "I;16")
        converted = self.one("convert", source)
        self.assertEqual(converted.getpixel((2, 3)), (127, 127, 127))

    def test_watermark_alpha(self):
        mark = self.one("watermark", self.clear, position="tile", opacity=50)
        self.assertEqual(mark.getchannel("A").getextrema(), (0, 128))
        with self.assertRaisesRegex(ValueError, "水印"):
            self.process("watermark", self.red, text="   ")

    def test_scan(self):
        source = self.root / "纸张.png"
        paper = Image.new("RGB", (200, 100), "#bcbcbc")
        ImageDraw.Draw(paper).line((0, 50, 199, 50), fill=(50, 50, 50), width=3)
        paper.save(source)
        for mode in ("adaptive", "bw"):
            binary = self.one("scan", source, mode=mode)
            self.assertEqual(binary.getpixel((15, 50)), 0)
            self.assertEqual(binary.getpixel((15, 75)), 255)
        self.assertEqual(self.one("scan", source, mode="gray").mode, "L")
        self.assertEqual(self.one("scan", source, mode="color").mode, "RGB")

    def test_join(self):
        vertical = self.one("join", self.red, self.blue, gap=10)
        self.assertEqual(vertical.size, (60, 160))
        self.assertEqual(vertical.getpixel((0, 0)), (255, 0, 0))
        self.assertEqual(vertical.getpixel((0, 31)), (255, 255, 255))
        self.assertEqual(vertical.getpixel((0, 50)), (0, 0, 255))
        horizontal = self.one("join", self.red, self.blue, direction="horizontal", side=40)
        self.assertEqual(horizontal.size, (100, 40))

    def test_multi_page_pdf(self):
        (path,) = self.process("pdf", self.red, self.blue, self.clear)
        reader = PdfReader(path)
        self.assertEqual(len(reader.pages), 3)
        pages = reader.pages
        self.assertGreater(pages[0].mediabox.width, pages[0].mediabox.height)
        self.assertLess(pages[1].mediabox.width, pages[1].mediabox.height)
        self.assertEqual(pages[0].mediabox, pages[2].mediabox)
        means = [ImageStat.Stat(page.images[0].image).mean for page in pages]
        self.assertGreater(means[0][0], means[0][2])
        self.assertGreater(means[1][2], means[1][0])
        self.assertAlmostEqual(means[2][0], 255, delta=2)
        self.assertAlmostEqual(means[2][1], 255, delta=2)
        (path,) = self.process("pdf", self.red, paper="native", margin=0)
        box = PdfReader(path).pages[0].mediabox
        self.assertAlmostEqual(float(box.width), 120 * 72 / 150, places=2)
        self.assertAlmostEqual(float(box.height), 60 * 72 / 150, places=2)

    @unittest.skipUnless(shutil.which("tesseract"), "未安装 OCR 引擎")
    def test_local_ocr(self):
        source = self.root / "票据.png"
        page = Image.new("RGB", (640, 140), "white")
        font = ImageFont.truetype("DejaVuSans.ttf", 52)
        ImageDraw.Draw(page).text((24, 30), "INVOICE 45678", fill="black", font=font)
        page.save(source)
        (path,) = self.process("ocr", source, lang="eng", layout="line")
        self.assertIn("INVOICE 45678", path.read_text(encoding="utf-8"))

    def test_language_pack_errors(self):
        with patch.object(img, "_tesseract", return_value="eng\nosd"):
            with self.assertRaisesRegex(ValueError, "简体中文"):
                self.process("ocr", self.red, lang="chi_sim")

    def test_invalid_files_and_limits(self):
        bad = self.root / "broken.png"
        bad.write_text("not an image", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "图片"):
            self.process("resize", bad)
        with self.assertRaisesRegex(ValueError, "像素"):
            self.process("resize", self.red, mode="stretch", width=8000, height=8000)
        with self.assertRaisesRegex(ValueError, "像素"):
            self.process("convert", self.make("thin.png", (32001, 1), "red"))
        multi = self.root / "multi.tiff"
        with Image.open(self.red) as first, Image.open(self.blue) as second:
            first.save(multi, save_all=True, append_images=[second])
        with self.assertRaisesRegex(ValueError, "多帧"):
            self.process("convert", multi)


if __name__ == "__main__":
    unittest.main()
