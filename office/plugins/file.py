"""File operations always write copies to a new directory."""

import csv
import hashlib
import re
import shutil
import zipfile
from pathlib import Path


def tool(key, name, desc, *fields, accept="", minimum=1):
    return dict(
        id="file_" + key,
        name=name,
        desc=desc,
        accept=accept,
        min=minimum,
        max=100,
        fields=list(fields),
    )


def text(key, label, default="", **extra):
    return dict(key=key, label=label, type="text", default=default, **extra)


def num(key, label, default, low, high):
    return dict(key=key, label=label, type="number", default=default, min=low, max=high)


TEXT = ".txt,.md,.log,.csv,.tsv,.srt,.vtt"
TOOLS = [
    tool(
        "rename",
        "批量重命名",
        "按顺序编号，可保留原名、添加前后缀",
        text("prefix", "前缀", "资料-"),
        num("start", "起始序号", 1, 0, 9999999),
        num("width", "序号位数", 3, 1, 8),
        dict(key="original", label="附加原文件名", type="checkbox", default=False),
        text("suffix", "后缀"),
    ),
    tool("inventory", "生成文件清单", "导出名称、类型、字节数和 SHA-256 校验值"),
    tool("dedupe", "重复文件查找", "比对内容，保留首份并生成去重记录", minimum=2),
    tool("sort", "按类型归档", "按文件扩展名分目录，打包成 ZIP"),
    tool("zip", "压缩文件", "将选中的文件合并为一个 ZIP 压缩包"),
    tool(
        "merge",
        "合并文本",
        "按文件顺序合并多份文本，统一为 UTF-8",
        dict(key="heading", label="插入文件名作为分隔标题", type="checkbox", default=True),
        minimum=2,
        accept=TEXT,
    ),
    tool(
        "replace",
        "批量替换文本",
        "批量查找、删除或替换文件中的指定文字",
        text("find", "查找文字", placeholder="按字面匹配，区分大小写"),
        text("replacement", "替换为", placeholder="留空则删除"),
        accept=TEXT,
    ),
    tool(
        "lines",
        "整理文本行",
        "逐文件去除重复行、空行与首尾空格",
        *[
            dict(key=k, label=t, type="checkbox", default=True)
            for k, t in [
                ("trim", "移除首尾空格"),
                ("empty", "移除空行"),
                ("unique", "去重并保留首次出现的顺序"),
            ]
        ],
        accept=TEXT,
    ),
]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_cell(name):
    return "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name


def decoded(p):
    data = p.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    for enc in ["utf-8-sig", "gb18030"]:
        try:
            return data.decode(enc)
        except UnicodeError:
            pass
    raise ValueError(f"无法识别 {p.name} 的编码，请另存为 UTF-8。")


def run(tool_id: str, files: list[Path], options: dict, out: Path) -> list[Path]:
    opt = options
    results = []
    if tool_id == "file_rename":
        if re.search(r'[\\/\x00-\x1f:*?"<>|]', opt["prefix"] + opt["suffix"]):
            raise ValueError("前后缀不能含路径分隔符或文件名特殊字符。")
        for i, f in enumerate(files, opt["start"]):
            stem = opt["prefix"] + str(i).zfill(opt["width"])
            if opt["original"]:
                stem += "-" + f.stem
            name = stem + opt["suffix"] + f.suffix
            if len(name.encode()) > 245 or name.startswith("."):
                raise ValueError("文件名太长或以点开头，请调整设置。")
            results.append(shutil.copyfile(f, out / name))
        return results
    if tool_id in ("file_inventory", "file_dedupe"):
        unique = tool_id == "file_dedupe"
        report = out / ("去重记录.csv" if unique else "文件清单.csv")
        names = {p.name.casefold() for p in files}
        n = 1
        while unique and report.name.casefold() in names:
            n += 1
            report = out / f"去重记录 ({n}).csv"
        seen = {}
        if unique:
            (out / "保留文件").mkdir()
        with report.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["文件名", "扩展名", "字节数", "SHA-256", "与此文件相同"])
            for src in files:
                h = digest(src)
                w.writerow(
                    [
                        safe_cell(src.name),
                        safe_cell(src.suffix[1:]),
                        src.stat().st_size,
                        h,
                        safe_cell(seen.get(h, "")),
                    ]
                )
                if h not in seen:
                    seen[h] = src.name
                    if unique:
                        results.append(shutil.copyfile(src, out / "保留文件" / src.name))
        return [report, *results]
    if tool_id in ("file_zip", "file_sort"):
        result = out / ("分类归档.zip" if tool_id == "file_sort" else "文件打包.zip")
        with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
            for p in files:
                ext = p.suffix[1:].lower()
                folder = ext if re.fullmatch(r"[\w-]{1,30}", ext) else "其他"
                z.write(p, (folder + "/" if tool_id == "file_sort" else "") + p.name)
        return [result]
    if sum(f.stat().st_size for f in files) > 32 * 1024**2:
        raise ValueError("文本处理单次上限为 32 MiB。")
    if tool_id == "file_merge":
        result = out / "合并结果.txt"
        with result.open("w", encoding="utf-8") as f:
            for i, p in enumerate(files):
                if i:
                    f.write("\n\n")
                if opt["heading"]:
                    f.write("── " + p.name + " ──\n")
                f.write(decoded(p))
        return [result]
    for p in files:
        dest = out / p.name
        s = decoded(p)
        if tool_id == "file_replace":
            if not opt["find"]:
                raise ValueError("请填写要查找的文字。")
            if (
                len(s) + s.count(opt["find"]) * (len(opt["replacement"]) - len(opt["find"]))
                > 64 * 1024**2
            ):
                raise ValueError("替换后文本过大，请缩短替换内容。")
            dest.write_text(s.replace(opt["find"], opt["replacement"]), encoding="utf-8")
        elif tool_id == "file_lines":
            seen = set()
            with dest.open("w", encoding="utf-8") as target:
                for line in s.splitlines():
                    if opt["trim"]:
                        line = line.strip()
                    if opt["empty"] and not line.strip():
                        continue
                    if opt["unique"]:
                        if line in seen:
                            continue
                        seen.add(line)
                    target.write(line + "\n")
        else:
            raise ValueError("工具不存在")
        results.append(dest)
    return results
