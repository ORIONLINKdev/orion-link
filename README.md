# ORION LINK · 猎户链路

用手机跟进和指挥电脑终端里正在跑的 AI 编程会话。离开电脑后，AI 跑到一半要你批准一条命令、回答一个问题、或者看一眼进度再决定下一步——这些在手机上就能做完，不用它干等。

不绑任何一家智能体：Codex、Claude Code、Gemini CLI、OpenCode，或者任何能在终端里跑的程序，都可以。原理很简单：AI 跑在电脑的 tmux 会话里，网关把终端输出推到手机网页，手机把文字和按键发回去。只做终端，不截屏、不做远程桌面。

打开手机页面先是一段科幻感启动自检，然后就是极简主界面：选会话、看输出、发指令、批准/拒绝，一个屏幕看完。深空黑 + 霓虹青绿的全息 UI，卡片悬浮倾斜有裸眼 3D 纵深，但按钮少而大、文字对比度拉满。

## 特点

- **零依赖**：网关是单个 Python 文件（`server.py`），只用 Python 3 标准库，不用 `pip install` 任何东西。
- **手机两种用法**：安卓可装独立 App（`orion-link.apk`，首次填地址和令牌后打开自动连）；也可以手机浏览器打开界面，「添加到主屏幕」当 App 用。
- **多元化**：新建会话可选 Codex / Claude Code / Gemini CLI / OpenCode / 普通 Shell 预设，也能填任意自定义命令。
- **审批友好**：大号的「同意 (y) / 拒绝 (n)」按钮，外加回车、Ctrl+C、Esc、方向键等快捷键。
- **数据不出你家**：网关跑在你自己的电脑上，没有第三方服务器。远程访问靠 Tailscale 组网。

## 快速开始

**最简单：一键启动，不用敲命令。**

- **Mac**：双击 `start.command`
- **Windows**：双击 `start.bat`（会自动进 WSL，第一次会装 tmux）
- **Linux**：运行 `./start.sh`

启动窗口会打印地址和配对令牌。手机和电脑连同一个 Wi-Fi（或都开 Tailscale）：安卓 App 首次打开填这个地址和令牌、点「建立链路」，之后打开自动连；用浏览器的话打开地址、输入令牌即可，再点浏览器菜单「添加到主屏幕」，桌面上就有猎户座图标。注意安卓 App 自动连需要用本包的 `server.py`（旧版网关不认 App 传的令牌，会让你在页面里再输一次）。

注意：一键启动会监听局域网地址，方便手机连；只在自家网络 / Tailscale 里用，**不要把端口映射到公网**，令牌也别给任何人。

想手动启动也可以，前提是电脑上有 Python 3 和 tmux：

```bash
python3 server.py
```

启动后终端会打印地址和配对令牌，类似：

```
========================================================
  ORION LINK 猎户链路 v0.1.0
  地址:     http://127.0.0.1:8765/
  配对令牌: xxxxxxxxxxxxxxxx
  tmux:     /usr/bin/tmux
  按 Ctrl+C 停止。
========================================================
```

手机和电脑在同一个 Wi-Fi 时，还需要让网关监听局域网地址（见下面「远程访问」；只在本机浏览器试用则直接打开 `http://127.0.0.1:8765/`）。打开页面后输入配对令牌即可，令牌会保存在手机浏览器里，下次不用再输。

可选参数：

```bash
python3 server.py --port 9000          # 换端口
python3 server.py --token mysecret     # 自己指定令牌（默认随机生成）
python3 server.py --host 0.0.0.0       # 监听所有网卡（局域网可访问，谨慎）
```

## 三种电脑的用法

### macOS

```bash
brew install tmux        # 没装 tmux 的话
python3 server.py
```

### Linux

```bash
sudo apt install tmux    # Ubuntu / Debian；其他发行版用对应的包管理器
python3 server.py
```

### Windows（在 WSL 里跑）

Windows 本身没有 tmux，请在 WSL（Ubuntu）里运行。AI 工具也装在 WSL 里、项目文件放在 WSL 的文件系统里，体验最好。

```powershell
wsl --install            # 第一次用 WSL 时，在 PowerShell 里执行，然后重启
```

进入 WSL 终端后：

```bash
sudo apt update && sudo apt install -y tmux python3
python3 server.py
```

注意：WSL2 的网络是 NAT 模式，手机通过 Tailscale 访问时，建议把 Tailscale 也装在 WSL 里（`curl -fsSL https://tailscale.com/install.sh | sh`），这样手机能直接连到 WSL 的 Tailscale 地址。如果 Tailscale 只装在 Windows 宿主机上，需要在 Windows 里做端口转发，比较麻烦，不推荐。

## 在 tmux 里跑 AI 工具

两种方式，随你习惯：

