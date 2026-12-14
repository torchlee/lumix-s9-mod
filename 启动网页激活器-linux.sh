#!/usr/bin/env bash
# LUMIX DC-S9 网页激活器 · macOS / Linux 启动器
# 用法：bash 启动网页激活器.command    （macOS 上可 chmod +x 后双击）
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PORT=8731

PY=""
for c in python3 python; do command -v "$c" >/dev/null 2>&1 && { PY="$c"; break; }; done

echo "============================================================"
echo "  LUMIX DC-S9 (FW 0210)  Verified Module Activator / 已过实拍模块激活器"
echo "  Feature activation + Video formats · click ENGLISH on the page for full English"
echo "============================================================"
if [ -z "$PY" ]; then echo "  没找到 python3 —— macOS 可 brew install python 或用系统自带 python3"; exit 1; fi
echo "  Python: $PY"

if lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then
  echo "  端口 $PORT 已被占用，直接复用"
else
  ( cd "$DIR/dist/web" && "$PY" -m http.server $PORT --bind 127.0.0.1 >/dev/null 2>&1 & echo $! > /tmp/s9web.pid )
  echo "  服务已启动（pid $(cat /tmp/s9web.pid 2>/dev/null)）"
fi

sleep 1
URL="http://127.0.0.1:$PORT/"
echo "  打开 $URL"
if [ "$(uname)" = "Darwin" ]; then
  open -a "Google Chrome" "$URL" 2>/dev/null || open -a "Microsoft Edge" "$URL" 2>/dev/null || open "$URL"
else
  google-chrome "$URL" 2>/dev/null || chromium "$URL" 2>/dev/null || microsoft-edge "$URL" 2>/dev/null || xdg-open "$URL"
fi

echo ""
echo "  Server is running in background. Stop it with:  kill \$(cat /tmp/s9web.pid)"