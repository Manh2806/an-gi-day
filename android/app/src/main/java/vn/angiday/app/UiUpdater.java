package vn.angiday.app;

import android.content.Context;
import android.content.pm.PackageManager;
import android.util.AtomicFile;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Keeps a downloaded copy of index.html and serves whichever is newer: that one or the APK's. */
class UiUpdater {
    private static final String REMOTE = "https://raw.githubusercontent.com/Manh2806/an-gi-day/main/app/index.html";
    private static final String LATEST = "https://api.github.com/repos/Manh2806/an-gi-day/commits/main";
    private static final int MAX_BYTES = 2_000_000;

    private final Context context;
    private final AtomicFile saved;
    private volatile int served;

    UiUpdater(Context context) {
        this.context = context.getApplicationContext();
        saved = new AtomicFile(new File(this.context.getFilesDir(), "index.html"));
    }

    synchronized byte[] page() {
        byte[] page = best();
        served = meta(page, "ui-build");
        return page;
    }

    /** "new": a page newer than the one on screen is ready; "apk": it needs a newer app; "same"; "error". */
    String check() {
        byte[] page = null;
        try {
            page = download(); // outside the lock: page() must never wait for the network
        } catch (IOException e) {
            // offline: an earlier download may still be waiting to be shown
        }
        return keep(page);
    }

    private synchronized String keep(byte[] page) {
        String result = page == null ? "error" : "same";
        try {
            if (page != null && meta(page, "ui-build") > meta(best(), "ui-build")) {
                if (meta(page, "min-app") > appVersion()) result = "apk";
                else save(page);
            }
        } catch (IOException e) {
            result = "error";
        }
        return served > 0 && meta(best(), "ui-build") > served ? "new" : result;
    }

    private byte[] best() {
        byte[] bundled;
        try (InputStream in = context.getAssets().open("index.html")) {
            bundled = read(in);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        try {
            byte[] page = saved.readFully();
            if (meta(page, "ui-build") > meta(bundled, "ui-build")) return page;
        } catch (IOException e) {
            // nothing downloaded yet
        }
        return bundled;
    }

    private void save(byte[] page) throws IOException {
        FileOutputStream out = saved.startWrite();
        try {
            out.write(page);
            saved.finishWrite(out);
        } catch (IOException e) {
            saved.failWrite(out);
            throw e;
        }
    }

    private static byte[] download() throws IOException {
        byte[] page = get(newest(), "*/*");
        // a cut-off download must never replace a working page
        if (!new String(page, StandardCharsets.UTF_8).trim().endsWith("</html>")) throw new IOException("incomplete");
        return page;
    }

    /** A branch address can be 5 minutes old; a commit address never is. */
    private static String newest() {
        try {
            String sha = new String(get(LATEST, "application/vnd.github.sha"), StandardCharsets.US_ASCII).trim();
            if (sha.matches("[0-9a-f]{40}")) return REMOTE.replace("/main/", "/" + sha + "/");
        } catch (IOException e) {
            // GitHub limits how often this can be asked
        }
        return REMOTE;
    }

    private static byte[] get(String url, String accept) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(8000);
        c.setRequestProperty("Accept", accept);
        try {
            if (c.getResponseCode() != 200) throw new IOException("HTTP " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) {
                return read(in);
            }
        } finally {
            c.disconnect();
        }
    }

    private static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        for (int n; (n = in.read(buf)) > 0; ) {
            out.write(buf, 0, n);
            if (out.size() > MAX_BYTES) throw new IOException("too large");
        }
        return out.toByteArray();
    }

    private static int meta(byte[] page, String name) {
        Matcher m = Pattern.compile("<meta name=\"" + name + "\" content=\"(\\d{1,9})\">")
                .matcher(new String(page, StandardCharsets.UTF_8));
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    long appVersion() {
        try {
            return context.getPackageManager().getPackageInfo(context.getPackageName(), 0).versionCode;
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }
}
