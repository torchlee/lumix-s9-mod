#!/data/data/com.termux/files/usr/bin/sh
# LUMIX DC-S9 Verified Module Activator · Termux launcher (Android) / 已过实拍模块激活器
# 用法：把 dist/web/ 拷到手机（如 ~/s9web），再 sh 启动网页激活器.sh
# 前提：pkg install python

DIR="$(cd "$(dirname "$0")" && pwd)"
PORT=8731

if ! command -v python >/dev/null 2>&1; then
  echo "缺 python，先跑： pkg install python"
  exit 1
fi

echo "Serving $DIR/dist/web at http://127.0.0.1:$PORT/  (从 $DIR/dist/web 起服务)"
echo "Open in Chrome: http://127.0.0.1:$PORT/  ·  用 Chrome 打开（localhost 才算安全上下文）"
echo "Ctrl-C to stop / 按 Ctrl-C 停止 · 功能激活 Feature activation / 视频制式 Video formats"

cd "$DIR/dist/web" && exec python -m http.server $PORT --bind 127.0.0.1