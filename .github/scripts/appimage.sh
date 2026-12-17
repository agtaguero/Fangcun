#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
stage=$(realpath "${1:?empty build directory required}")
out="$stage/release"
mkdir "$out"
bash .github/scripts/source.sh "$out"
export PYTHONDONTWRITEBYTECODE=1
export OCR_CACHE="$stage/ocr-cache"
python -m pip download --only-binary=:all: --require-hashes -r office/packaging/linux-x86_64.lock -d "$stage/wheels"
bash office/packaging/media/fetch.sh "$stage/distfiles"
bash office/packaging/media/build.sh "$stage/media" "$stage/distfiles"
bash office/packaging/ocr/build.sh "$stage/ocr"
python office/packaging/ocr/verify.py "$stage/ocr" "$PWD/office/tessdata"
PATH="$stage/media/bin:$stage/ocr/bin:$PATH" bash .github/scripts/test.sh
python office/packaging/build_appimage.py --download --cache "$stage/cache" --wheels "$stage/wheels" \
    --media "$stage/media" --ocr "$stage/ocr" --output "$out"
bash office/packaging/media/pack-source.sh "$stage/distfiles" "$out"
bash .github/scripts/pack-ocr.sh "$stage"
python office/packaging/release.py --cache "$stage/cache" --output "$out"
version=$(cd office && python -B -c 'from version import VERSION; print(VERSION)')
image="$out/Fangcun-$version-x86_64.AppImage"
"$image" --appimage-offset
"$image" --version | grep -F " $version"
"$image" --self-test
python office/packaging/check_v2.py "$image"
unzip -q "$out/Fangcun-$version-customer.zip" -d "$stage/customer"
(cd "$stage/customer/Fangcun-$version" && sha256sum --strict -c SHA256SUMS)
(
    cd "$out"
    sha256sum "Fangcun-$version-"{customer.zip,sales.zip,source.zip,x86_64.AppImage} \
        THIRD-PARTY-NOTICES.txt fangcun-media-source-*.tar.gz fangcun-ocr-upstream-*.tar.gz \
        fangcun-runtime-sources.tar > SHA256SUMS
    sha256sum --strict -c SHA256SUMS
)
