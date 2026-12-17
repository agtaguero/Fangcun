#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1
export TESSDATA_PREFIX="$PWD/office/tessdata"
(cd "$TESSDATA_PREFIX" && sha256sum --strict -c SHA256SUMS)
python -c 'import httpx'
for tool in ffmpeg ffprobe tesseract; do command -v "$tool"; done
(cd office && python -m unittest discover -s tests -t . -v)
(cd privacy && python -m unittest discover -s tests -t . -v)
(cd office && python tests/smoke.py)
