"""Run all packaged examples through the actual subprocess. Needs FFmpeg and OCR."""

import sys
import json
import tempfile
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine

assets = engine.ROOT / "static"
examples = json.loads((assets / "samples.json").read_text())
flows = json.loads((assets / "flows.json").read_text())


def check(case):
    tool = case["steps"][0]["id"]
    sample = examples.get(tool) or examples[tool.split("_")[0]]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        (folder / "input").mkdir()
        names = []
        taken = set()
        for file in sample[0]:
            names.append(engine.safe_name(file, taken))
            shutil.copyfile(assets / "examples" / file, folder / "input" / names[-1])
        if len(case["steps"]) == 1 and len(sample) > 1:
            case["steps"][0]["options"] = sample[1]
        try:
            result = engine.execute(folder, names, case["steps"])
            assert result.stat().st_size > 0
            print("PASS", case["name"], result.name, flush=True)
            return True
        except Exception as exc:
            print("FAIL", case["name"], exc, flush=True)
            return False


def check_station(root):
    import time
    from openpyxl import load_workbook
    from station import Station
    from workspace_api import _demo

    service = Station(root / "自动化")
    service.start()
    try:
        _demo(service, "pair")
        limit = time.monotonic() + 60
        while time.monotonic() < limit:
            jobs = service.snapshot()["jobs"]
            if jobs and jobs[0]["status"] == "succeeded":
                with service.open_result(jobs[0]["id"])[0] as stream:
                    book = load_workbook(stream, read_only=True)
                    try:
                        summary = dict(book["对账概览"].values)
                        assert (
                            summary["差异组数"] == 4
                            and summary["总差额（左减右）"] == 81
                        )
                        assert len(list(book["异常定位"].values)) == 8
                    finally:
                        book.close()
                return
            if jobs and jobs[0]["status"] == "failed":
                raise ValueError(jobs[0]["error"])
            time.sleep(0.25)
        raise ValueError("等候工作站任务超时。")
    finally:
        service.stop()


def check_privacy(root):
    import app  # Also configures the sibling privacy package for source users.
    from privacy.app import process

    result = process(
        root, "text", [], {"text": "演示邮箱 sample@example.org", "mode": "label"}
    )
    assert (
        "sample@example.org" not in result["text"] and result["found"].get("邮箱") == 1
    )


def test_suite():
    cases = [dict(name=k, steps=[dict(id=k)]) for k in engine.TOOLS] + flows
    with ThreadPoolExecutor(max_workers=2) as pool:
        count = sum(pool.map(check, cases))
    checks = [("自动化工作站", check_station), ("隐私脱敏", check_privacy)]
    for name, routine in checks:
        try:
            with tempfile.TemporaryDirectory(prefix="fangcun-test-") as tmp:
                routine(Path(tmp).resolve())
            print("PASS", name, flush=True)
            count += 1
        except Exception as exc:
            print("FAIL", name, type(exc).__name__, str(exc)[:200], flush=True)
    total = len(cases) + len(checks)
    print(f"{count}/{total}", flush=True)
    return count == total


if __name__ == "__main__":
    sys.exit(0 if test_suite() else 1)
