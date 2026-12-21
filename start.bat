@echo off
chcp 65001 >nul
title ORION LINK
cd /d "%~dp0"

echo ================================================
echo   ORION LINK - 猎户链路
echo ================================================
echo.
echo Windows 需要在 WSL（Linux 子系统）里运行，因为会话靠 tmux。
echo.

where wsl >nul 2>nul
if errorlevel 1 (
  echo 没检测到 WSL。先以管理员身份打开 PowerShell，运行：wsl --install
  echo 装好重启后，再双击这个文件。
  pause
  exit /b 1
)

echo 正在 WSL 里启动…第一次运行会自动检查 tmux 和 Python。
echo 启动后手机和电脑连同一个 Wi-Fi（或都开 Tailscale），
echo 用手机浏览器打开打印的地址，输入配对令牌即可。
echo 注意：只在自家网络 / Tailscale 里用，不要把端口映射到公网。
echo 按 Ctrl+C 停止。
echo.

wsl bash -lc "cd \"$(wslpath '%CD%')\" && (command -v tmux >/dev/null || sudo apt update && sudo apt install -y tmux python3) && python3 server.py --host 0.0.0.0"

pause