**方式一：在手机上新建。** 配对后点「新建会话」，起个名字，选 Codex / Claude Code / Gemini CLI / OpenCode 预设（或填自定义命令），点「新建并打开」就行。预设就是在新会话里直接运行对应命令，所以电脑上要先装好那个工具。

**方式二：在电脑上先开好。** 在电脑终端里：

```bash
tmux new -s codex     # 新建名为 codex 的会话
codex                 # 在里面启动你的 AI 工具（换成 claude / gemini / opencode 都行）
# 按 Ctrl+B 然后按 D，可以脱离会话，AI 继续在后台跑
```

之后手机上刷新列表，就能看到这个会话，点进去接着指挥。回到电脑前想接回会话：`tmux attach -t codex`。

小提示：一个智能体开一个会话，名字起清楚（比如 `codex-项目A` 只支持字母数字和 `-`、`_`，可以用 `codex-a`），手机上切换不迷糊。

## 远程访问（不在家也能连）

**推荐 Tailscale（免费，个人版够用）：**

1. 电脑和手机都安装 Tailscale，登录同一个账号。
2. 电脑上启动网关时监听 Tailscale 地址，或者监听所有网卡：
   ```bash
   python3 server.py --host 0.0.0.0
   ```
3. 手机浏览器打开 `http://<电脑的 Tailscale 地址>:8765/`（地址形如 `100.x.x.x`，在 Tailscale App 里能看到），输入配对令牌。

这样流量走 Tailscale 的加密隧道，不经过公网暴露。**不要**把 8765 端口直接映射/暴露到公网——令牌是唯一的门锁，公网扫描迟早会找到它。

只在家里用、手机电脑同一 Wi-Fi 的话，`--host 0.0.0.0` 后用电脑的局域网 IP（`192.168.x.x`）访问也可以，但同样别把令牌告诉别人。

## 安全模型

- 网关默认只监听 `127.0.0.1`，不对局域网和公网开放；要对外必须显式加 `--host`。
- 所有 API 都需要配对令牌（请求头 `X-Token`，SSE 流用查询参数）。令牌默认随机生成，重启即换新；用 `--token` 固定时请用足够长的随机字符串。
- 拿到令牌的人等于拿到你终端的完整控制权——能看输出、能敲任何命令。令牌只给自己，别截图外传。
- 只做终端：不截屏、不录屏、不远程桌面。手机看到的只有 tmux 会话的文字输出。
- 会话名和按键有白名单校验；自定义命令是给令牌持有者的正常功能（反正他已经能敲终端了）。
- 电脑要保持开机联网，AI 会话才不会断。合盖休眠会断，长时间离开记得设置不休眠（插电时）。

## API 一览

所有接口都需要令牌（`X-Token: <令牌>` 请求头；`/api/stream` 也可 `?token=`）。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 手机端网页界面（无需令牌，页面内输入） |
| GET | `/api/health` | 健康检查，含 tmux 是否可用 |
| GET | `/api/sessions` | 会话列表（名字、窗口数、是否被电脑端打开） |
| GET | `/api/capture?session=名字&lines=300` | 抓取会话最近输出（纯文本） |
| GET | `/api/stream?session=名字&token=令牌` | SSE 实时输出流（每秒，有变化才推） |
| POST | `/api/send` | 发文字：`{"session":"codex","text":"继续","enter":true}` |
| POST | `/api/key` | 发按键：`{"session":"codex","key":"C-c"}`（白名单：Enter、Escape、Tab、方向键、Ctrl 组合、y/n/q 等） |
| POST | `/api/new` | 新建会话：`{"name":"codex","preset":"codex"}` 或 `{"name":"x","command":"任意命令"}`；preset 可选 codex / claude / gemini / opencode / shell |
| POST | `/api/kill` | 结束会话：`{"session":"codex"}` |

## 常见问题

**手机打开页面但连不上？**
先确认网关还在跑、手机和电脑网络通（同一 Wi-Fi 或 Tailscale 已连接）、地址和端口没写错。默认监听 `127.0.0.1` 时手机是连不上的，要加 `--host 0.0.0.0` 或监听 Tailscale 地址。

**提示没有 tmux？**
按上面对应系统的命令装一下，装完重启网关。

**AI 的界面在手机上排版乱？**
终端宽度按电脑上 tmux 窗口的尺寸走。手机上看输出是自动换行的纯文本，长行会折行，属于正常现象；关键信息（问题、审批提示）一般都能看清。

**能同时管多台电脑吗？**
每台电脑跑一个网关，手机浏览器分别打开、各自配对即可。把不同电脑的页面都「添加到主屏幕」，起名区分。

## 许可

MIT，见 [LICENSE](LICENSE)。随便用、随便改、随便分发，保留版权声明即可。
