#!/usr/bin/env bash
# 可选的 Linux 图形桌面入口。已有本机服务时只打开页面。
set -eu
cd "$(dirname "$0")"
port="${PORT:-3000}"
url="http://127.0.0.1:$port/"
ready() {
  python3 - "$url" <<'PY'
import json, sys, urllib.request
try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(sys.argv[1]+"api/tools",timeout=2) as r:
        assert any(t["id"]=="sheet_reconcile" for t in json.load(r)["tools"])
except Exception:
    sys.exit(1)
PY
}
if ready; then exec xdg-open "$url"; fi
bash ./run.sh &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true' EXIT
until ready; do
  kill -0 "$pid" 2>/dev/null || { wait "$pid"; exit 1; }
  sleep 1
done
echo "方寸已启动。关闭此终端，或按 Ctrl+C 停止。"
xdg-open "$url" || echo "请用浏览器访问 $url"
wait "$pid"
