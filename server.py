#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ORION LINK（猎户链路）— 用手机跟进和指挥电脑终端里的 AI 编程会话。

单文件、零依赖（Python 3 标准库）。网关跑在你自己的电脑上，
把 tmux 会话的输出通过网页推给手机，手机可以发文字和按键回去。

安全模型：
- 默认只监听 127.0.0.1，不对局域网/公网开放。
- 所有 API 都需要配对令牌（启动时随机生成并打印，或用 --token 指定）。
- 远程访问请用 Tailscale 等组网工具，不要把端口直接暴露到公网。
- 只做终端，不截屏、不做远程桌面。

用法：
    python3 server.py                 # 默认 127.0.0.1:8765
    python3 server.py --port 9000
    python3 server.py --host 0.0.0.0  # 谨慎：局域网可见，务必配合令牌
    python3 server.py --token mysecret
"""

import argparse
import json
import re
import secrets
import shutil
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

VERSION = "0.1.0"
TMUX = shutil.which("tmux")
SESSION_NAME_RE = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")

# 允许通过 /api/key 发送的按键白名单（tmux send-keys 的键名）
ALLOWED_KEYS = {
    "Enter", "Escape", "Tab", "BSpace", "Space",
    "Up", "Down", "Left", "Right",
    "C-c", "C-d", "C-z", "C-l", "C-r", "C-a", "C-e", "C-u", "C-k", "C-w",
    "y", "n", "q",
}

# 新建会话的命令预设（也可传自定义命令字符串）
COMMAND_PRESETS = {
    "shell": "",
    "codex": "codex",
    "claude": "claude",
    "gemini": "gemini",
    "opencode": "opencode",
}


def run_tmux(args, timeout=5):
    """运行 tmux 命令，返回 (returncode, stdout, stderr)。"""
    if not TMUX:
        return 127, "", "tmux not found"
    try:
        p = subprocess.run(
            [TMUX] + args,
            capture_output=True, text=True, timeout=timeout,
        )
        return p.returncode, p.stdout, p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "tmux command timed out"


def list_sessions():
    rc, out, _ = run_tmux([
        "list-sessions", "-F",
        "#{session_name}\t#{session_windows}\t#{session_attached}\t#{session_created}",
    ])
    if rc != 0:
        # 没有 tmux server 在跑时 list-sessions 返回非 0，属于正常情况
        return []
    sessions = []
    for line in out.strip().splitlines():
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        name, windows, attached, created = parts[:4]
        sessions.append({
            "name": name,
            "windows": int(windows) if windows.isdigit() else windows,
            "attached": attached not in ("0", "", "false"),
            "created": int(created) if created.isdigit() else created,
        })
    return sessions


def capture_pane(session, lines=300):
    # -p 打印到 stdout，-J 合并折行，不加 -e 即不带 ANSI 转义
    rc, out, err = run_tmux([
        "capture-pane", "-t", session, "-p", "-J", "-S", f"-{lines}",
    ])
    if rc != 0:
        return None, err or "capture failed"
    return out.rstrip("\n"), None


def send_text(session, text, enter=True):
    if text:
        rc, _, err = run_tmux(["send-keys", "-t", session, "-l", "--", text])
        if rc != 0:
            return err or "send-keys failed"
    if enter:
        rc, _, err = run_tmux(["send-keys", "-t", session, "Enter"])
        if rc != 0:
            return err or "send-keys Enter failed"
    return None


def send_key(session, key):
    rc, _, err = run_tmux(["send-keys", "-t", session, key])
    return None if rc == 0 else (err or "send-keys failed")


def new_session(name, command):
    args = ["new-session", "-d", "-s", name]
    if command:
        args.append(command)
    rc, _, err = run_tmux(args)
    return None if rc == 0 else (err or "new-session failed")


def kill_session(name):
    rc, _, err = run_tmux(["kill-session", "-t", name])
    return None if rc == 0 else (err or "kill-session failed")


INDEX_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#04070d">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='22' fill='%2304070d'/%3E%3Cg stroke='%2322d3ee' stroke-width='3'%3E%3Cpath d='M28 24 L50 44 L74 22 M50 44 L38 72 M50 44 L66 74 M38 72 L66 74' fill='none'/%3E%3C/g%3E%3Cg fill='%2334f5a2'%3E%3Ccircle cx='28' cy='24' r='6'/%3E%3Ccircle cx='74' cy='22' r='6'/%3E%3Ccircle cx='38' cy='72' r='6'/%3E%3Ccircle cx='66' cy='74' r='6'/%3E%3C/g%3E%3Ccircle cx='50' cy='44' r='8' fill='%23ffffff'/%3E%3C/svg%3E">
<title>ORION LINK · 猎户链路</title>
<style>
  :root{
    --bg:#04070d; --panel:rgba(13,22,38,.72); --panel2:rgba(10,18,32,.88);
    --text:#e8f4ff; --muted:#8fb3cc; --cyan:#22d3ee; --green:#34f5a2;
    --danger:#ff5d73; --line:rgba(34,211,238,.35);
    --glow:0 0 18px rgba(34,211,238,.45), 0 0 42px rgba(34,211,238,.16);
  }
  *{box-sizing:border-box; -webkit-tap-highlight-color:transparent}
  html,body{height:100%}
  body{margin:0; color:var(--text); font-size:16px; overflow-x:hidden;
       font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
       background:
         radial-gradient(1100px 600px at 85% -10%, rgba(34,211,238,.14), transparent 60%),
         radial-gradient(900px 700px at -10% 110%, rgba(52,245,162,.08), transparent 60%),
         var(--bg);}
  /* 背景层：网格 + 星点（视差） */
  .bg-grid,.bg-stars{position:fixed; inset:-60px; pointer-events:none; z-index:0; will-change:transform}
  .bg-grid{background:
      linear-gradient(rgba(34,211,238,.055) 1px, transparent 1px),
      linear-gradient(90deg, rgba(34,211,238,.055) 1px, transparent 1px);
    background-size:44px 44px;
    -webkit-mask-image:radial-gradient(ellipse 90% 70% at 50% 30%, #000 30%, transparent 100%);
            mask-image:radial-gradient(ellipse 90% 70% at 50% 30%, #000 30%, transparent 100%);}
  .bg-stars{background-image:
      radial-gradient(1.5px 1.5px at 12% 22%, rgba(232,244,255,.9), transparent 60%),
      radial-gradient(1px 1px at 68% 12%, rgba(34,211,238,.9), transparent 60%),
      radial-gradient(1.5px 1.5px at 84% 38%, rgba(232,244,255,.7), transparent 60%),
      radial-gradient(1px 1px at 30% 64%, rgba(52,245,162,.8), transparent 60%),
      radial-gradient(1.5px 1.5px at 52% 82%, rgba(232,244,255,.8), transparent 60%),
      radial-gradient(1px 1px at 92% 74%, rgba(34,211,238,.8), transparent 60%),
      radial-gradient(1px 1px at 6% 88%, rgba(232,244,255,.6), transparent 60%),
      radial-gradient(1.5px 1.5px at 44% 8%, rgba(232,244,255,.7), transparent 60%);}
  /* 扫描光带 */
  .scanband{position:fixed; left:0; right:0; top:-20%; height:18vh; z-index:1; pointer-events:none;
    background:linear-gradient(180deg, transparent, rgba(34,211,238,.07), transparent);
    animation:sweep 7s linear infinite; will-change:transform}
  @keyframes sweep{to{transform:translateY(720%)}}
  header,main{position:relative; z-index:2}
  header{padding:16px 18px 6px; max-width:760px; margin:0 auto; display:flex; align-items:center; gap:12px}
  .logo{flex:1; min-width:0}
  .logo .name{font-size:20px; font-weight:800; letter-spacing:.22em; color:#fff;
    text-shadow:0 0 12px rgba(34,211,238,.8), 0 0 34px rgba(34,211,238,.35); white-space:nowrap;
    overflow:hidden; text-overflow:ellipsis}
  .logo .sub{font-size:11px; letter-spacing:.42em; color:var(--cyan); margin-top:2px}
  main{max-width:760px; margin:0 auto; padding:14px 16px 34px; perspective:1100px}
  .muted{color:var(--muted); font-size:14px}
  .hidden{display:none !important}
  /* 全息玻璃卡片：分层悬浮 + 高光边缘 + HUD 角标 */
  .card,.session{position:relative; background:linear-gradient(160deg, rgba(34,211,238,.10), var(--panel) 42%, var(--panel2));
    border:1px solid var(--line); border-radius:16px; backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);
    box-shadow:0 24px 48px rgba(0,0,0,.55), 0 6px 18px rgba(0,0,0,.45),
               inset 0 1px 0 rgba(232,244,255,.22), inset 0 0 32px rgba(34,211,238,.05);
    transform-style:preserve-3d; will-change:transform}
  .card{padding:20px; margin-bottom:14px}
  .card::before,.session::before{content:""; position:absolute; top:-1px; left:-1px; width:18px; height:18px;
    border-top:2px solid var(--cyan); border-left:2px solid var(--cyan); border-top-left-radius:16px;
    filter:drop-shadow(0 0 6px rgba(34,211,238,.9))}
  .card::after,.session::after{content:""; position:absolute; bottom:-1px; right:-1px; width:18px; height:18px;
    border-bottom:2px solid var(--cyan); border-right:2px solid var(--cyan); border-bottom-right-radius:16px;
    filter:drop-shadow(0 0 6px rgba(34,211,238,.9))}
  h2,h3{letter-spacing:.08em}
  button{font:inherit; color:var(--text); background:rgba(34,211,238,.07);
    border:1px solid var(--line); border-radius:12px; padding:12px 16px; cursor:pointer;
    position:relative; overflow:hidden; transition:transform .12s ease, box-shadow .12s ease, background .12s ease}
  button:active{transform:translateY(1px) scale(.985); box-shadow:var(--glow); background:rgba(34,211,238,.16)}
  button.primary{background:linear-gradient(135deg, rgba(34,211,238,.32), rgba(52,245,162,.22));
    border-color:var(--cyan); color:#fff; font-weight:700; box-shadow:var(--glow);
    text-shadow:0 0 8px rgba(34,211,238,.9)}
  button.danger{color:var(--danger); border-color:rgba(255,93,115,.5)}
  button.small{padding:8px 12px; font-size:14px}
  /* 能量脉冲 */
  .pulse::after{content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
    background:radial-gradient(circle at 50% 50%, rgba(34,211,238,.55), transparent 65%);
    animation:pulse .45s ease-out forwards}
  @keyframes pulse{from{opacity:1; transform:scale(.4)} to{opacity:0; transform:scale(1.6)}}
  input[type=text],textarea,select{font:inherit; width:100%; padding:14px; color:var(--text);
    background:rgba(4,10,20,.75); border:1px solid var(--line); border-radius:12px; outline:none}
  input[type=text]:focus,textarea:focus,select:focus{border-color:var(--cyan); box-shadow:var(--glow)}
  select option{background:#0a1220}
  label{display:block; font-size:13px; letter-spacing:.14em; color:var(--muted); margin:14px 0 6px}
  .session{display:flex; align-items:center; gap:14px; padding:18px; margin-bottom:12px; cursor:pointer;
    transition:box-shadow .15s ease}
  .session:active{box-shadow:var(--glow), 0 24px 48px rgba(0,0,0,.55)}
  .dot{width:11px; height:11px; border-radius:50%; background:#33506b; flex:none}
  .dot.on{background:var(--green); box-shadow:0 0 10px var(--green), 0 0 22px rgba(52,245,162,.6);
    animation:breathe 2.2s ease-in-out infinite}
  @keyframes breathe{50%{box-shadow:0 0 4px var(--green), 0 0 10px rgba(52,245,162,.35)}}
  .session .info{flex:1; min-width:0; transform:translateZ(26px)}
  .session .name{font-weight:700; font-size:17px; letter-spacing:.04em;
    white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
  .session .arrow{color:var(--cyan); font-size:22px; text-shadow:0 0 10px rgba(34,211,238,.8); transform:translateZ(26px)}
  /* 终端区 */
  #term{position:relative; background:rgba(2,6,12,.92); color:#c9f7e3; border:1px solid var(--line);
    border-radius:16px; padding:16px; margin-bottom:14px; height:50vh; overflow-y:auto;
    font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; font-size:13.5px; line-height:1.55;
    white-space:pre-wrap; word-break:break-all;
    box-shadow:inset 0 0 60px rgba(34,211,238,.07), 0 24px 48px rgba(0,0,0,.55);
    text-shadow:0 0 6px rgba(52,245,162,.35)}
  .approve{display:flex; gap:12px; margin-bottom:12px}
  .approve button{flex:1; padding:18px; font-size:18px; font-weight:800; letter-spacing:.1em; border-radius:14px}
  .approve .yes{background:linear-gradient(135deg, rgba(52,245,162,.35), rgba(34,211,238,.25));
    border-color:var(--green); color:#eafff4;
    box-shadow:0 0 18px rgba(52,245,162,.45), 0 0 42px rgba(52,245,162,.18)}
  .approve .no{background:rgba(255,93,115,.08); border-color:rgba(255,93,115,.6); color:#ffd7dd}
  .keys{display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px}
  .keys button{flex:1 1 auto; min-width:60px; padding:13px 8px; font-size:15px}
  .sendrow{display:flex; gap:10px; align-items:flex-end}
  .sendrow textarea{flex:1; resize:none; min-height:52px}
  .sendrow button{padding:15px 22px}
  .row{display:flex; gap:8px; align-items:center}
  .checkbox{display:flex; align-items:center; gap:8px; font-size:14px; color:var(--muted)}
  .checkbox input{width:18px; height:18px; accent-color:var(--cyan)}
  .warn{background:rgba(245,158,11,.12); border:1px solid rgba(245,158,11,.65); color:#fcd9a0;
    border-radius:14px; padding:14px 16px; margin-bottom:14px; line-height:1.6}
  code{color:var(--cyan)}
  .fadein{animation:fadein .35s ease both}
  @keyframes fadein{from{opacity:0; transform:translateY(10px)} to{opacity:1; transform:none}}
  /* 启动自检 */
  #boot{position:fixed; inset:0; z-index:50; background:#02040a; display:flex;
    align-items:center; justify-content:center; transition:opacity .35s ease}
  #boot.done{opacity:0; pointer-events:none}
  .boot-box{width:min(86vw,420px); text-align:center; position:relative; padding:34px 26px;
    border:1px solid var(--line); border-radius:18px; background:rgba(8,16,30,.6);
    box-shadow:var(--glow), inset 0 0 44px rgba(34,211,238,.06)}
  .boot-box::before{content:""; position:absolute; top:-1px; left:-1px; width:26px; height:26px;
    border-top:2px solid var(--cyan); border-left:2px solid var(--cyan); border-top-left-radius:18px;
    filter:drop-shadow(0 0 8px rgba(34,211,238,1))}
  .boot-box::after{content:""; position:absolute; bottom:-1px; right:-1px; width:26px; height:26px;
    border-bottom:2px solid var(--cyan); border-right:2px solid var(--cyan); border-bottom-right-radius:18px;
    filter:drop-shadow(0 0 8px rgba(34,211,238,1))}
  .boot-logo{font-size:26px; font-weight:800; letter-spacing:.3em; color:#fff; margin-left:.3em;
    text-shadow:0 0 14px rgba(34,211,238,.95), 0 0 44px rgba(34,211,238,.4)}
  .boot-sub{font-size:11px; letter-spacing:.55em; color:var(--cyan); margin:6px 0 22px .55em}
  .boot-line{height:1px; background:linear-gradient(90deg, transparent, var(--cyan), transparent);
    box-shadow:0 0 12px rgba(34,211,238,.9); margin-bottom:18px;
    transform-origin:center; animation:linegrow .7s ease both}
  @keyframes linegrow{from{transform:scaleX(0)} to{transform:scaleX(1)}}
  .boot-checks{text-align:left; font-family:ui-monospace,Menlo,Consolas,monospace;
    font-size:13px; color:var(--muted); line-height:2; min-height:78px}
  .boot-checks .ok{color:var(--green); text-shadow:0 0 8px rgba(52,245,162,.8)}
  .boot-bar{height:3px; background:rgba(34,211,238,.15); border-radius:2px; margin-top:16px; overflow:hidden}
  .boot-bar i{display:block; height:100%; width:0; border-radius:2px;
    background:linear-gradient(90deg, var(--cyan), var(--green));
    box-shadow:0 0 12px rgba(34,211,238,.9); transition:width .3s ease}
  @media (prefers-reduced-motion: reduce){
    *,*::before,*::after{animation:none !important; transition:none !important}
  }
</style>
</head>
<body>
<div class="bg-grid" id="bgGrid"></div>
<div class="bg-stars" id="bgStars"></div>
<div class="scanband"></div>

<div id="boot">
  <div class="boot-box">
    <div class="boot-logo">ORION LINK</div>
    <div class="boot-sub">猎 户 链 路</div>
    <div class="boot-line"></div>
    <div class="boot-checks" id="bootChecks"></div>
    <div class="boot-bar"><i id="bootBar"></i></div>
  </div>
</div>

<header>
  <button id="backBtn" class="small hidden">← 返回</button>
  <div class="logo">
    <div class="name" id="title">ORION LINK</div>
    <div class="sub" id="subtitle">猎 户 链 路 · 终 端 链 接</div>
  </div>
  <button id="logoutBtn" class="small hidden">断开</button>
</header>
<main>
  <!-- 配对 -->
  <section id="pairView" class="hidden">
    <div class="card tilt">
      <h2 style="margin-top:0">建立链路</h2>
      <p class="muted">输入电脑上启动网关时打印的配对令牌。令牌只保存在这台手机的浏览器里。</p>
      <input type="text" id="tokenInput" placeholder="配对令牌" autocomplete="off" autocapitalize="off">
      <p id="pairError" class="muted" style="color:var(--danger)"></p>
      <button class="primary" id="pairBtn" style="width:100%; padding:16px; font-size:17px">连 接</button>
    </div>
  </section>

  <!-- 会话列表 -->
  <section id="listView" class="hidden">
    <div id="tmuxWarn" class="warn hidden">电脑上没有检测到 tmux，无法列出会话。请先在电脑上安装 tmux（macOS: <code>brew install tmux</code>；Ubuntu/Debian: <code>sudo apt install tmux</code>），然后刷新。</div>
    <div id="sessionList"></div>
    <p id="emptyHint" class="muted hidden">还没有会话，在下面新建一个，或者先在电脑终端里运行 <code>tmux new -s codex</code> 再启动你的 AI 工具。</p>
    <div class="card">
      <h3 style="margin-top:0">新建会话</h3>
      <label>会话名（字母、数字、-、_）</label>
      <input type="text" id="newName" placeholder="例如 codex" autocomplete="off" autocapitalize="off">
      <label>智能体</label>
      <select id="newPreset">
        <option value="codex">Codex</option>
        <option value="claude">Claude Code</option>
        <option value="gemini">Gemini CLI</option>
        <option value="opencode">OpenCode</option>
        <option value="shell">普通 Shell</option>
        <option value="custom">自定义命令…</option>
      </select>
      <input type="text" id="newCustom" class="hidden" placeholder="自定义命令，例如 codex --full-auto" style="margin-top:8px" autocomplete="off" autocapitalize="off">
      <p id="newError" class="muted" style="color:var(--danger)"></p>
      <button class="primary" id="newBtn" style="width:100%; padding:16px; margin-top:12px; font-size:16px">新建并打开</button>
    </div>
    <button id="refreshBtn" style="width:100%; padding:14px">刷新列表</button>
  </section>

  <!-- 会话详情 -->
  <section id="detailView" class="hidden">
    <div id="term"></div>
    <div class="approve">
      <button class="yes" id="yesBtn">✓ 同意</button>
      <button class="no" id="noBtn">✕ 拒绝</button>
    </div>
    <div class="keys">
      <button data-key="Enter">回车</button>
      <button data-key="C-c">Ctrl+C</button>
      <button data-key="Escape">Esc</button>
      <button data-key="Tab">Tab</button>
      <button data-key="Up">↑</button>
      <button data-key="Down">↓</button>
      <button data-key="Left">←</button>
      <button data-key="Right">→</button>
    </div>
    <div class="sendrow">
      <textarea id="inputBox" rows="2" placeholder="输入要发给 AI 的话…"></textarea>
      <button class="primary" id="sendBtn">发送</button>
    </div>
    <div class="row" style="margin-top:14px">
      <label class="checkbox" style="margin:0; flex:1"><input type="checkbox" id="autoScroll" checked> 自动滚动到底部</label>
      <button class="danger small" id="killBtn">结束会话</button>
    </div>
    <p id="detailError" class="muted" style="color:var(--danger)"></p>
  </section>
</main>
<script>
(function(){
  "use strict";
  // 安卓 App 通过 ?token= 传入令牌：存入 localStorage 后立刻从地址栏抹掉。
  try {
    var urlToken = new URLSearchParams(location.search).get("token");
    if (urlToken) {
      localStorage.setItem("ora_token", urlToken);
      history.replaceState(null, "", location.pathname);
    }
  } catch (e) {}
  var token = localStorage.getItem("ora_token") || "";
  var currentSession = null;
  var pollTimer = null;
  var lastOutput = null;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function $(id){ return document.getElementById(id); }
  function show(view){
    ["pairView","listView","detailView"].forEach(function(v){
      var el = $(v), on = v === view;
      el.classList.toggle("hidden", !on);
      if (on && !reduced) { el.classList.remove("fadein"); void el.offsetWidth; el.classList.add("fadein"); }
    });
    $("backBtn").classList.toggle("hidden", view !== "detailView");
    $("logoutBtn").classList.toggle("hidden", view === "pairView");
    $("title").textContent = view === "detailView" && currentSession ? currentSession : "ORION LINK";
    $("subtitle").textContent = view === "detailView" ? "会 话 已 链 接" : "猎 户 链 路 · 终 端 链 接";
  }
  function api(path, options){
    options = options || {};
    options.headers = Object.assign({"X-Token": token, "Content-Type": "application/json"},
                                  options.headers || {});
    return fetch(path, options).then(function(r){
      if (r.status === 401) { throw {unauthorized:true}; }
      return r.json().then(function(data){
        if (!r.ok) throw {message: (data && data.error) || ("HTTP " + r.status)};
        return data;
      });
    });
  }
  function onUnauthorized(){
    stopPolling();
    token = ""; localStorage.removeItem("ora_token");
    show("pairView");
    $("pairError").textContent = "令牌不对，请核对电脑上打印的令牌。";
  }

  // ---- 3D 倾斜（裸眼纵深）----
  function attachTilt(el){
    if (reduced || el._tilt) return;
    el._tilt = true;
    var raf = null;
    function move(ev){
      var r = el.getBoundingClientRect();
      var px = ((ev.clientX - r.left) / r.width - .5) * 2;
      var py = ((ev.clientY - r.top) / r.height - .5) * 2;
      if (raf) cancelAnimationFrame(raf);
      raf = requestAnimationFrame(function(){
        el.style.transition = "transform .08s ease-out";
        el.style.transform = "rotateX(" + (-py * 5).toFixed(2) + "deg) rotateY(" +
                             (px * 6).toFixed(2) + "deg) translateZ(6px)";
      });
    }
    function reset(){
      if (raf) cancelAnimationFrame(raf);
      el.style.transition = "transform .45s cubic-bezier(.2,1.6,.4,1)";
      el.style.transform = "";
    }
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerdown", move);
    el.addEventListener("pointerup", reset);
    el.addEventListener("pointerleave", reset);
    el.addEventListener("pointercancel", reset);
  }
  // 背景视差
  if (!reduced) {
    var ticking = false;
    window.addEventListener("pointermove", function(ev){
      if (ticking) return; ticking = true;
      requestAnimationFrame(function(){
        var x = ev.clientX / window.innerWidth - .5;
        var y = ev.clientY / window.innerHeight - .5;
        $("bgStars").style.transform = "translate(" + (x * -18) + "px," + (y * -18) + "px)";
        $("bgGrid").style.transform = "translate(" + (x * -8) + "px," + (y * -8) + "px)";
        ticking = false;
      });
    }, {passive:true});
  }
  // 按钮能量脉冲
  document.addEventListener("pointerdown", function(ev){
    var btn = ev.target.closest ? ev.target.closest("button") : null;
    if (!btn || reduced) return;
    btn.classList.remove("pulse"); void btn.offsetWidth; btn.classList.add("pulse");
    setTimeout(function(){ btn.classList.remove("pulse"); }, 500);
  });

  // ---- 配对 ----
  $("pairBtn").addEventListener("click", function(){
    token = $("tokenInput").value.trim();
    if (!token) { $("pairError").textContent = "请输入令牌。"; return; }
    $("pairError").textContent = "";
    api("/api/health").then(function(){
      localStorage.setItem("ora_token", token);
      loadSessions();
    }).catch(function(e){
      if (e.unauthorized) onUnauthorized();
      else $("pairError").textContent = "连接失败：" + (e.message || e);
    });
  });
  $("tokenInput").addEventListener("keydown", function(ev){
    if (ev.key === "Enter") $("pairBtn").click();
  });
  $("logoutBtn").addEventListener("click", function(){
    stopPolling();
    token = ""; localStorage.removeItem("ora_token");
    currentSession = null;
    show("pairView");
  });

  // ---- 会话列表 ----
  function loadSessions(){
    api("/api/sessions").then(function(data){
      show("listView");
      $("tmuxWarn").classList.toggle("hidden", !!data.tmux);
      var list = $("sessionList");
      list.innerHTML = "";
      $("emptyHint").classList.toggle("hidden", data.sessions.length > 0 || !data.tmux);
      data.sessions.forEach(function(s){
        var div = document.createElement("div");
        div.className = "session";
        var dot = document.createElement("div");
        dot.className = "dot" + (s.attached ? " on" : "");
        var info = document.createElement("div");
        info.className = "info";
        var name = document.createElement("div");
        name.className = "name"; name.textContent = s.name;
        var meta = document.createElement("div");
        meta.className = "muted";
        meta.textContent = s.windows + " 个窗口" + (s.attached ? " · 电脑上正打开着" : " · 后台运行");
        info.appendChild(name); info.appendChild(meta);
        var arrow = document.createElement("div");
        arrow.className = "arrow"; arrow.textContent = "›";
        div.appendChild(dot); div.appendChild(info); div.appendChild(arrow);
        div.addEventListener("click", function(){ openSession(s.name); });
        list.appendChild(div);
        attachTilt(div);
      });
    }).catch(function(e){
      if (e.unauthorized) onUnauthorized();
    });
  }
  $("refreshBtn").addEventListener("click", loadSessions);

  $("newPreset").addEventListener("change", function(){
    $("newCustom").classList.toggle("hidden", this.value !== "custom");
  });
  $("newBtn").addEventListener("click", function(){
    var name = $("newName").value.trim();
    var preset = $("newPreset").value;
    var body = {name: name};
    if (preset === "custom") body.command = $("newCustom").value.trim();
    else body.preset = preset;
    $("newError").textContent = "";
    api("/api/new", {method:"POST", body: JSON.stringify(body)}).then(function(){
      openSession(name);
    }).catch(function(e){
      if (e.unauthorized) onUnauthorized();
      else $("newError").textContent = e.message || "新建失败";
    });
  });

  // ---- 会话详情 ----
  function openSession(name){
    currentSession = name;
    lastOutput = null;
    $("term").textContent = "链路同步中…";
    $("detailError").textContent = "";
    show("detailView");
    pollOnce();
    stopPolling();
    pollTimer = setInterval(pollOnce, 1000);
  }
  function stopPolling(){
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  }
  function pollOnce(){
    if (!currentSession) return;
    api("/api/capture?session=" + encodeURIComponent(currentSession))
      .then(function(data){
        if (data.output !== lastOutput) {
          lastOutput = data.output;
          var term = $("term");
          term.textContent = data.output || "（暂无输出）";
          if ($("autoScroll").checked) term.scrollTop = term.scrollHeight;
        }
        $("detailError").textContent = "";
      }).catch(function(e){
        if (e.unauthorized) onUnauthorized();
        else $("detailError").textContent = e.message || "读取输出失败，会话可能已结束。";
      });
  }
  $("backBtn").addEventListener("click", function(){
    stopPolling();
    currentSession = null;
    loadSessions();
  });

  function sendBody(path, body){
    return api(path, {method:"POST", body: JSON.stringify(body)})
      .then(function(){ setTimeout(pollOnce, 150); })
      .catch(function(e){
        if (e.unauthorized) onUnauthorized();
        else $("detailError").textContent = e.message || "发送失败";
      });
  }
  $("sendBtn").addEventListener("click", function(){
    var text = $("inputBox").value;
    if (!text.trim()) return;
    sendBody("/api/send", {session: currentSession, text: text, enter: true})
      .then(function(){ $("inputBox").value = ""; });
  });
  $("yesBtn").addEventListener("click", function(){
    sendBody("/api/send", {session: currentSession, text: "y", enter: true});
  });
  $("noBtn").addEventListener("click", function(){
    sendBody("/api/send", {session: currentSession, text: "n", enter: true});
  });
  Array.prototype.forEach.call(document.querySelectorAll(".keys button"), function(btn){
    btn.addEventListener("click", function(){
      sendBody("/api/key", {session: currentSession, key: btn.getAttribute("data-key")});
    });
  });
  $("killBtn").addEventListener("click", function(){
    if (!confirm("确定结束会话「" + currentSession + "」？里面运行的程序会被终止。")) return;
    api("/api/kill", {method:"POST", body: JSON.stringify({session: currentSession})})
      .then(function(){
        stopPolling(); currentSession = null; loadSessions();
      }).catch(function(e){
        if (e.unauthorized) onUnauthorized();
        else $("detailError").textContent = e.message || "结束失败";
      });
  });

  // ---- 启动自检（1.2 秒内完成）----
  function boot(){
    var checks = ["终端链路", "会话通道", "指令回路"];
    var box = $("bootChecks"), bar = $("bootBar");
    if (reduced) {
      $("boot").classList.add("done");
      start();
      return;
    }
    checks.forEach(function(label, i){
      setTimeout(function(){
        var div = document.createElement("div");
        div.innerHTML = "&gt; " + label + " …… <span class='ok'>OK</span>";
        box.appendChild(div);
        bar.style.width = ((i + 1) / checks.length * 100) + "%";
      }, 220 * (i + 1));
    });
    setTimeout(function(){
      $("boot").classList.add("done");
      start();
      setTimeout(function(){ $("boot").remove(); }, 450);
    }, 1150);
  }
  function start(){
    attachTilt(document.querySelector("#pairView .card"));
    if (token) loadSessions(); else show("pairView");
  }
  boot();
})();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = f"OrionLink/{VERSION}"
    token = ""  # 由 main() 注入

    # ---------- 工具 ----------
    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return None

    def authorized(self, query):
        provided = (
            self.headers.get("X-Token")
            or (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
            or (query.get("token") or [None])[0]
            or ""
        )
        return bool(provided) and secrets.compare_digest(provided, self.token)

    def require_auth(self, query):
        if self.authorized(query):
            return True
        self.send_json({"error": "unauthorized: 需要配对令牌"}, status=401)
        return False

    def valid_session(self, name):
        return isinstance(name, str) and bool(SESSION_NAME_RE.match(name))

    # ---------- 路由 ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        path, query = parsed.path, parse_qs(parsed.query)

        if path == "/":
            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if not path.startswith("/api/"):
            self.send_json({"error": "not found"}, status=404)
            return
        if not self.require_auth(query):
            return

        if path == "/api/health":
            self.send_json({"ok": True, "version": VERSION, "tmux": bool(TMUX)})
        elif path == "/api/sessions":
            self.send_json({
                "tmux": bool(TMUX),
                "sessions": list_sessions() if TMUX else [],
            })
        elif path == "/api/capture":
            session = (query.get("session") or [""])[0]
            if not self.valid_session(session):
                self.send_json({"error": "会话名不合法"}, status=400)
                return
            if not TMUX:
                self.send_json({"error": "电脑上没有安装 tmux"}, status=503)
                return
            try:
                lines = max(10, min(2000, int((query.get("lines") or ["300"])[0])))
            except ValueError:
                lines = 300
            output, err = capture_pane(session, lines)
            if err:
                self.send_json({"error": err}, status=404)
            else:
                self.send_json({"session": session, "output": output})
        elif path == "/api/stream":
            self.handle_stream(query)
        else:
            self.send_json({"error": "not found"}, status=404)

    def handle_stream(self, query):
        """SSE：每秒推送一次输出（有变化才发）。令牌走 ?token= 查询参数。"""
        session = (query.get("session") or [""])[0]
        if not self.valid_session(session):
            self.send_json({"error": "会话名不合法"}, status=400)
            return
        if not TMUX:
            self.send_json({"error": "电脑上没有安装 tmux"}, status=503)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        last = None
        try:
            while True:
                output, err = capture_pane(session)
                if err:
                    payload = json.dumps({"error": err}, ensure_ascii=False)
                    self.wfile.write(f"event: error\ndata: {payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    return
                if output != last:
                    last = output
                    payload = json.dumps(
                        {"session": session, "output": output}, ensure_ascii=False)
                    self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                time.sleep(1)
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_POST(self):
        parsed = urlparse(self.path)
        path, query = parsed.path, parse_qs(parsed.query)
        if not path.startswith("/api/"):
            self.send_json({"error": "not found"}, status=404)
            return
        if not self.require_auth(query):
            return
        body = self.read_json_body()
        if body is None:
            self.send_json({"error": "请求体不是合法 JSON"}, status=400)
            return
        if not TMUX:
            self.send_json({"error": "电脑上没有安装 tmux"}, status=503)
            return

        if path == "/api/send":
            session, text = body.get("session"), body.get("text", "")
            if not self.valid_session(session):
                self.send_json({"error": "会话名不合法"}, status=400)
                return
            if not isinstance(text, str) or len(text) > 10000:
                self.send_json({"error": "文本不合法或过长"}, status=400)
                return
            err = send_text(session, text, enter=bool(body.get("enter", True)))
            self.respond(err)
        elif path == "/api/key":
            session, key = body.get("session"), body.get("key")
            if not self.valid_session(session):
                self.send_json({"error": "会话名不合法"}, status=400)
                return
            if key not in ALLOWED_KEYS:
                self.send_json({"error": f"不支持的按键: {key}"}, status=400)
                return
            self.respond(send_key(session, key))
        elif path == "/api/new":
            name = body.get("name")
            if not self.valid_session(name):
                self.send_json({"error": "会话名只能包含字母、数字、-、_，长度 1-64"}, status=400)
                return
            if "command" in body and body["command"] is not None:
                command = body["command"]
                if not isinstance(command, str) or len(command) > 500:
                    self.send_json({"error": "命令不合法或过长"}, status=400)
                    return
            else:
                preset = body.get("preset", "shell")
                if preset not in COMMAND_PRESETS:
                    self.send_json({"error": f"未知预设: {preset}"}, status=400)
                    return
                command = COMMAND_PRESETS[preset]
            self.respond(new_session(name, command), ok={"ok": True, "session": name})
        elif path == "/api/kill":
            session = body.get("session")
            if not self.valid_session(session):
                self.send_json({"error": "会话名不合法"}, status=400)
                return
            self.respond(kill_session(session))
        else:
            self.send_json({"error": "not found"}, status=404)

    def respond(self, err, ok=None):
        if err:
            self.send_json({"error": err}, status=400)
        else:
            self.send_json(ok or {"ok": True})


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="ORION LINK 网关：用手机跟进和指挥 tmux 里的 AI 编程会话")
    parser.add_argument("--host", default="127.0.0.1",
                        help="监听地址（默认 127.0.0.1，仅本机；远程访问请用 Tailscale）")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    parser.add_argument("--token", default=None,
                        help="配对令牌（默认随机生成并在启动时打印）")
    args = parser.parse_args(argv)

    sys.stdout.reconfigure(line_buffering=True)
    Handler.token = args.token or secrets.token_urlsafe(12)
    server = ThreadingHTTPServer((args.host, args.port), Handler)

    print("=" * 56)
    print(f"  ORION LINK 猎户链路 v{VERSION}")
    print(f"  地址:     http://{args.host}:{args.port}/")
    print(f"  配对令牌: {Handler.token}")
    print(f"  tmux:     {TMUX or '未检测到！请先安装 tmux'}")
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("  警告: 你正在对非本机地址开放。务必确保令牌不外泄，")
        print("        远程访问推荐用 Tailscale，不要直接暴露到公网。")
    print("  按 Ctrl+C 停止。")
    print("=" * 56)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
