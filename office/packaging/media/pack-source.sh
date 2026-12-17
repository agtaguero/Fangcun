#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Write a standalone corresponding-source archive, excluding all built files.
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")" && pwd)
dist=$(realpath "${1:-$here/distfiles}")
output=$(realpath -m "${2:-.}")
mkdir -p "$output"
(cd "$dist" && sha256sum --strict -c "$here/SHA256SUMS")
name=fangcun-media-source-7.1.6
stage=$(mktemp -d /tmp/fangcun-media-source.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
dir="$stage/$name"
mkdir -p "$dir/distfiles"
install -m 0755 "$here"/{fetch,build,install,pack-source}.sh "$dir"
install -m 0644 "$here"/{GCC-RUNTIME-EXCEPTION.txt,NOTICE.txt,README.md,SHA256SUMS,SOURCES,notices.py} "$dir"
while read -r sum file; do
    install -m 0644 "$dist/$file" "$dir/distfiles/$file"
done < "$here/SHA256SUMS"
tar -xOf "$dist/ffmpeg_7.1.6.orig.tar.xz" --wildcards '*/COPYING.GPLv2' > "$dir/COPYING"
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -C "$stage" -cf - "$name" \
    | gzip -1n > "$output/$name.tar.gz"
(cd "$output" && sha256sum "$name.tar.gz")
