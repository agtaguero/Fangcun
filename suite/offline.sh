#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PIP_NO_INDEX=1
export PIP_FIND_LINKS="$(python3 -c 'from pathlib import Path; print(" ".join(Path(s,"wheels").resolve().as_uri() for s in ("office","saas")))')"
exec bash suite/start.sh "$@"
