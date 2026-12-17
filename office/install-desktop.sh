#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path
import os
p=Path.cwd()
if any(ch in str(p) for ch in '\n\r"$`%\\'):
    raise SystemExit('请把项目放在路径不含特殊符号的目录中。')
apps=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local'/'share'))/'applications'
apps.mkdir(parents=True,exist_ok=True)
dest=apps/'fangcun-office.desktop'
dest.write_text(f"""[Desktop Entry]
Type=Application
Name=方寸办公工具箱
Comment=批量处理表格、文档、图片与音视频
Exec=bash "{p}/desktop.sh"
Icon={p}/static/logo.svg
Terminal=true
Categories=Office;
""",encoding='utf8')
print('已安装菜单入口：',dest)
PY
