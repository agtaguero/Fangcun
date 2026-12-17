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


if __name__ == "__main__":
    cases = [dict(name=k, steps=[dict(id=k)]) for k in engine.TOOLS] + flows
    with ThreadPoolExecutor(max_workers=2) as pool:
        count = sum(pool.map(check, cases))
    print(f"{count}/{len(cases)}")
    sys.exit(count != len(cases))
