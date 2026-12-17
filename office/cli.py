"""Run one tool or an exported workflow. Existing output files are never replaced."""

import argparse
import json
import tempfile
from pathlib import Path
import shutil
import engine


def main():
    p = argparse.ArgumentParser(description="方寸办公工具箱 · 批处理")
    p.add_argument("--list", action="store_true", help="列出工具")
    p.add_argument("--info", choices=engine.TOOLS, metavar="ID", help="查看工具参数")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--tool", metavar="ID", help="工具 ID")
    source.add_argument("--flow", type=Path, help="工作流 JSON 文件")
    p.add_argument("--options", default="{}", help="工具参数 JSON")
    p.add_argument("-o", "--output", type=Path, default=Path("results"), help="输出文件夹")
    p.add_argument("files", type=Path, nargs="*")
    args = p.parse_args()
    if args.list:
        for t in engine.TOOLS.values():
            print(f"{t['id']:20} {t['name']}  {t['desc']}")
        return
    if args.info:
        print(json.dumps(engine.TOOLS[args.info], ensure_ascii=False, indent=2))
        return
    if not args.files or not (args.tool or args.flow):
        p.error("请选择工具或工作流并传入文件。")
    try:
        if args.flow:
            payload = json.loads(args.flow.read_text(encoding="utf-8-sig"))
            steps = payload.get("steps") if isinstance(payload, dict) else payload
        else:
            steps = [dict(id=args.tool, options=json.loads(args.options))]
        if len(args.files) > 100 or not all(f.is_file() for f in args.files):
            raise ValueError("最多选择 100 个常规文件。")
        if sum(f.stat().st_size for f in args.files) > engine.MAX_INPUT:
            raise ValueError("文件总量不能超过 200 MiB。")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "input").mkdir()
            used = set()
            names = []
            for f in args.files:
                names.append(engine.safe_name(f.name, used))
                shutil.copyfile(f, root / "input" / names[-1])
            result = engine.execute(root, names, steps)
            args.output.mkdir(exist_ok=True, parents=True)
            target = args.output / result.name
            with result.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            print(target.resolve())
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
