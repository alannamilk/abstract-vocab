@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ✦ 正在启动 SCHEMA // 四六级 ^& 雅思抽象图式记忆工坊...
echo ✦ 访问地址: http://127.0.0.1:8765
start "" "http://127.0.0.1:8765"
python server\app.py --host 127.0.0.1 --port 8765
pause
