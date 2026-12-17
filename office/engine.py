"""Shared worker, registry and validation for GUI and CLI."""

import importlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
MAX_INPUT = 200 * 1024**2
MAX_OUTPUT = 500 * 1024**2
PLUGINS = ("sheet", "doc", "img", "file", "media", "receipt")
MODULES = {}


def plugin(key):
    if key not in PLUGINS:
        raise ValueError("工具分类不存在。")
    if key not in MODULES:
        MODULES[key] = importlib.import_module("plugins." + key)
    return MODULES[key]


# Build-time metadata keeps a file rename job from loading PDF and XLSX engines.
manifest = ROOT / "packaged-tools.json"
if manifest.is_file():
    TOOLS = json.loads(manifest.read_text(encoding="utf8"))
else:
    TOOLS = {t["id"]: t for key in PLUGINS for t in plugin(key).TOOLS}


def safe_name(original, used):
    name = (
        re.sub(
            r'[<>:"/\\|?*\x00-\x1f\x7f\u202a-\u202e]',
            "_",
            str(original).replace("\\", "/").split("/")[-1],
        ).strip(" .")
        or "file"
    )
    suffix = Path(name).suffix
    if len(suffix.encode()) > 40:
        raise ValueError("文件扩展名过长。")
    stem = Path(name).stem.encode()[:140].decode(errors="ignore")
    name = stem + suffix
    i = 2
    while name.casefold() in used:
        name = f"{stem} ({i}){suffix}"
        i += 1
    used.add(name.casefold())
    return name


def validate_options(tool, opts):
    if not isinstance(opts, dict):
        raise ValueError("参数应为 JSON 对象。")
    validated = {}
    for f in tool["fields"]:
        k = f["key"]
        v = opts.get(k, f.get("default", ""))
        typ = f["type"]
        ok = False
        if typ == "number":
            ok = (
                type(v) in (int, float)
                and math.isfinite(v)
                and f.get("min", -1e12) <= v <= f.get("max", 1e12)
            )
            if ok and f.get("step", 1) == 1:
                ok = int(v) == v
                v = int(v)
        elif typ == "checkbox":
            ok = isinstance(v, bool)
        elif typ == "select":
            ok = v in [pair[0] for pair in f["options"]]
        elif typ in ("text", "textarea"):
            ok = isinstance(v, str) and len(v) <= 8192 and "\0" not in v
        if not ok:
            raise ValueError(f"请检查「{f['label']}」的内容或取值范围。")
        validated[k] = v
    return validated


def validate_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 6:
        raise ValueError("请提供 1 到 6 个处理步骤。")
    validated = []
    for step in steps:
        if (
            not isinstance(step, dict)
            or not isinstance(step.get("id"), str)
            or step["id"] not in TOOLS
        ):
            raise ValueError("存在未知工具。")
        tool = TOOLS[step["id"]]
        validated.append(
            dict(id=step["id"], options=validate_options(tool, step.get("options", {})))
        )
    return validated


def validate_files(tool, files):
    if not tool["min"] <= len(files) <= tool["max"]:
        raise ValueError(f"所需文件数量为 {tool['min']} 至 {tool['max']} 个。")
    allowed = {s.strip().lower() for s in tool["accept"].split(",") if s.strip()}
    for p in files:
        if allowed and p.suffix.lower() not in allowed:
            raise ValueError(f"不支持 {p.name}，请使用 {tool['accept']} 格式。")


def guard_document(p):
    if p.suffix.lower() not in (".docx", ".xlsx"):
        return
    try:
        with zipfile.ZipFile(p) as z:
            if len(z.filelist) > 10000 or sum(i.file_size for i in z.filelist) > MAX_OUTPUT:
                raise ValueError("文档解压后过大。")
    except zipfile.BadZipFile:
        raise ValueError(f"{p.name} 不是有效的 Office 文件，可能已加密。") from None


def transform(root, manifest):
    files = [root / "input" / n for n in manifest["names"]]
    for index, step in enumerate(validate_steps(manifest["steps"]), 1):
        t = TOOLS[step["id"]]
        out = root / f"step-{index}"
        out.mkdir()
        try:
            validate_files(t, files)
            if not step["id"].startswith("file_"):
                for p in files:
                    guard_document(p)
            mod = plugin(step["id"].split("_")[0])
            files = mod.run(step["id"], files, step["options"], out)
            if not files or len(files) > 5000 or len(files) != len(set(files)):
                raise ValueError("输出数量不正确，或存在重名文件。")
            if any(
                not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(out)
                for p in files
            ):
                raise ValueError("输出路径无效。")
            if sum(p.stat().st_size for p in files) > MAX_OUTPUT:
                raise ValueError("输出超过 500 MiB，请拆分任务。")
        except (ValueError, UnicodeError) as e:
            raise ValueError(f"第 {index} 步「{t['name']}」：{str(e)[:400]}") from None
    if len(files) == 1:
        return files[0]
    result = root / "处理结果.zip"
    with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2) as archive:
        for p in files:
            archive.write(p, p.relative_to(out))
    return result


def execute(root, names, steps):
    steps = validate_steps(steps)
    validate_files(TOOLS[steps[0]["id"]], [Path(n) for n in names])
    result = worker(root, dict(names=names, steps=steps))
    return root / result["path"]


def preview(root, name, sheet):
    return worker(root, dict(preview=name, sheet=sheet), timeout=30)["preview"]


def worker(root, job, timeout=300):
    (root / "job.json").write_text(json.dumps(job), encoding="utf8")
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        in ("PATH", "LANG", "LC_ALL", "TZ", "TESSDATA_PREFIX", "LD_LIBRARY_PATH", "FONTCONFIG_PATH")
    }
    env.update(
        TMPDIR=str(root),
        HOME=str(root),
        OMP_THREAD_LIMIT="2",
        OPENBLAS_NUM_THREADS="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    proc = subprocess.Popen(
        [sys.executable, "-s", "-B", str(ROOT / "engine.py")],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        raise ValueError(f"处理超过 {timeout} 秒，请减小任务规模。") from None
    if proc.returncode or not (root / "result.json").is_file():
        raise ValueError("处理进程异常退出，请检查文件格式、内存和磁盘空间。")
    result = json.loads((root / "result.json").read_text())
    if "error" in result:
        raise ValueError(result["error"])
    return result


if __name__ == "__main__":
    for kind, limit in [
        (resource.RLIMIT_FSIZE, MAX_OUTPUT + 4 * 1024**2),
        (resource.RLIMIT_AS, 4 * 1024**3),
        (resource.RLIMIT_CORE, 0),
    ]:
        _, hard = resource.getrlimit(kind)
        limit = min(limit, hard) if hard != -1 else limit
        resource.setrlimit(kind, (limit, limit))
    root = Path.cwd()
    try:
        job = json.loads((root / "job.json").read_text())
        if "preview" in job:
            source = root / "input" / job["preview"]
            guard_document(source)
            result = {"preview": plugin("sheet").preview(source, job["sheet"])}
        else:
            path = transform(root, job)
            result = {"path": str(path.relative_to(root))}
    except ValueError as exc:
        result = {"error": str(exc)}
    except Exception:
        traceback.print_exc()
        result = {"error": "文件处理失败，请检查格式、文件完整性及本机依赖。"}
    (root / "result.json").write_text(json.dumps(result))
