"""Fetch the exact library revisions used by uruntime's squashfs helpers."""

import re, pathlib, subprocess, sys, concurrent.futures

base = pathlib.Path(sys.argv[1]).resolve()
out = base / "sources"
out.mkdir(exist_ok=True)
repos = {
    "SUPER_STRIP": "aunali1/super-strip",
    "MIMALLOC": "microsoft/mimalloc",
    "XZ": "tukaani-project/xz",
    "LZO": "nemequ/lzo",
    "ZLIB": "madler/zlib",
    "LZ4": "lz4/lz4",
    "ZSTD": "facebook/zstd",
    "LIBFUSE": "libfuse/libfuse",
}
urls = {}
for f in base.glob("squash*-static-*/build.sh"):
    for key, rev in re.findall(r"^([A-Z0-9_]+)_COMMIT=([0-9a-f]{40})", f.read_text(), re.M):
        if key in repos:
            urls[key + "-" + rev + ".tar.gz"] = (
                f"https://codeload.github.com/{repos[key]}/tar.gz/{rev}"
            )


def download(k):
    dest = out / k
    if not dest.exists():
        part = dest.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "--retry",
                "2",
                "--connect-timeout",
                "12",
                "--max-time",
                "120",
                "-fsSL",
                urls[k],
                "-o",
                str(part),
            ],
            check=True,
        )
        part.rename(dest)
    print(k, flush=True)


if not urls:
    raise ValueError("Extract squashfs-tools-static and squashfuse-static first.")
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(download, urls))
