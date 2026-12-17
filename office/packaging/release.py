"""Assemble customer and seller archives from an existing AppImage build."""

import argparse
import hashlib
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from version import VERSION

PRODUCT = f"Fangcun-{VERSION}"
MEDIA = "fangcun-media-source-7.1.6.tar.gz"


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def runtime_sources(cache, target):
    files = {
        name: HERE / name
        for name in (
            "inputs.tsv",
            "runtime-libraries.sha256",
            "fetch_runtime_sources.py",
        )
    }
    files["README.md"] = HERE / "runtime-README.md"
    for line in (HERE / "inputs.tsv").read_text().splitlines():
        name, sha, url = line.split()
        if name.startswith(("unsq-", "sqfuse-", "squash", "uruntime-source")):
            source = cache / name
            if digest(source) != sha:
                raise ValueError(name)
            files[name] = source
    for line in (HERE / "runtime-libraries.sha256").read_text().splitlines():
        sha, name = line.split()
        source = cache / "sources" / name
        if digest(source) != sha:
            raise ValueError(name)
        files["sources/" + name] = source
    with tarfile.open(target, "w") as out:
        for name, path in files.items():
            info = tarfile.TarInfo("runtime-sources/" + name)
            info.size = path.stat().st_size
            with path.open("rb") as src:
                out.addfile(info, src)


def archive(path, directory, items):
    partial = path.with_suffix(".partial")
    with zipfile.ZipFile(partial, "w") as out:
        for name, file in sorted(items.items()):
            info = zipfile.ZipInfo(
                directory + "/" + name,
                time.gmtime(
                    (path.parent / f"{PRODUCT}-x86_64.AppImage").stat().st_mtime
                )[:6],
            )
            info.create_system = 3
            executable = name.endswith((".sh", ".AppImage", "/AppRun"))
            info.external_attr = (stat.S_IFREG | (0o755 if executable else 0o644)) << 16
            if not name.endswith((".AppImage", ".gz", ".tar", ".png", ".xlsx")):
                info.compress_type = zipfile.ZIP_DEFLATED
            if isinstance(file, bytes):
                out.writestr(info, file)
            else:
                with file.open("rb") as src, out.open(info, "w") as dst:
                    shutil.copyfileobj(src, dst)
    with zipfile.ZipFile(partial) as check:
        bad = check.testzip()
        if bad:
            raise ValueError(bad)
    partial.replace(path)
    print(digest(path), path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    folder = args.output
    app = folder / f"{PRODUCT}-x86_64.AppImage"
    notice = folder / "THIRD-PARTY-NOTICES.txt"
    with app.open("rb") as src:
        if src.read(11)[8:] != b"AI\x02":
            raise ValueError("Expected type 2 AppImage")
    media = folder / MEDIA
    with tarfile.open(media) as src:
        src.getmember(MEDIA.removesuffix(".tar.gz") + "/build.sh")
    runtime = folder / "fangcun-runtime-sources.tar"
    runtime_sources(args.cache, runtime)
    customer = {
        app.name: app,
        notice.name: notice,
        "QuickStart.html": HERE / "QuickStart.html",
        "logo.svg": ROOT / "static/logo.svg",
        "result.png": ROOT / "docs/result.png",
        "sources/" + MEDIA: media,
        "sources/" + runtime.name: runtime,
    }
    assets = {
        p.name: p
        for p in (ROOT / "sales").iterdir()
        if p.is_file() and p.suffix in {".pdf", ".html", ".png", ".xlsx", ".md"}
    }
    customer.update({k: p for k, p in assets.items() if p.suffix == ".xlsx"})
    customer["SHA256SUMS"] = "".join(
        f"{digest(p)}  {name}\n" for name, p in sorted(customer.items())
    ).encode()
    archive(folder / f"{PRODUCT}-customer.zip", PRODUCT, customer)
    for name in (
        "desktop.png",
        "reconcile.png",
        "result.png",
        "station.png",
        "privacy.png",
        "mobile.png",
    ):
        assets[name] = ROOT / "docs" / name
    archive(folder / f"{PRODUCT}-sales.zip", "Fangcun-sales", assets)


if __name__ == "__main__":
    main()
