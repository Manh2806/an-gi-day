package vn.angiday.app;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.GeolocationPermissions;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.IOException;

public class MainActivity extends Activity {
    // Virtual host: its requests are answered from the APK's assets, never the network.
    private static final String HOST = "angiday.invalid";

    private UiUpdater ui;
    private WebView web;
    private GeolocationPermissions.Callback asking;
    private String askingOrigin;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ui = new UiUpdater(this);
        // Independent of the page, so a faulty page can still be replaced on the next start.
        new Thread(ui::check).start();
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        // "Gần tôi": the page asks for the location, Android asks the person the first time.
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback callback) {
                if (!HOST.equals(Uri.parse(origin).getHost())) {
                    callback.invoke(origin, false, false); // never for the embedded video and map frames
                } else if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                    callback.invoke(origin, true, false);
                } else {
                    asking = callback;
                    askingOrigin = origin;
                    requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION}, 1);
                }
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (!HOST.equals(u.getHost())) return null;
                String name = String.valueOf(u.getLastPathSegment());
                if (name.equals("index.html")) return reply("text/html", ui.page());
                if (name.equals("ui-update"))
                    return reply("application/json", ("{\"status\":\"" + ui.check() + "\",\"app\":" + ui.appVersion() + "}").getBytes());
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
                open(u, "maps.google.com".equals(u.getHost()) ? "com.google.android.apps.maps" : null);
                return true;
            }
        });

        setContentView(web);
        web.loadUrl("https://" + HOST + "/index.html");
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        if (asking == null) return;
        boolean granted = false;
        for (int r : results) granted |= r == PackageManager.PERMISSION_GRANTED; // "approximate only" is enough
        asking.invoke(askingOrigin, granted, false);
        asking = null;
    }

    // The page puts its filter sheet and random draw in the history: Back closes them first.
    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    private static WebResourceResponse reply(String type, byte[] body) {
        return new WebResourceResponse(type, "utf-8", new ByteArrayInputStream(body));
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
