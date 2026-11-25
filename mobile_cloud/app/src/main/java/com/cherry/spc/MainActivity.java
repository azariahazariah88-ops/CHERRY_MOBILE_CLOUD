package com.cherry.spc;

import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class MainActivity extends Activity {

    private static final String CHANNEL_ID = "cherry_spc_alerts";
    private static final int NOTIFICATION_REQ_CODE = 101;
    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // Keep plant floor screen awake while app is open
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        // Create Android Notification Channel
        createNotificationChannel();

        // Check & request notification permission for Android 13+ (Nothing Phone / modern Android)
        requestNotificationPermission();

        // Setup WebView
        webView = new WebView(this);
        setContentView(webView);

        WebSettings webSettings = webView.getSettings();
        webSettings.setJavaScriptEnabled(true);
        webSettings.setDomStorageEnabled(true);
        webSettings.setDatabaseEnabled(true);
        webSettings.setAllowFileAccess(true);
        webSettings.setAllowContentAccess(true);
        webSettings.setAllowFileAccessFromFileURLs(true);
        webSettings.setAllowUniversalAccessFromFileURLs(true);
        webSettings.setCacheMode(WebSettings.LOAD_DEFAULT);
        webSettings.setMediaPlaybackRequiresUserGesture(false);

        // Bridge Java methods to JavaScript
        webView.addJavascriptInterface(new WebAppInterface(this), "AndroidNative");

        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient());

        // Start 24/7 background sentinel service so notifications fire when app is closed or screen off
        startPlantMonitorService();

        // Load the embedded high-performance dashboard
        webView.loadUrl("file:///android_asset/index.html");
    }

    private void startPlantMonitorService() {
        try {
            Intent serviceIntent = new Intent(this, PlantMonitorService.class);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(serviceIntent);
            } else {
                startService(serviceIntent);
            }
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            CharSequence name = "Quality Reject & Rework Alerts";
            String description = "Urgent alerts when Air Gauge reading fails quality tolerance.";
            int importance = NotificationManager.IMPORTANCE_HIGH;
            NotificationChannel channel = new NotificationChannel(CHANNEL_ID, name, importance);
            channel.setDescription(description);
            channel.enableVibration(true);
            channel.setVibrationPattern(new long[]{0, 500, 200, 500, 200, 800});

            NotificationManager notificationManager = getSystemService(NotificationManager.class);
            if (notificationManager != null) {
                notificationManager.createNotificationChannel(channel);
            }
        }
    }

    private void requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFICATION_REQ_CODE);
            }
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
            webView.evaluateJavascript(
                    "if (window.checkStationInactivityAndNotify) { window.checkStationInactivityAndNotify(false); }",
                    null
            );
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
                webView.evaluateJavascript("if (window.handleTrendFsBack && window.handleTrendFsBack()) { 'handled'; } else { 'not_handled'; }", value -> {
                    if (value != null && value.contains("handled")) {
                        return;
                    }
                    if (webView.canGoBack()) {
                        webView.goBack();
                    } else {
                        MainActivity.super.onBackPressed();
                    }
                });
                return;
            }
            if (webView.canGoBack()) {
                webView.goBack();
                return;
            }
        }
        super.onBackPressed();
    }

    // JavaScript Bridge Interface
    public class WebAppInterface {
        Context mContext;

        WebAppInterface(Context c) {
            mContext = c;
        }

        @JavascriptInterface
        public void printDocument(String jobName) {
            runOnUiThread(() -> {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT) {
                    try {
                        android.print.PrintManager printManager =
                                (android.print.PrintManager) mContext.getSystemService(Context.PRINT_SERVICE);
                        if (printManager != null && webView != null) {
                            String safeJobName = (jobName != null && !jobName.trim().isEmpty())
                                    ? jobName
                                    : "Cherry_SPC_Inspection_Report";
                            android.print.PrintDocumentAdapter printAdapter =
                                    webView.createPrintDocumentAdapter(safeJobName);
                            printManager.print(safeJobName, printAdapter,
                                    new android.print.PrintAttributes.Builder()
                                            .setMediaSize(android.print.PrintAttributes.MediaSize.ISO_A4)
                                            .build());
                        }
                    } catch (Exception e) {
                        e.printStackTrace();
                    }
                }
            });
        }

        @JavascriptInterface
        public void triggerRejectAlert(String compId, String machineId, String reading, String type) {
            runOnUiThread(() -> {
                android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
                boolean isRej = "REJECT".equalsIgnoreCase(type) || "REJECTED".equalsIgnoreCase(type);
                boolean isRew = "REWORK".equalsIgnoreCase(type);
                boolean isCpk = "CPK".equalsIgnoreCase(type);

                if (isRej && !prefs.getBoolean("rejectAlert", true)) return;
                if (isRew && !prefs.getBoolean("reworkAlert", true)) return;
                if (isCpk && !prefs.getBoolean("cpkAlert", false)) return;

                // 1. Wake screen if device is locked/sleeping
                PlantMonitorService.wakeDeviceScreen(mContext);

                // 2. Native Vibration
                vibrateDevice(type);

                // 3. Native System Notification with sound
                sendSystemNotification(compId, machineId, reading, type);
            });
        }

        @JavascriptInterface
        public void triggerIdleAlert(String agId, String chId, String machineId, int idleMinutes) {
            runOnUiThread(() -> {
                android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
                if (!prefs.getBoolean("idleAlert", true)) return;

                // 1. Wake screen if device is locked/sleeping
                PlantMonitorService.wakeDeviceScreen(mContext);

                // 2. Native Vibration for idle warning
                vibrateDevice("IDLE");

                // 3. Native System Notification with sound
                sendIdleSystemNotification(agId, chId, machineId, idleMinutes);
            });
        }

        @JavascriptInterface
        public void syncPreferences(String idleJson, String notifJson) {
            try {
                android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
                android.content.SharedPreferences.Editor editor = prefs.edit();

                if (idleJson != null && !idleJson.trim().isEmpty()) {
                    org.json.JSONObject idleObj = new org.json.JSONObject(idleJson);
                    editor.putInt("global_idleMinutes", idleObj.optInt("idleMinutes", 10));
                    editor.putBoolean("alertOnIdle", idleObj.optBoolean("alertOnIdle", true));
                    editor.putBoolean("showIdleBadge", idleObj.optBoolean("showIdleBadge", true));

                    if (idleObj.has("stations")) {
                        for (String existingKey : prefs.getAll().keySet()) {
                            if (existingKey != null && existingKey.startsWith("idle_")) {
                                editor.remove(existingKey);
                            }
                        }
                        org.json.JSONObject stations = idleObj.getJSONObject("stations");
                        java.util.Iterator<String> keys = stations.keys();
                        while (keys.hasNext()) {
                            String k = keys.next();
                            org.json.JSONObject st = stations.getJSONObject(k);
                            editor.putInt("idle_" + k, st.optInt("idleMinutes", 10));
                        }
                    }

                    long syncNowMs = System.currentTimeMillis();
                    org.json.JSONObject nonOpMap = idleObj.optJSONObject("nonOperational");
                    for (String existingKey : prefs.getAll().keySet()) {
                        if (existingKey != null && existingKey.startsWith("nonop_reason_")) {
                            editor.remove(existingKey);
                        } else if (existingKey != null && existingKey.startsWith("nonop_")) {
                            String stKeyPrev = existingKey.substring("nonop_".length());
                            if (nonOpMap == null || !nonOpMap.has(stKeyPrev)) {
                                editor.putLong("grace_" + stKeyPrev, syncNowMs);
                            }
                            editor.remove(existingKey);
                        } else if (existingKey != null && existingKey.startsWith("op_explicit_")) {
                            editor.remove(existingKey);
                        }
                    }
                    if (nonOpMap != null) {
                        java.util.Iterator<String> nokKeys = nonOpMap.keys();
                        while (nokKeys.hasNext()) {
                            String k = nokKeys.next();
                            org.json.JSONObject nObj = nonOpMap.optJSONObject(k);
                            String reasonStr = (nObj != null) ? nObj.optString("reason", "No Production") : String.valueOf(nonOpMap.opt(k));
                            editor.putBoolean("nonop_" + k, true);
                            editor.putString("nonop_reason_" + k, reasonStr);
                        }
                    }
                    org.json.JSONObject opExpMap = idleObj.optJSONObject("opExplicit");
                    if (opExpMap != null) {
                        java.util.Iterator<String> oeKeys = opExpMap.keys();
                        while (oeKeys.hasNext()) {
                            String k = oeKeys.next();
                            if (opExpMap.optBoolean(k, false)) {
                                editor.putBoolean("op_explicit_" + k, true);
                            }
                        }
                    }
                    org.json.JSONObject graceMap = idleObj.optJSONObject("operationalGrace");
                    if (graceMap != null) {
                        for (String existingKey : prefs.getAll().keySet()) {
                            if (existingKey != null && existingKey.startsWith("grace_")) {
                                editor.remove(existingKey);
                            }
                        }
                        java.util.Iterator<String> grKeys = graceMap.keys();
                        while (grKeys.hasNext()) {
                            String k = grKeys.next();
                            long gTs = graceMap.optLong(k, 0L);
                            if (gTs > 0L) {
                                editor.putLong("grace_" + k, gTs);
                            }
                        }
                    }
                }

                if (notifJson != null && !notifJson.trim().isEmpty()) {
                    org.json.JSONObject notifObj = new org.json.JSONObject(notifJson);
                    boolean rej = notifObj.optBoolean("rejectAlert", notifObj.optBoolean("rejectPush", true));
                    boolean rew = notifObj.optBoolean("reworkAlert", notifObj.optBoolean("reworkChime", true));
                    boolean idle = notifObj.optBoolean("idleAlert", true);
                    boolean cpk = notifObj.optBoolean("cpkAlert", false);

                    editor.putBoolean("rejectAlert", rej);
                    editor.putBoolean("reworkAlert", rew);
                    editor.putBoolean("idleAlert", idle);
                    editor.putBoolean("cpkAlert", cpk);
                    editor.putBoolean("rejectPush", rej);
                    editor.putBoolean("reworkChime", rew);
                }

                editor.apply();
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        @JavascriptInterface
        public void syncMasterMaps(String operatorJson, String machineJson) {
            try {
                android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
                android.content.SharedPreferences.Editor editor = prefs.edit();
                if (operatorJson != null && !operatorJson.trim().isEmpty()) {
                    editor.putString("operatorMasterJson", operatorJson);
                }
                if (machineJson != null && !machineJson.trim().isEmpty()) {
                    editor.putString("machineMasterJson", machineJson);
                }
                editor.apply();
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        @JavascriptInterface
        public void syncPlantCalendar(String calendarJson) {
            try {
                if (calendarJson == null || calendarJson.trim().isEmpty()) return;
                org.json.JSONObject obj = new org.json.JSONObject(calendarJson.trim());
                android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
                android.content.SharedPreferences.Editor editor = prefs.edit();

                org.json.JSONObject ov = obj.optJSONObject("plant_status_override");
                if (ov != null) {
                    editor.putBoolean("calendar_plant_closed", ov.optBoolean("is_closed", false));
                    editor.putString("calendar_closed_reason", ov.optString("reason", "Plant Closed by Admin"));
                } else {
                    editor.putBoolean("calendar_plant_closed", false);
                }

                org.json.JSONObject wDays = obj.optJSONObject("working_days");
                if (wDays != null) {
                    editor.putBoolean("working_day_mon", wDays.optBoolean("mon", true));
                    editor.putBoolean("working_day_tue", wDays.optBoolean("tue", true));
                    editor.putBoolean("working_day_wed", wDays.optBoolean("wed", true));
                    editor.putBoolean("working_day_thu", wDays.optBoolean("thu", true));
                    editor.putBoolean("working_day_fri", wDays.optBoolean("fri", true));
                    editor.putBoolean("working_day_sat", wDays.optBoolean("sat", true));
                    editor.putBoolean("working_day_sun", wDays.optBoolean("sun", false));
                }

                org.json.JSONArray hols = obj.optJSONArray("holidays");
                if (hols != null) {
                    editor.putString("calendar_holidays_json", hols.toString());
                }

                editor.apply();
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        @JavascriptInterface
        public void setOrientationLandscape() {
            runOnUiThread(() -> {
                try {
                    getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
                    setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
                } catch (Exception e) {
                    e.printStackTrace();
                }
            });
        }

        @JavascriptInterface
        public void setOrientationPortrait() {
            runOnUiThread(() -> {
                try {
                    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
                    setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
                } catch (Exception e) {
                    e.printStackTrace();
                }
            });
        }

        @JavascriptInterface
        public void requestBatteryExemption() {
            runOnUiThread(() -> {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                    try {
                        PowerManager pm = (PowerManager) mContext.getSystemService(Context.POWER_SERVICE);
                        if (pm != null && !pm.isIgnoringBatteryOptimizations(mContext.getPackageName())) {
                            Intent intent = new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                            intent.setData(Uri.parse("package:" + mContext.getPackageName()));
                            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            mContext.startActivity(intent);
                        }
                    } catch (Exception e) {
                        e.printStackTrace();
                    }
                }
            });
        }

        private void vibrateDevice(String type) {
            try {
                Vibrator v = (Vibrator) mContext.getSystemService(Context.VIBRATOR_SERVICE);
                if (v != null && v.hasVibrator()) {
                    long[] pattern;
                    if ("REJECT".equalsIgnoreCase(type)) {
                        pattern = new long[]{0, 500, 200, 500, 200, 800};
                    } else if ("IDLE".equalsIgnoreCase(type) || "INACTIVE".equalsIgnoreCase(type)) {
                        pattern = new long[]{0, 400, 200, 400};
                    } else {
                        pattern = new long[]{0, 300, 150, 300};
                    }

                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        v.vibrate(VibrationEffect.createWaveform(pattern, -1));
                    } else {
                        v.vibrate(pattern, -1);
                    }
                }
            } catch (Exception e) {
                e.printStackTrace();
            }
        }

        private void sendIdleSystemNotification(String agId, String chId, String machineId, int idleMinutes) {
            Intent intent = new Intent(mContext, MainActivity.class);
            intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            PendingIntent pendingIntent = PendingIntent.getActivity(mContext, 0, intent,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

            Uri defaultSoundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);

            android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
            String resolvedMach = PlantMonitorService.resolveMachineDisplay(prefs, machineId, true);
            String cncPart = (!"--".equals(resolvedMach)) ? (" (" + resolvedMach + ")") : "";
            String title = "🛑 INACTIVITY ALERT - " + agId + " · " + chId + cncPart;
            String durText = (idleMinutes <= 0)
                    ? "less than 1 minute past its idle limit"
                    : (idleMinutes + " minute" + (idleMinutes == 1 ? "" : "s"));
            String message = "Station " + agId + " · " + chId + cncPart + " has been idle for " + durText + " without measurements!";

            Notification.Builder builder;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                builder = new Notification.Builder(mContext, CHANNEL_ID);
            } else {
                builder = new Notification.Builder(mContext);
            }

            builder.setSmallIcon(android.R.drawable.stat_notify_more)
                    .setContentTitle(title)
                    .setContentText(message)
                    .setAutoCancel(true)
                    .setSound(defaultSoundUri)
                    .setContentIntent(pendingIntent);

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN) {
                builder.setStyle(new Notification.BigTextStyle().bigText(message));
                builder.setPriority(Notification.PRIORITY_HIGH);
            }

            NotificationManager notificationManager =
                    (NotificationManager) mContext.getSystemService(Context.NOTIFICATION_SERVICE);

            if (notificationManager != null) {
                notificationManager.notify((int) System.currentTimeMillis(), builder.build());
            }
        }

        private void sendSystemNotification(String compId, String machineId, String reading, String type) {
            Intent intent = new Intent(mContext, MainActivity.class);
            intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            PendingIntent pendingIntent = PendingIntent.getActivity(mContext, 0, intent,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

            Uri defaultSoundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);

            android.content.SharedPreferences prefs = mContext.getSharedPreferences(PlantMonitorService.PREFS_NAME, Context.MODE_PRIVATE);
            String resolvedMach = PlantMonitorService.resolveMachineDisplay(prefs, machineId, true);
            if ("--".equals(resolvedMach)) {
                resolvedMach = "Machine ID --";
            }
            String title = "🚨 " + type.toUpperCase() + " ALERT - " + resolvedMach;
            String message = "Part " + compId + " measured " + reading + "mm. Immediate inspection required!";

            Notification.Builder builder;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                builder = new Notification.Builder(mContext, CHANNEL_ID);
            } else {
                builder = new Notification.Builder(mContext);
            }

            builder.setSmallIcon(android.R.drawable.stat_notify_error)
                    .setContentTitle(title)
                    .setContentText(message)
                    .setAutoCancel(true)
                    .setSound(defaultSoundUri)
                    .setContentIntent(pendingIntent);

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN) {
                builder.setStyle(new Notification.BigTextStyle().bigText(message));
                builder.setPriority(Notification.PRIORITY_HIGH);
            }

            NotificationManager notificationManager =
                    (NotificationManager) mContext.getSystemService(Context.NOTIFICATION_SERVICE);

            if (notificationManager != null) {
                notificationManager.notify((int) System.currentTimeMillis(), builder.build());
            }
        }
    }
}
