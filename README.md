# ORION LINK · 猎户链路

手机遥控电脑终端里的 AI 编程会话。开源、零依赖、不用截屏。

![ORION LINK](android/icon-512.png)

## 它是什么

电脑上跑一个轻量网关，把终端会话（tmux）推到手机上；手机可以看输出、发文字、按按键。
支持 Codex / Claude Code / Gemini CLI / OpenCode / Shell，也可自定义命令。Mac / Windows / Linux 都能跑。

## 快速开始

电脑端（二选一）：

- Mac / Linux：双击 `start.command` 或运行 `./start.sh`
- Windows：双击 `start.bat`
- 手动：`python3 server.py`

启动后终端会打印地址和配对令牌。手机装 App（见 Releases），填入地址和令牌，点「建立链路」。

## 安全说明

- 令牌等于终端完全控制权，不要给任何人，不要暴露到公网。
- 只在 Tailscale 组网或家庭 Wi-Fi 内使用。
- 网关默认只监听本机，远程访问请用 Tailscale。

## 下载

- 安卓 App：见 [Releases](https://github.com/ORIONLINKdev/orion-link/releases)
- 网页版：电脑启动网关后，手机浏览器打开网关地址即可，无需装 App。

## 许可

MIT
