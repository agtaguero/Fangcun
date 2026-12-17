"""Full local AppImage test across a restart. Real tasks, no user directories or network."""

import argparse
from contextlib import contextmanager
from http.client import HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import re
import signal
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode

from openpyxl import load_workbook


class Client:
    def __init__(self, port):
        self.port = port

    def call(self, path, data=None, status=200, *, headers=None, form=False):
        url = f"http://127.0.0.1:{self.port}"
        h = {"X-Fangcun": "1", "Sec-Fetch-Site": "same-origin", "Origin": url}
        body = None
        if data is not None:
            if form:
                h["Content-Type"] = "application/x-www-form-urlencoded"
                body = urlencode(data)
            else:
                h["Content-Type"] = "application/json"
                body = json.dumps(data).encode()
        conn = HTTPConnection("127.0.0.1", self.port, timeout=25)
        try:
            conn.request(
                "GET" if data is None else "POST",
                path,
                body=body,
                headers={**h, **(headers or {})},
            )
            res = conn.getresponse()
            raw = res.read()
            assert res.status == status, (path, res.status, raw[:180])
            if "application/json" in res.getheader("Content-Type", ""):
                return json.loads(raw)
            return raw
        finally:
            conn.close()

    def post(self, action, **params):
        return self.call("/api/station/" + action, params)

    def wait_for(self, func, limit=50):
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            snapshot = self.post("state")
            found = func(snapshot)
            if found:
                return found
            time.sleep(0.25)
        raise AssertionError((snapshot["logs"][:3], snapshot["jobs"][:3]))

    def finished(self, rule_id, count=1, status="succeeded"):
        def find(snapshot):
            results = [
                j
                for j in snapshot["jobs"]
                if j["rule_id"] == rule_id and j["status"] == status
            ]
            if len(results) >= count:
                return results[0]

        return self.wait_for(find)

    def read_book(self, job):
        data = self.call("/api/station/result/" + job["id"])
        return load_workbook(BytesIO(data), data_only=True)


@contextmanager
def launch(exe, home, section):
    env = {
        **os.environ,
        "HOME": str(home),
        "XDG_RUNTIME_DIR": str(home),
        "FANGCUN_HOME": str(home / "工作站 数据"),
        "XDG_CACHE_HOME": str(home),
    }
    log = home / "launch.log"
    with log.open("wb") as out:
        proc = subprocess.Popen(
            [exe, "--port", "0", "--no-browser", section],
            cwd=home,
            env=env,
            start_new_session=True,
            stdout=out,
            stderr=out,
        )
        try:
            for _ in range(400):
                text = log.read_text(errors="replace")
                match = re.search(r"http://127\.0\.0\.1:(\d+)(/\S*)", text)
                if match or proc.poll() is not None:
                    break
                time.sleep(0.1)
            assert match, text[-500:]
            assert match[2] == ("/station" if section == "--station" else "/privacy/")
            client = Client(int(match[1]))
            yield client
            for _ in range(100):
                try:
                    client.call("/api/quit", {})
                    break
                except AssertionError:
                    time.sleep(0.2)
            assert proc.wait(timeout=35) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=35)


