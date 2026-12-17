#!/usr/bin/env bash
set -euo pipefail
umask 077
root="$(cd "$(dirname "$0")" && pwd)"
py="${PYTHON:-python3}"
if [[ -x "$root/.venv/bin/python" ]]; then py="$root/.venv/bin/python"; fi
"$py" -c 'import sys; sys.exit(0 if sys.version_info>=(3,10) else "请先安装 Python 3.10 或更高版本")'
if ! "$py" -c 'import fastapi, uvicorn, python_multipart, openpyxl, PIL, pypdf, pypdfium2, docx; assert tuple(map(int,fastapi.__version__.split(".")[:2]))>=(0,115); assert int(pypdf.__version__.split(".")[0])>=6; assert int(PIL.__version__.split(".")[0])>=11' 2>/dev/null; then
  if [[ ! -x "$root/.venv/bin/python" ]]; then "$py" -m venv "$root/.venv"; fi
  py="$root/.venv/bin/python"
  "$py" -m pip install -r "$root/requirements.txt"
fi
if [[ -z "${TESSDATA_PREFIX:-}" && -f "$root/tessdata/chi_sim.traineddata" ]]; then
  if ! tesseract --list-langs 2>/dev/null | grep -qx chi_sim; then
    export TESSDATA_PREFIX="$root/tessdata"
  fi
fi
case "${1:-}" in
  cli) shift; exec "$py" "$root/cli.py" "$@" ;;
  test) cd "$root"; exec "$py" -m unittest discover -v ;;
  smoke) cd "$root"; exec "$py" tests/smoke.py ;;
esac
cd "$root"
exec "$py" -m uvicorn app:app --host 127.0.0.1 --port "${PORT:-3000}" --no-proxy-headers --no-access-log
