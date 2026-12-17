#!/usr/bin/env bash
# Run after packaging/ocr/build.sh. Keep the downloaded compiler out of the archive.
set -euo pipefail
cd "$(dirname "$0")/../.."
stage=$(realpath "${1:?build directory required}")
name=fangcun-ocr-upstream-5.5.4
root="$stage/$name"
mkdir -p "$root/sources" "$root/packaging/ocr"
cp office/packaging/ocr/{NOTICE.txt,README.md,build.sh,compiler.sh,package.sh,sources.txt,verify.py} "$root/packaging/ocr/"
cp -r "$stage/ocr/licenses" "$root/"
while read -r hash file url; do
    [[ $file != musl-cross.tgz ]] || continue
    printf '%s  %s\n' "$hash" "$stage/ocr-cache/$file" | sha256sum --strict -c -
    cp "$stage/ocr-cache/$file" "$root/sources/"
done < office/packaging/ocr/sources.txt
(
    cd "$root"
    printf '%s\n' '请参阅 packaging/ocr/README.md。源码位于 sources/，构建工具链按清单单独下载。' > README.md
    sha256sum README.md sources/* licenses/* packaging/ocr/* > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -C "$stage" -cf - "$name" \
    | gzip -n > "$stage/release/$name.tar.gz"
