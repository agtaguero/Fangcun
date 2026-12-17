#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "$2")
cd "$1"
licenses="$out/licenses"
mkdir -p "$out/bin" "$licenses"
for tool in ffmpeg ffprobe; do
    file=ffmpeg/$tool
    headers=$(readelf -lW "$file")
    dynamic=$(readelf -dW "$file")
    if [[ $headers == *INTERP* || $dynamic == *NEEDED* ]]; then
        echo "Expected a static executable: $file" >&2
        exit 1
    fi
    version=$("$file" -version)
    [[ $version == *--disable-network* && $version == *--enable-gpl* && $version != *--enable-nonfree* ]]
    install -m 0755 "$file" "$out/bin/$tool"
done
install -m 0644 "$here"/{NOTICE.txt,GCC-RUNTIME-EXCEPTION.txt,SHA256SUMS,SOURCES} "$licenses"
install -m 0644 ffmpeg/COPYING.GPLv2 "$licenses/FFmpeg-GPLv2.txt"
install -m 0644 ffmpeg/COPYING.GPLv3 "$licenses/GPLv3.txt"
install -m 0644 ffmpeg/COPYING.LGPLv2.1 "$licenses/FFmpeg-LGPLv2.1.txt"
install -m 0644 ffmpeg/LICENSE.md "$licenses/FFmpeg-LICENSE.md"
install -m 0644 x264/COPYING "$licenses/x264-COPYING.txt"
install -m 0644 x264/AUTHORS "$licenses/x264-AUTHORS.txt"
install -m 0644 lame/COPYING "$licenses/LAME-COPYING.txt"
install -m 0644 lame/LICENSE "$licenses/LAME-LICENSE.txt"
install -m 0644 dav1d/COPYING "$licenses/dav1d-COPYING.txt"
install -m 0644 zlib/LICENSE "$licenses/zlib-LICENSE.txt"
install -m 0644 musl/COPYRIGHT "$licenses/musl-COPYRIGHT.txt"
python3 -X utf8 "$here/notices.py" > "$licenses/Additional-Notices.txt"
"$out/bin/ffmpeg" -version > "$licenses/Build.txt"
(cd "$out" && sha256sum bin/ffmpeg bin/ffprobe >> "$licenses/Build.txt")
