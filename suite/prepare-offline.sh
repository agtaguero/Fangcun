#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f saas/requirements.txt || { echo "请先按 suite/README.md 准备 Foldnote" >&2; exit 2; }
python3 -m venv .download-env
for project in office saas; do
  .download-env/bin/python -m pip download -d "$project/wheels" --only-binary=:all: -r "$project/requirements.txt"
done
echo '已下载当前 Python 和 Linux 平台的依赖。复制两个 wheels 目录到目标机器的对应目录，用 bash suite/offline.sh 启动。'
