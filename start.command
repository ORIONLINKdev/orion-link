#!/bin/bash
# ORION LINK 一键启动（macOS 双击 / Linux 运行）
cd "$(dirname "$0")" || exit 1

echo "================================================"
echo "  ORION LINK · 猎户链路"
echo "================================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "没找到 Python 3。macOS 可运行：xcode-select --install"
  echo "Linux 可运行：sudo apt install python3（或对应包管理器）"
  read -r -p "按回车关闭…" _
  exit 1
fi

if ! command -v tmux >/dev/null 2>&1; then
  echo "提醒：还没装 tmux，界面能打开，但会话功能用不了。"
  echo "  macOS：brew install tmux"
  echo "  Linux：sudo apt install tmux"
  echo
fi

echo "启动后，手机和电脑连同一个 Wi-Fi（或都开 Tailscale），"
echo "用手机浏览器打开下面打印的地址，输入配对令牌即可。"
echo "注意：只在自家网络 / Tailscale 里用，不要把端口映射到公网。"
echo "按 Ctrl+C 停止。"
echo

exec python3 server.py --host 0.0.0.0