def check(exe, home):
    workspace = home / "工作站 数据"
    with launch(exe, home, "--station") as api:
        assert not api.post("state")["rules"] and not workspace.exists()
        assert b"station.js" in api.call("/station")
        assert api.call("/privacy/") and api.call("/static/station.css")
        api.call(
            "/api/station/demo",
            {"template": "pair"},
            403,
            headers={"Origin": "https://example.org"},
        )
        api.call(
            "/api/station/save",
            {
                "rule": {
                    "name": "无效",
                    "pattern": "../*",
                    "steps": [{"id": "img_scan"}],
                }
            },
            400,
        )
        api.call("/api/station/open", {"id": "..", "kind": "inbox"}, 400)
        assert not workspace.exists()
        print("PASS empty workspace and access checks", flush=True)
        rule = api.post("demo", template="pair")["saved"]
        rid = rule["id"]
        result = api.finished(rid)
        book = api.read_book(result)
        assert dict(book["对账概览"].values)["差异组数"] == 4
        assert dict(book["对账概览"].values)["总差额（左减右）"] == 81
        book.close()
        api.call(
            "/api/station/result/" + result["id"],
            status=403,
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        inbox = Path(rule["inbox"])
        assert len(list(inbox.iterdir())) == 2
        rule["trigger"] = "watch"
        api.post("save", rule=rule)
        # Adding the first half of another batch cannot create a job.
        (inbox / "订单-下月.csv").write_text("订单号,金额\nT001,219.50\n")
        time.sleep(3.2)
        assert len(api.post("state")["jobs"]) == 1
        (inbox / "结算-下月.csv").write_text("订单号,金额\nT001,210.00\n")
        second = api.finished(rid, 2)
        book = api.read_book(second)
        assert dict(book["对账概览"].values)["总差额（左减右）"] == 9.5
        book.close()
        print(
            "PASS demo, watching, batch pairing and actual workbook download",
            flush=True,
        )
        # A second period with identical monetary values must still get its own report.
        for prefix in ("订单", "结算"):
            (inbox / f"{prefix}-第三期.csv").write_bytes(
                (inbox / f"{prefix}-下月.csv").read_bytes()
            )
        third = api.finished(rid, 3)
        assert "订单-第三期.csv" in third["files"]
        (inbox / "结算-第三期.csv").write_text("订单号,金额\nT001,215.50\n")
        api.wait_for(lambda snap: any("仅一侧" in e["message"] for e in snap["logs"]))
        assert len(api.post("state")["jobs"]) == 3
        api.post("scan", id=rid)
        fourth = api.finished(rid, 4)
        book = api.read_book(fourth)
        assert dict(book["对账概览"].values)["总差额（左减右）"] == 4
        book.close()
        print(
            "PASS separate periods, one-sided replacement hold and explicit acceptance",
            flush=True,
        )
        api.post("toggle", id=rid, enabled=False)
        for template in ("images", "receipt"):
            trial = api.post("demo", template=template)["saved"]
            job = api.finished(trial["id"])
            if template == "images":
                assert api.call("/api/station/result/" + job["id"])[:2] == b"PK"
            else:
                book = api.read_book(job)
                rows = list(book["票据台账"].values)
                assert len(rows) == 5 and any("重复" in str(row[1]) for row in rows[1:])
                book.close()
            print("PASS", template, flush=True)
    with launch(exe, home, "--privacy") as api:
        state = api.post("state")
        assert len(state["jobs"]) == 6 and len(state["rules"]) == 3
        assert not next(r["enabled"] for r in state["rules"] if r["id"] == rid)
        api.post("toggle", id=rid, enabled=True)
        api.post("scan", id=rid)
        time.sleep(4)
        assert len(api.post("state")["jobs"]) == 6
        api.post("toggle", id=rid, enabled=False)
        api.post("archive", id=rid)
        assert len(api.post("state")["rules"]) == 2
        assert api.call("/api/station/result/" + result["id"])[:2] == b"PK"
        assert (inbox / "订单-下月.csv").read_text().endswith("T001,219.50\n")
        fields = {
            "settings": json.dumps({"text": "email-01@example.com", "mode": "label"})
        }
        clean = api.call("/privacy/api/text", fields, form=True)
        assert "email-01" not in clean["text"] and clean["found"]["邮箱"] == 1
        api.call(
            "/privacy/api/text",
            fields,
            403,
            form=True,
            headers={"Origin": "https://example.org"},
        )
        print(
            "PASS persistence, duplicate suppression, original files, archive and privacy worker",
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("image", type=Path)
    args = p.parse_args()
    with TemporaryDirectory(prefix="fc2-qa-") as home:
        check(args.image.resolve(), Path(home))
    print("PASS clean shutdown and restart")
