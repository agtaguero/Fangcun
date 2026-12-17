"""Preserve additional permissive file-level notices from the source archives."""
# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import re

notice = re.compile(
    r"permission is hereby granted|permission to use, copy|redistribution and use|"
    r"redistributions in binary form|permission to deal in|"
    r"permission to (?:use|copy) this software|permission to (?:use|copy) (?:and|or) distribute",
    re.I,
)
blocks = re.compile(r"/\*[\s\S]*?\*/|(?:^[ \t]*(?:;|//|@|# )[^\n]*\n)+", re.M)
notices = {}
for name in ("ffmpeg", "dav1d", "musl", "lame", "x264", "zlib"):
    for path in sorted(Path(name).rglob("*")):
        if path.suffix.lower() not in {".c", ".h", ".asm", ".s", ".inc", ".inl", ".cpp"}:
            continue
        if "build" in path.parts or not path.is_file():
            continue
        raw = path.read_bytes()
        try:
            content = raw.decode("utf-8")
        except UnicodeError:
            content = raw.decode("latin1")
        if not notice.search(content):
            continue
        for block in blocks.findall(content + "\n"):
            if notice.search(block):
                notices.setdefault(block.rstrip(), []).append(str(path))
print("Supplementary upstream notices, including platform variants.\n")
for text, paths in notices.items():
    print("\n".join(paths), "\n", text, "\n", sep="\n")
