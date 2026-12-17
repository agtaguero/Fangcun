"""Loopback integration checks. No real desktop directories or startup entries."""

import asyncio
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_engine import _check_event_loop, httpx


@unittest.skipIf(httpx is None, "需要 httpx")
class WorkstationInterface(unittest.IsolatedAsyncioTestCase):
    origin = "http://127.0.0.1:32108"

    @classmethod
    def setUpClass(cls):
        asyncio.run(_check_event_loop())
        from app import app

        cls.app = app

    async def asyncSetUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.space = root / "测试 工作站"
        self.enterContext(patch.dict(os.environ, {"FANGCUN_HOME": str(self.space)}))
        await self.enterAsyncContext(self.app.router.lifespan_context(self.app))
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url=self.origin,
                headers={
                    "Origin": self.origin,
                    "X-Fangcun": "1",
                    "Sec-Fetch-Site": "same-origin",
                },
            )
        )

    async def post(self, action, payload, status=200, **kwargs):
        reply = await self.client.post("/api/station/" + action, json=payload, **kwargs)
        self.assertEqual(reply.status_code, status, reply.text[:300])
        return reply.json()

    async def test_read_only_until_rule_is_created(self):
        data = await self.post("state", {})
        self.assertEqual(data["rules"], [])
        self.assertEqual(data["jobs"], [])
        self.assertEqual(data["root"], str(self.space))
        self.assertEqual((await self.client.get("/station")).status_code, 200)
        self.assertFalse(self.space.exists())

    async def test_invalid_user_actions_do_not_touch_disk(self):
        for action, payload in [
            ("toggle", {"id": "example", "enabled": "false"}),
            ("demo", {"template": "custom"}),
            ("open", {"kind": "inbox", "id": "../other"}),
            ("retry", {"id": "./"}),
            ("state", []),
            (
                "save",
                {
                    "rule": {
                        "name": "无效规则",
                        "steps": [{"id": "file_lines"}],
                        "pattern": "../*",
                    }
                },
            ),
        ]:
            await self.post(action, payload, 400)
        await self.post("state", {"x": "a" * 262145}, 413)
        self.assertFalse(self.space.exists())

    async def test_require_same_origin_for_writes(self):
        for headers in [
            {"X-Fangcun": "0"},
            {"Origin": "https://example.org"},
            {"Sec-Fetch-Site": "cross-site"},
        ]:
            await self.post("demo", {"template": "pair"}, 403, headers=headers)
        self.assertFalse(self.space.exists())

    async def test_rule_save_toggle_archive(self):
        data = await self.post(
            "save",
            {
                "rule": dict(
                    name="文本测试",
                    pattern="*.txt",
                    trigger="manual",
                    steps=[{"id": "file_lines"}],
                )
            },
        )
        rule = data["saved"]
        rid = rule["id"]
        for kind in ("inbox", "outbox"):
            self.assertTrue(Path(rule[kind]).is_relative_to(self.space))
            self.assertTrue(Path(rule[kind]).is_dir())
        data = await self.post("toggle", {"id": rid, "enabled": False})
        self.assertFalse(data["rules"][0]["enabled"])
        rule["name"] = "已改名"
        data = await self.post("save", {"rule": rule})
        self.assertEqual(data["saved"]["inbox"], rule["inbox"])
        self.assertEqual(data["saved"]["name"], "已改名")
        result = await self.post("archive", {"id": rid})
        self.assertEqual(result["rules"], [])
        self.assertTrue(Path(rule["outbox"]).exists())
        self.assertEqual(
            (await self.client.get("/api/station/result/unknown")).status_code, 404
        )

    async def test_open_only_validated_rule_directory(self):
        rule = (
            await self.post(
                "save", {"rule": {"name": "清理文本", "steps": [{"id": "file_lines"}]}}
            )
        )["saved"]
        with (
            patch.dict(os.environ, {"DISPLAY": ":0"}),
            patch("workspace_api.subprocess.run") as launch,
        ):
            launch.return_value.returncode = 0
            await self.post("open", {"id": rule["id"], "kind": "outbox", "path": "/"})
            self.assertEqual(launch.call_args.args[0], ["xdg-open", rule["outbox"]])
            await self.post("open", {"id": rule["id"], "kind": "other"}, 400)
            launch.assert_called_once()

    async def test_privacy_mount_has_own_limits_and_origin(self):
        form = {"settings": json.dumps({"text": "样本 sample@example.org"})}
        result = await self.client.post("/privacy/api/text", data=form)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("sample@example.org", result.json()["text"])
        self.assertIn(
            "frame-ancestors 'none'", result.headers["content-security-policy"]
        )
        result = await self.client.post(
            "/privacy/api/text", data=form, headers={"Origin": "null"}
        )
        self.assertEqual(result.status_code, 403)
        self.assertFalse(self.space.exists())
