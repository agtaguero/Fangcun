"""Exercise the shared worker, file tools, CLI and in-process HTTP interface."""

import asyncio
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import unquote
import zipfile

import engine

try:
    import httpx
except ImportError:
    httpx = None


def step(tool, **options):
    return {"id": "file_" + tool, "options": options}


def report(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


class FileWorkflows(unittest.TestCase):
    def process(self, entries, *steps):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        source = root / "input"
        source.mkdir()
        for name, data in entries.items():
            (source / name).write_bytes(data)
        result = engine.transform(root, {"steps": list(steps), "names": list(entries)})
        self.assertTrue(result.is_file())
        self.assertTrue(result.is_relative_to(root))
        self.assertEqual({p.name: p.read_bytes() for p in source.iterdir()}, entries)
        return result

    def test_rename_copies_in_order_and_packs_results(self):
        result = self.process(
            {"乙.txt": b"B", "甲.MD": b"A"},
            step("rename", prefix="订单-", suffix="-新版", width=2, start=9, original=True),
        )
        with zipfile.ZipFile(result) as z:
            self.assertEqual(z.namelist(), ["订单-09-乙-新版.txt", "订单-10-甲-新版.MD"])
            self.assertEqual([z.read(n) for n in z.namelist()], [b"B", b"A"])
        with self.assertRaisesRegex(ValueError, "前后缀"):
            self.process({"甲.txt": b"A"}, step("rename", prefix="目录/"))

    def test_inventory_hash_sizes_and_spreadsheet_literals(self):
        text = "报告".encode()
        path = self.process({"=1+2.txt": text, "附件": text}, step("inventory"))
        rows = report(path.read_bytes())
        self.assertEqual(rows[0]["文件名"], "'=1+2.txt")
        self.assertEqual(rows[0]["字节数"], str(len(text)))
        self.assertEqual(rows[0]["SHA-256"], hashlib.sha256(text).hexdigest())
        self.assertEqual(rows[0]["扩展名"], "txt")
        self.assertEqual(rows[1]["扩展名"], "")
        self.assertEqual(rows[1]["与此文件相同"], "'=1+2.txt")

    def test_dedupe_keeps_first_copy_and_report(self):
        inputs = {"封面.jpg": b"1", "复件.png": b"1", "空白": b""}
        with zipfile.ZipFile(self.process(inputs, step("dedupe"))) as z:
            self.assertEqual(
                set(z.namelist()), {"去重记录.csv", "保留文件/封面.jpg", "保留文件/空白"}
            )
            self.assertEqual(z.read("保留文件/封面.jpg"), b"1")
            rows = report(z.read("去重记录.csv"))
            self.assertEqual([r["与此文件相同"] for r in rows], ["", "封面.jpg", ""])

    def test_report_name_does_not_shadow_source_in_following_step(self):
        inputs = {
            "去重记录.csv": b"original\n",
            "去重记录 (2).CSV": b"second\n",
            "名单.csv": b"new\n",
        }
        for next_tool in ("zip", "lines"):
            with self.subTest(next_tool=next_tool):
                result = self.process(inputs, step("dedupe"), step(next_tool))
                with zipfile.ZipFile(result) as z:
                    self.assertEqual(len(z.namelist()), len(inputs) + 1)
                    self.assertEqual(len({n.casefold() for n in z.namelist()}), len(inputs) + 1)
                    self.assertTrue(set(inputs.values()) <= {z.read(n) for n in z.namelist()})

    def test_zip_and_sort_preserve_bytes_and_names(self):
        files = {"合同.DOCX": b"doc", "记录.TXT": b"txt", "无后缀": b"misc"}
        for tool, names in (
            ("zip", list(files)),
            ("sort", ["docx/合同.DOCX", "txt/记录.TXT", "其他/无后缀"]),
        ):
            with self.subTest(tool=tool), zipfile.ZipFile(self.process(files, step(tool))) as z:
                self.assertEqual(z.namelist(), names)
                self.assertEqual([z.read(n) for n in names], list(files.values()))

    def test_merge_mixed_encodings(self):
        files = {
            "甲.txt": "你好".encode("utf-8-sig"),
            "乙.log": "过去".encode("gb18030"),
            "丙.md": "新年".encode("utf-16"),
        }
        merged = self.process(files, step("merge", heading=False))
        self.assertEqual(merged.read_text(encoding="utf-8"), "你好\n\n过去\n\n新年")
        headings = self.process(files, step("merge")).read_text(encoding="utf-8")
        for filename in files:
            self.assertIn(filename, headings)

    def test_text_cleanup_and_literal_replacement_chain(self):
        files = {"甲.txt": b" A.*  \r\n\r\nA.*\nA42", "乙.log": b" b\nb\nB\n"}
        result = self.process(
            files,
            step("replace", find=".*", replacement="!"),
            step("lines"),
            step("merge", heading=False),
            step("rename", prefix="合并-", start=0),
        )
        self.assertEqual(result.name, "合并-000.txt")
        self.assertEqual(result.read_bytes(), b"A!\nA42\n\n\nb\nB\n")
        unchanged = self.process(
            {"甲.txt": b" A \n\n A \n"}, step("lines", trim=False, empty=False, unique=False)
        )
        self.assertEqual(unchanged.read_bytes(), b" A \n\n A \n")

    def test_step_errors_explain_which_stage_failed(self):
        with self.assertRaisesRegex(ValueError, "第 2 步.*不支持"):
            self.process({"合同.txt": b"A"}, step("zip"), step("lines"))
        with self.assertRaisesRegex(ValueError, "第 1 步.*查找"):
            self.process({"合同.txt": b"A"}, step("replace"))
        with self.assertRaisesRegex(ValueError, "数量"):
            self.process({"合同.txt": b"A"}, step("merge"))

    def test_catalog_defaults_validation_and_path_handling(self):
        registered = [tool["id"] for mod in engine.MODULES.values() for tool in mod.TOOLS]
        self.assertEqual(len(registered), len(set(registered)))
        for ident in registered:
            with self.subTest(tool=ident):
                (validated,) = engine.validate_steps(
                    [{"id": ident, "options": {"unknown_key": "unused"}}]
                )
                self.assertEqual(
                    validated["options"],
                    {f["key"]: f["default"] for f in engine.TOOLS[ident]["fields"]},
                )
        for invalid in (
            [],
            [step("zip")] * 7,
            [{"id": "missing"}],
            [step("rename", width=1.5)],
            [step("rename", start=True)],
            [step("lines", unique="false")],
            [step("rename", prefix="x" * 8200)],
        ):
            with self.subTest(steps=str(invalid)[:90]), self.assertRaises(ValueError):
                engine.validate_steps(invalid)
        used = set()
        self.assertEqual(engine.safe_name("目录/合同.TXT", used), "合同.TXT")
        self.assertEqual(engine.safe_name(r"目录\合同.txt", used), "合同 (2).txt")
        self.assertLess(len(engine.safe_name("表" * 200 + ".csv", used).encode()), 255)


class CommandLine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(engine.ROOT / "cli.py"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr or result.stdout)
        return result

    def test_catalog(self):
        self.assertIn("file_replace", self.cli("--list").stdout)
        self.assertEqual(
            json.loads(self.cli("--info", "file_rename").stdout), engine.TOOLS["file_rename"]
        )

    def test_exported_flow_uses_only_supplied_paths(self):
        for folder, text in (("甲", b"one"), ("乙", b"two")):
            (self.root / folder).mkdir()
            (self.root / folder / "清单.txt").write_bytes(text)
        flow = {"files": ["unused.txt"], "output": "unused", "steps": [step("lines"), step("zip")]}
        (self.root / "流程.json").write_text(json.dumps(flow), encoding="utf-8-sig")
        result = self.cli("--flow", "流程.json", "-o", "成品", "甲/清单.txt", "乙/清单.txt")
        path = Path(result.stdout.strip())
        self.assertEqual(path.parent, self.root / "成品")
        self.assertFalse((self.root / "unused").exists())
        with zipfile.ZipFile(path) as z:
            self.assertEqual(z.namelist(), ["清单.txt", "清单 (2).txt"])
            self.assertEqual(z.read("清单.txt"), b"one\n")
            self.assertEqual(z.read("清单 (2).txt"), b"two\n")

    def test_never_overwrite_existing_result_or_input(self):
        source = self.root / "原文.txt"
        source.write_bytes(b"old")
        command = ["--tool", "file_replace", "--options", '{"find":"old","replacement":"new"}']
        self.cli(*command, "-o", ".", source.name, success=False)
        self.assertEqual(source.read_bytes(), b"old")
        destination = Path(self.cli(*command, source.name).stdout.strip())
        self.assertEqual(destination.read_bytes(), b"new")
        destination.write_bytes(b"keep")
        self.cli(*command, source.name, success=False)
        self.assertEqual(destination.read_bytes(), b"keep")


async def _check_event_loop():
    # ASGI dispatches file reads to worker threads. Some isolated runners block
    # thread-to-loop notifications completely, so detect that before the tests.
    loop = asyncio.get_running_loop()
    event = asyncio.Event()
    timer = threading.Timer(0.02, loop.call_soon_threadsafe, (event.set,))
    timer.start()
    try:
        await asyncio.wait_for(event.wait(), timeout=0.7)
    except asyncio.TimeoutError:
        raise unittest.SkipTest("当前环境不支持异步线程唤醒，无法运行 HTTP 测试") from None
    finally:
        timer.join()


@unittest.skipIf(httpx is None, "需要可选测试依赖 httpx")
class HttpInterface(unittest.IsolatedAsyncioTestCase):
    origin = "http://127.0.0.1:3000"
    headers = {"X-Fangcun": "1", "Origin": origin, "Sec-Fetch-Site": "same-origin"}

    @classmethod
    def setUpClass(cls):
        asyncio.run(_check_event_loop())
        from app import app

        cls.app = app

    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url=self.origin
        )
        self.addAsyncCleanup(self.client.aclose)

    async def submit(self, files, steps):
        return await self.client.post(
            "/api/run",
            headers=self.headers,
            data={"steps": json.dumps(steps)},
            files=[("files", (name, data, "text/plain")) for name, data in files],
        )

    async def test_tool_catalog_and_host(self):
        response = await self.client.get("/api/tools")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({tool["id"] for tool in response.json()["tools"]}, set(engine.TOOLS))
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(
            (await self.client.get("/api/tools", headers={"host": "example.invalid"})).status_code,
            400,
        )

    async def test_download_chinese_filename_and_data(self):
        result = await self.submit(
            [("上传/办公 清单.txt", " 部门 \n\n部门\n".encode())], [step("lines")]
        )
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.content, "部门\n".encode())
        self.assertEqual(result.headers["content-type"], "application/octet-stream")
        disposition = unquote(result.headers["content-disposition"])
        self.assertIn("attachment", disposition)
        self.assertIn("办公 清单.txt", disposition)
        self.assertNotIn("上传", disposition)

    async def test_same_name_uploads_and_workflow_zip(self):
        result = await self.submit(
            [("清单.txt", b" A\nA"), ("清单.txt", b"B")],
            [step("lines"), step("replace", find="B", replacement="C")],
        )
        self.assertEqual(result.status_code, 200)
        self.assertIn("处理结果.zip", unquote(result.headers["content-disposition"]))
        with zipfile.ZipFile(io.BytesIO(result.content)) as z:
            self.assertEqual(z.read("清单.txt"), b"A\n")
            self.assertEqual(z.read("清单 (2).txt"), b"C\n")

    async def test_request_and_worker_errors(self):
        for files, steps in (
            ([], [step("lines")]),
            ([("数据.txt", b"A")], []),
            ([("数据.txt", b"A")], [step("unknown")]),
            ([("数据.jpg", b"A")], [step("lines")]),
            ([("数据.txt", b"A")], [step("replace")]),
        ):
            with self.subTest(files=files, steps=steps):
                result = await self.submit(files, steps)
                self.assertEqual(result.status_code, 400)
                self.assertTrue(result.json()["error"])
                self.assertNotIn("Traceback", result.text)
        invalid = await self.client.post(
            "/api/run", headers=self.headers, data={"steps": "{"}, files={"files": ("a.txt", b"e")}
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertTrue(invalid.json()["error"])

    async def test_csrf_and_request_limit(self):
        for headers in (
            {},
            {**self.headers, "Origin": "http://localhost:8080"},
            {**self.headers, "Sec-Fetch-Site": "cross-site"},
        ):
            with self.subTest(headers=headers):
                result = await self.client.post("/api/run", headers=headers)
                self.assertEqual(result.status_code, 403)
                self.assertTrue(result.json()["error"])
        headers = {**self.headers, "Content-Length": str(engine.MAX_INPUT + 2 * 1024**2)}
        self.assertEqual((await self.client.post("/api/run", headers=headers)).status_code, 413)

    async def test_table_input_and_report_preview(self):
        source = (engine.ROOT / "static/examples/a.csv").read_bytes()
        r = await self.client.post(
            "/api/preview", headers=self.headers, files={"file": ("账单.csv", source)}
        )
        self.assertEqual(r.status_code, 200, r.text[:120])
        self.assertEqual(r.json()["headers"][0], "订单号")
        self.assertEqual(len(r.json()["rows"]), 6)
        report = await self.submit(
            [("左.csv", source), ("右.csv", (engine.ROOT / "static/examples/b.csv").read_bytes())],
            [{"id": "sheet_reconcile", "options": {"left_amount": "金额", "trace": True}}],
        )
        self.assertEqual(report.status_code, 200)
        r = await self.client.post(
            "/api/preview",
            headers=self.headers,
            data={"sheet": "对账概览"},
            files={"file": ("报告.xlsx", report.content)},
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("异常定位", r.json()["sheets"])
        self.assertTrue(any(row[1].startswith("81") for row in r.json()["rows"]))

    async def test_invalid_preview(self):
        for name, content in (("one.png", b"1"), ("test.xlsx", b"not an xlsx")):
            response = await self.client.post(
                "/api/preview", headers=self.headers, files={"file": (name, content)}
            )
            self.assertEqual(400, response.status_code)
            self.assertNotIn("Traceback", response.text)
        response = await self.client.post(
            "/api/preview", headers={**self.headers, "Content-Length": str(22 * 1024**2)}
        )
        self.assertEqual(413, response.status_code)

    async def test_about_and_shutdown(self):
        self.assertFalse((await self.client.get("/api/tools")).json()["desktop"])
        notice = await self.client.get("/licenses")
        self.assertIn("tessdata", notice.text)
        self.assertEqual(
            403, (await self.client.post("/api/quit", headers=self.headers)).status_code
        )
        stopped = []
        self.app.state.quit = lambda: stopped.append(True)
        try:
            from app import slots

            async with slots:
                self.assertEqual(
                    409, (await self.client.post("/api/quit", headers=self.headers)).status_code
                )
            self.assertEqual(stopped, [])
            self.assertEqual(403, (await self.client.post("/api/quit")).status_code)
            self.assertEqual(
                200, (await self.client.post("/api/quit", headers=self.headers)).status_code
            )
            self.assertEqual(stopped, [True])
        finally:
            self.app.state.quit = None


if __name__ == "__main__":
    unittest.main()
