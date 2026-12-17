#!/usr/bin/env bash
# 本地启动器，不安装系统包，不修改自启动配置。
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
choice="${1:-all}"
if [[ "$choice" == all ]] && [[ ! -f radar/run.sh || ! -f saas/run.sh ]]; then
  echo "联合启动需要另行检出 OpportunityRadar 与 Foldnote，参见 suite/README.md" >&2
  exit 2
fi
case "$choice" in
  office|saas|radar) shift; exec bash "$choice/run.sh" "$@" ;;
  all) ;;
  *) echo "用法：bash suite/start.sh [all|office|radar|saas]" >&2; exit 2 ;;
esac
export HOST=127.0.0.1
declare -a ids=()
shutdown() {
  trap - EXIT INT TERM
  for pid in "${ids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
  wait || true
}
trap shutdown EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
start_app() {
  echo "启动 $1   http://127.0.0.1:$2"
  PORT="$2" bash "$1/run.sh" &
  ids+=("$!")
}
start_app office "${OFFICE_PORT:-3000}"
start_app radar "${RADAR_PORT:-3001}"
start_app saas "${SAAS_PORT:-3002}"
echo "首次启动可能需要安装 Python 依赖。按 Ctrl+C 一并停止三个服务。"
wait -n || { echo "有服务启动失败，请检查端口和上方日志。也可用 bash suite/start.sh office 单独启动。" >&2; exit 1; }
