# ORION LINK 安卓 App

原生壳 + 全屏 WebView，加载电脑上 ORION LINK 网关的科幻界面。包名 `cn.orionlink.app`，版本 1.0.0，最低安卓 8.0（API 26）。

## 安装（侧载）

1. 把 `orion-link.apk` 传到手机，点开安装。系统若提示「禁止安装未知应用」，按提示允许当前应用安装。
2. Play 保护机制可能弹警告（自签名、非商店应用，和 Sharkode 那种一样）：点「更多详情 → 仍然安装」。
3. 首次打开填两样：**服务器地址**（电脑局域网 IP 或 Tailscale IP，如 `http://100.64.0.2:8765`）和**配对令牌**（电脑启动网关时打印的那串），点「建立链路」。
4. 之后打开 App 自动连接。换电脑/换令牌：点右下角小齿轮 ⚙ 修改。连不上会显示错误页，可重试或改地址。

前提：电脑已启动网关（双击 start 脚本或 `python3 server.py --host 0.0.0.0`），手机和电脑在同一 Wi-Fi，或两边都开了 Tailscale。

## 安全

- 令牌只保存在手机 App 私有存储里，通过 `?token=` 传给网页后网页立刻抹掉地址栏参数并存入 localStorage。
- 令牌等于终端完全控制权：只走自家 Wi-Fi / Tailscale，**不要把网关端口映射到公网**，令牌不要给任何人。
- 本 APK 为自签名构建（keystore 在本目录，密码 `orionlink`，仅供自己侧载和重打包，不要用于公开发布）。

## 从源码构建

需要 JDK 17 + Android SDK（platform 34、build-tools 34.0.0），无 Gradle：

```bash
JAVA_HOME=/path/to/jdk ANDROID_SDK_ROOT=/path/to/sdk ./build.sh
```

产物 `orion-link.apk`（约 85KB，v2+v3 签名）。
