#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "${1:-$here/distfiles}"
cd "${1:-$here/distfiles}"
while IFS= read -r url; do
    file=${url##*/}
    if [[ ! -f $file ]]; then
        curl --proto '=https' --proto-redir '=https' --fail --location --retry 2 \
             --output "$file.part" "$url"
        mv "$file.part" "$file"
    fi
done < "$here/SOURCES"
sha256sum -c "$here/SHA256SUMS"
