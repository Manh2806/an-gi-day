package vn.angiday.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup.LayoutParams;
import android.view.animation.DecelerateInterpolator;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.IOException;

public class MainActivity extends Activity {
    // Virtual host: its requests are answered from the APK's assets, never the network.
    private static final String HOST = "angiday.invalid";
    private static final int MATCH = LayoutParams.MATCH_PARENT;

    private UiUpdater ui;
    private LinearLayout panel;
    private WebView maps;
    private Uri mapsUrl;
    private boolean clearHistory;
    private boolean mapsOpen;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ui = new UiUpdater(this);
        // Independent of the page, so a faulty page can still be replaced on the next start.
        new Thread(ui::check).start();
        WebView web = newWebView();
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (!HOST.equals(u.getHost())) return null;
                String name = String.valueOf(u.getLastPathSegment());
                if (name.equals("index.html")) return reply("text/html", ui.page());
                if (name.equals("ui-update"))
                    return reply("application/json", ("{\"status\":\"" + ui.check() + "\"}").getBytes());
                String type = name.endsWith(".json") ? "application/json" : "image/png";
                try {
                    return new WebResourceResponse(type, "utf-8", getAssets().open(name));
                } catch (IOException e) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null,
                            new ByteArrayInputStream(new byte[0]));
                }
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (HOST.equals(u.getHost())) return false;
                if (!"https".equals(u.getScheme())) return true;
                // the embedded TikTok player navigates inside its own frame
                if (!r.isForMainFrame()) return false;
                if (isMaps(u)) showMaps(u); else open(u, null);
                return true;
            }
        });

        maps = newWebView();
        maps.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String scheme = u.getScheme();
                if ("tel".equals(scheme)) {
                    if (r.hasGesture()) start(new Intent(Intent.ACTION_DIAL, u));
                    return true;
                }
                if ("intent".equals(scheme)) {
                    // Google Maps tries to jump to its app by itself; only follow an actual tap.
                    if (r.hasGesture()) open(mapsUrl, "com.google.android.apps.maps");
                    return true;
                }
                if (!"https".equals(scheme)) return true;
                if (!r.isForMainFrame() || isGoogle(u)) return false;
                open(u, null);
                return true;
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                if (clearHistory) {
                    clearHistory = false;
                    v.clearHistory();
                }
            }
        });

        LinearLayout bar = new LinearLayout(this);
        bar.setBackgroundColor(Color.rgb(20, 58, 122));
        bar.addView(barButton("Đóng", v -> hideMaps()), new LinearLayout.LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        bar.addView(barButton("Mở app Google Maps", v -> open(mapsUrl, "com.google.android.apps.maps")),
                new LinearLayout.LayoutParams(0, LayoutParams.WRAP_CONTENT, 2));
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackgroundColor(Color.WHITE);
        panel.setClickable(true);
        panel.setVisibility(View.GONE);
        panel.addView(bar, new LinearLayout.LayoutParams(MATCH, LayoutParams.WRAP_CONTENT));
        panel.addView(maps, new LinearLayout.LayoutParams(MATCH, 0, 1));

        FrameLayout root = new FrameLayout(this);
        root.addView(web, new FrameLayout.LayoutParams(MATCH, MATCH));
        root.addView(panel, new FrameLayout.LayoutParams(MATCH, MATCH, Gravity.END));
        root.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            if (r - l != or - ol) v.post(() -> sizePanel(v.getWidth()));
        });
        setContentView(root);
        web.loadUrl("https://" + HOST + "/index.html");
    }

    /** Right half when unfolded (same 600dp breakpoint as the web layout), full width otherwise. */
    private void sizePanel(int width) {
        boolean wide = width / getResources().getDisplayMetrics().density >= 600;
        LayoutParams p = panel.getLayoutParams();
        p.width = wide ? width / 2 : MATCH;
        panel.setLayoutParams(p);
    }

    private static WebResourceResponse reply(String type, byte[] body) {
        return new WebResourceResponse(type, "utf-8", new ByteArrayInputStream(body));
    }

    private WebView newWebView() {
        WebView w = new WebView(this);
        w.getSettings().setJavaScriptEnabled(true);
        w.getSettings().setDomStorageEnabled(true);
        return w;
    }

    private Button barButton(String text, View.OnClickListener onClick) {
        Button b = new Button(this, null, android.R.attr.borderlessButtonStyle);
        b.setText(text);
        b.setAllCaps(false);
        b.setTextColor(Color.WHITE);
        b.setOnClickListener(onClick);
        return b;
    }

    private static boolean isGoogle(Uri u) {
        String h = String.valueOf(u.getHost());
        return h.equals("google.com") || h.endsWith(".google.com")
                || h.equals("google.com.vn") || h.endsWith(".google.com.vn");
    }

    private static boolean isMaps(Uri u) {
        return "www.google.com".equals(u.getHost()) && String.valueOf(u.getPath()).startsWith("/maps");
    }

    private void showMaps(Uri u) {
        mapsUrl = u;
        clearHistory = true;
        maps.loadUrl(u.toString());
        if (!mapsOpen) {
            mapsOpen = true;
            if (panel.getVisibility() != View.VISIBLE) panel.setTranslationX(getResources().getDisplayMetrics().widthPixels);
            panel.setVisibility(View.VISIBLE);
            panel.animate().translationX(0).setDuration(300).setInterpolator(new DecelerateInterpolator(2));
        }
    }

    private void hideMaps() {
        mapsOpen = false;
        panel.animate().translationX(panel.getWidth()).setDuration(220).withEndAction(() -> {
            if (mapsOpen) return;
            panel.setVisibility(View.GONE);
            maps.loadUrl("about:blank");
        });
    }

    @Override
    public void onBackPressed() {
        if (!mapsOpen) super.onBackPressed();
        else if (maps.canGoBack()) maps.goBack();
        else hideMaps();
    }

    private void open(Uri u, String app) {
        Intent i = new Intent(Intent.ACTION_VIEW, u);
        if (app != null) {
            try {
                startActivity(new Intent(i).setPackage(app));
                return;
            } catch (ActivityNotFoundException e) {
                // not installed: fall through to any handler
            }
        }
        start(i);
    }

    private void start(Intent i) {
        try {
            startActivity(i);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "Không có ứng dụng để mở link", Toast.LENGTH_SHORT).show();
        }
    }
}
