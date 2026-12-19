#!/bin/zsh
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PORT=8765
URL="http://127.0.0.1:${PORT}"

if lsof -iTCP:${PORT} -sTCP:LISTEN -t >/dev/null 2>&1; then
  echo "✦ 抽象图式记忆工坊已在后台运行，正在打开浏览器: ${URL}"
  open "${URL}"
  exit 0
fi

echo "✦ 正在启动 SCHEMA // 四六级 & 雅思抽象图式记忆工坊..."
echo "✦ 本地数据持久化位置: ${DIR}/data/vocab.db"
echo "✦ 访问地址: ${URL} （关闭此终端窗口即可停止服务）"

(sleep 0.6 && open "${URL}") &
python3 "${DIR}/server/app.py" --host 127.0.0.1 --port ${PORT}
