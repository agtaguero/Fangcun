#!/usr/bin/env bash
set -euo pipefail
umask 022
base=$(cd "$(dirname "$0")" && pwd)
work=$1
cache=$2
out=$3
cd "$work"
export LC_ALL=C
strip --strip-all -o tesseract-stripped btess/bin/tesseract
readelf -hW tesseract-stripped | grep 'Machine:.*X86-64'
if readelf -lW -dW tesseract-stripped | grep -E 'INTERP|NEEDED'; then
    echo "The OCR executable still has dynamic dependencies." >&2
    exit 1
fi
./tesseract-stripped --version

dir="$out/licenses"
install -d -m755 "$out" "$out/bin" "$dir"
install -m644 "$base/NOTICE.txt" "$dir/OCR-NOTICE.txt"
install -m644 "$base/sources.txt" "$dir/OCR-sources.txt"
install -m644 tesseract/LICENSE "$dir/Tesseract-LICENSE.txt"
install -m644 tesseract/AUTHORS "$dir/Tesseract-AUTHORS.txt"
install -m644 lept/leptonica-license.txt "$dir/Leptonica-LICENSE.txt"
sed -n '1,/^ \*===/p' lept/src/pngio.c > "$dir/Leptonica-PNG.txt"
install -m644 z/LICENSE "$dir/zlib-LICENSE.txt"
install -m644 png/LICENSE "$dir/libpng-LICENSE.txt"
install -m644 musl/COPYRIGHT "$dir/musl-COPYRIGHT.txt"
python3 - "$dir/musl-NOTICES.txt" <<'PY'
from pathlib import Path
import re
import sys

# Preserve third-party permissive notices accompanying musl's main license.
notices = {}
for part in ["math", "complex", "regex", "stdlib"]:
    for path in sorted((Path("musl/src") / part).glob("*.[ch]")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for note in re.findall(r"/\*.*?\*/", text, flags=re.S):
            if "copyright" in note.lower():
                notices.setdefault(note, []).append(str(path))
with open(sys.argv[1], "w", encoding="utf-8") as out:
    for note, files in notices.items():
        print(", ".join(files), note, "", sep="\n", file=out)
PY
install -m644 "$cache/COPYING3" "$dir/GCC-COPYING3.txt"
install -m644 "$cache/COPYING.RUNTIME" "$dir/GCC-RUNTIME-EXCEPTION.txt"
install -m755 tesseract-stripped "$out/bin/tesseract"
sha256sum "$out/bin/tesseract"
