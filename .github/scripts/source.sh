#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(realpath -m "${1:?output directory required}")
version=$(cd office && python -B -c 'from version import VERSION; print(VERSION)')
[[ $version =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]
[[ "$(cat VERSION)" == "$version" ]]
if [[ -n ${RELEASE_TAG:-} && $RELEASE_TAG != "v$version" ]]; then
    echo "标签 $RELEASE_TAG 与 office/version.py 的 $version 不一致" >&2
    exit 1
fi
mkdir -p "$out"
name="Fangcun-$version-source.zip"
git archive --format=zip --prefix="Fangcun-$version/" --output="$out/$name" HEAD
python -m zipfile -t "$out/$name"
(cd "$out" && sha256sum "$name" > SHA256SUMS)
