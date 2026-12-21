package cn.orionlink.app;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.http.SslError;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.SslErrorHandler;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.net.URLEncoder;

/**
 * ORION LINK 安卓壳：全屏 WebView 加载电脑上网关的科幻界面。
 * 首次启动填写服务器地址 + 配对令牌，存 SharedPreferences，之后自动连接。
 * 令牌通过 ?token= 传给网页，网页存入 localStorage 后自动抹掉地址栏参数。
 */
public class MainActivity extends Activity {

    private static final int BG = Color.parseColor("#04070D");
    private static final int PANEL = Color.parseColor("#0A1420");
    private static final int CYAN = Color.parseColor("#22D3EE");
    private static final int GREEN = Color.parseColor("#34F5A2");
    private static final int TEXT = Color.parseColor("#E6F6FF");
    private static final int MUTED = Color.parseColor("#7FA6BC");
    private static final int DANGER = Color.parseColor("#FF5C7A");

    private SharedPreferences prefs;
    private WebView webView;
    private FrameLayout root;
    private LinearLayout loadingView;
    private boolean pageLoadedOnce = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        prefs = getSharedPreferences("orion", MODE_PRIVATE);

        root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        setContentView(root);

        String server = prefs.getString("server", "");
        String token = prefs.getString("token", "");
        if (server.isEmpty() || token.isEmpty()) {
            showSetup(server, token, null);
        } else {
            connect(server, token);
        }
    }

    // ---------- 连接 / WebView ----------

    private void connect(String server, String token) {
        root.removeAllViews();
        pageLoadedOnce = false;

        webView = new WebView(this);
        webView.setBackgroundColor(BG);
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        root.addView(webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // 加载层
        loadingView = new LinearLayout(this);
        loadingView.setOrientation(LinearLayout.VERTICAL);
        loadingView.setGravity(Gravity.CENTER);
        loadingView.setBackgroundColor(BG);
        TextView lt = label("ORION LINK", 26, CYAN, true);
        lt.setGravity(Gravity.CENTER);
        TextView ls = label("正 在 建 立 链 路 …", 14, MUTED, false);
        ls.setGravity(Gravity.CENTER);
        ls.setPadding(0, dp(8), 0, dp(22));
        ProgressBar bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setIndeterminate(true);
        bar.getIndeterminateDrawable().setTint(CYAN);
        LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(dp(220), dp(4));
        loadingView.addView(lt);
        loadingView.addView(ls);
        loadingView.addView(bar, barLp);
        root.addView(loadingView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // 右下角小齿轮：改服务器
        Button gear = new Button(this);
        gear.setText("⚙");
        gear.setTextColor(CYAN);
        gear.setTextSize(17);
        gear.setBackground(panelBg(0x660A1420, CYAN, 999));
        gear.setPadding(0, 0, 0, dp(2));
        FrameLayout.LayoutParams gearLp = new FrameLayout.LayoutParams(dp(46), dp(46));
        gearLp.gravity = Gravity.BOTTOM | Gravity.END;
        gearLp.setMargins(0, 0, dp(14), dp(86));
        gear.setAlpha(0.75f);
        gear.setOnClickListener(v -> showSetup(
                prefs.getString("server", ""), prefs.getString("token", ""), null));
        root.addView(gear, gearLp);

        webView.setWebChromeClient(new WebChromeClient());
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                pageLoadedOnce = true;
                if (loadingView != null) loadingView.setVisibility(View.GONE);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) {
                    showError(server, token,
                            "连不上电脑上的网关（" + err.getDescription() + "）。\n"
                                    + "请确认：电脑已启动 ORION LINK、手机和电脑在同一 Wi-Fi 或都开了 Tailscale、地址和端口没填错。");
                }
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                showError(server, token, "服务器证书有问题，已停止连接。局域网/Tailscale 请用 http 地址。");
            }
        });

        String url = server + "/?token=" + URLEncoder.encode(token);
        webView.loadUrl(url);
    }

    // ---------- 设置 / 错误界面（原生科幻风） ----------

    private void showSetup(String server, String token, String error) {
        root.removeAllViews();
        if (webView != null) { webView.destroy(); webView = null; }

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPadding(dp(26), dp(64), dp(26), dp(32));
        scroll.addView(col);

        TextView title = label("ORION LINK", 32, CYAN, true);
        title.setGravity(Gravity.CENTER);
        TextView sub = label("猎 户 链 路 · 终 端 链 接", 14, MUTED, false);
        sub.setGravity(Gravity.CENTER);
        sub.setPadding(0, dp(6), 0, dp(6));
        View line = new View(this);
        line.setBackgroundColor(CYAN);
        LinearLayout.LayoutParams lineLp = new LinearLayout.LayoutParams(dp(150), dp(2));
        lineLp.gravity = Gravity.CENTER_HORIZONTAL;
        lineLp.setMargins(0, dp(10), 0, dp(30));
        col.addView(title);
        col.addView(sub);
        col.addView(line, lineLp);

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(20), dp(20), dp(20), dp(20));
        card.setBackground(panelBg(PANEL, CYAN, dp(16)));
        col.addView(card);

        card.addView(label("服务器地址", 14, MUTED, false));
        EditText serverInput = input("例如 http://100.64.0.2:8765", server);
        serverInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        card.addView(serverInput, fieldLp());

        TextView tokenLabel = label("配对令牌", 14, MUTED, false);
        tokenLabel.setPadding(0, dp(16), 0, 0);
        card.addView(tokenLabel);
        EditText tokenInput = input("电脑启动网关时打印的令牌", token);
        card.addView(tokenInput, fieldLp());

        if (error != null) {
            TextView err = label(error, 14, DANGER, false);
            err.setPadding(0, dp(14), 0, 0);
            card.addView(err);
        }

        Button connectBtn = new Button(this);
        connectBtn.setText("建 立 链 路");
        connectBtn.setTextSize(18);
        connectBtn.setTextColor(Color.parseColor("#02141C"));
        connectBtn.setTypeface(Typeface.DEFAULT_BOLD);
        connectBtn.setBackground(panelBg(CYAN, GREEN, dp(12)));
        LinearLayout.LayoutParams btnLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(56));
        btnLp.setMargins(0, dp(24), 0, 0);
        card.addView(connectBtn, btnLp);

        TextView hint = label("地址填电脑的局域网 IP 或 Tailscale IP，端口默认 8765。\n"
                + "令牌只保存在这台手机里。令牌等于终端完全控制权，不要给任何人。",
                13, MUTED, false);
        hint.setPadding(dp(4), dp(18), dp(4), 0);
        hint.setLineSpacing(dp(4), 1f);
        col.addView(hint);

        connectBtn.setOnClickListener(v -> {
            String sv = normalizeServer(serverInput.getText().toString());
            String tk = tokenInput.getText().toString().trim();
            if (sv.isEmpty()) {
                Toast.makeText(this, "请填写服务器地址", Toast.LENGTH_SHORT).show();
                return;
            }
            if (tk.isEmpty()) {
                Toast.makeText(this, "请填写配对令牌", Toast.LENGTH_SHORT).show();
                return;
            }
            prefs.edit().putString("server", sv).putString("token", tk).apply();
            connect(sv, tk);
        });

        root.addView(scroll, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    private void showError(String server, String token, String message) {
        root.removeAllViews();
        if (webView != null) { webView.destroy(); webView = null; }

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER);
        col.setPadding(dp(30), dp(30), dp(30), dp(30));
        col.setBackgroundColor(BG);

        TextView title = label("链 路 中 断", 26, DANGER, true);
        title.setGravity(Gravity.CENTER);
        TextView msg = label(message, 15, TEXT, false);
        msg.setGravity(Gravity.CENTER);
        msg.setPadding(0, dp(18), 0, dp(8));
        msg.setLineSpacing(dp(5), 1f);
        TextView addr = label(server, 14, MUTED, false);
        addr.setGravity(Gravity.CENTER);
        addr.setPadding(0, 0, 0, dp(30));

        Button retry = bigButton("重 新 连 接", CYAN, Color.parseColor("#02141C"));
        retry.setOnClickListener(v -> connect(server, token));
        Button edit = bigButton("修 改 服 务 器", PANEL, CYAN);
        edit.setOnClickListener(v -> showSetup(server, token, null));

        col.addView(title);
        col.addView(msg);
        col.addView(addr);
        col.addView(retry, btnBlockLp());
        col.addView(edit, btnBlockLp());
        root.addView(col, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    // ---------- 小工具 ----------

    private String normalizeServer(String raw) {
        String s = raw.trim();
        if (s.isEmpty()) return "";
        if (!s.startsWith("http://") && !s.startsWith("https://")) s = "http://" + s;
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    private TextView label(String text, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        return t;
    }

    private EditText input(String hint, String value) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setText(value == null ? "" : value);
        e.setTextColor(TEXT);
        e.setHintTextColor(MUTED);
        e.setTextSize(16);
        e.setSingleLine(true);
        e.setPadding(dp(14), dp(13), dp(14), dp(13));
        e.setBackground(panelBg(Color.parseColor("#06101C"), Color.parseColor("#1D4E63"), dp(10)));
        return e;
    }

    private Button bigButton(String text, int bg, int fg) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextSize(17);
        b.setTextColor(fg);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(panelBg(bg, CYAN, dp(12)));
        return b;
    }

    private LinearLayout.LayoutParams fieldLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(8), 0, 0);
        return lp;
    }

    private LinearLayout.LayoutParams btnBlockLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(54));
        lp.setMargins(0, dp(8), 0, dp(8));
        return lp;
    }

    private GradientDrawable panelBg(int fill, int stroke, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(radius);
        d.setStroke(dp(1), stroke);
        return d;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) webView.destroy();
        super.onDestroy();
    }
}
