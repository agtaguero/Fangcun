"""Create versioned Linux suite source archives, without runtime data or secrets."""

import argparse
from pathlib import Path
from release import archive, VERSION

BASE = Path(__file__).resolve().parents[2]
PROGRAMS = ["office", "privacy", "web", "infra", "radar", "saas"]
SKIP = {
    ".env",
    "data",
    "wheels",
    ".venv",
    "venv",
    ".download-env",
    "node_modules",
    "dist",
    "distfiles",
    ".cache",
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".git",
    ".queue",
}
PUBLIC_EXAMPLES = {".env.example", "public.env.example"}


def source(root):
    files = {}
    for path in sorted(root.rglob("*")):
        local = path.relative_to(root)
        if not path.is_file() or path.is_symlink() or set(local.parts) & SKIP:
            continue
        if path.name not in PUBLIC_EXAMPLES and (
            path.name.startswith(".env")
            or path.name.endswith((".env", ".env.local", "-shm", "-wal", "~"))
            or path.suffix.lower()
            in {
                ".pyc",
                ".db",
                ".sqlite3",
                ".sqlite",
                ".log",
                ".key",
                ".pem",
                ".cer",
                ".pfx",
                ".crt",
                ".appimage",
                ".partial",
                ".zip",
                ".tar",
                ".gz",
                ".bak",
                ".p12",
            }
        ):
            continue
        files[str(local)] = path
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if not (output / f"Fangcun-{VERSION}-x86_64.AppImage").exists():
        parser.error("请先构建对应版本的 AppImage，归档将使用其修改时间。")
    groups = {project: source(BASE / project) for project in PROGRAMS}
    if any(not files for files in groups.values()):
        parser.error("本脚本需要完整套件源码。")
    suite = {
        name: BASE / name
        for name in ("README.md", "start.sh", "prepare-offline.sh", "offline.sh")
    }
    for project, files in groups.items():
        suite.update({project + "/" + k: v for k, v in files.items()})
        if project not in ("office", "web"):
            archive(output / (project + ".zip"), project, files)
    # Include the independent desktop benchmark so web verification never silently skips it.
    for part in ("benchmark", "demo"):
        fixture = BASE / "first-order" / part
        suite.update(
            {f"first-order/{part}/" + key: p for key, p in source(fixture).items()}
        )
    browser = {
        key: p for key, p in suite.items() if key.startswith(("web/", "first-order/"))
    }
    archive(output / "web.zip", "Fangcun-web", browser)
    desktop = {
        name: p for name, p in suite.items() if name.startswith(("office/", "privacy/"))
    }
    archive(output / "office.zip", "Fangcun-desktop", desktop)
    archive(output / "linux-suite.zip", "linux-suite", suite)


if __name__ == "__main__":
    main()
