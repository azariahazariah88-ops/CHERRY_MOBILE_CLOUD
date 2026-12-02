package com.cherry.spc;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 24/7 Plant Floor Sentinel Service
 * Keeps running in the background even if the app is closed, swiped away, or device screen is OFF.
 * Connects directly to the plant Firebase Realtime Database to push Reject, Rework, and Inactivity alerts.
 */
public class PlantMonitorService extends Service {

    private static final String TAG = "CherrySPC_Service";
    private static final String CHANNEL_SERVICE_ID = "cherry_spc_sentinel";
    private static final String CHANNEL_ALERTS_ID = "cherry_spc_alerts";
    private static final String CHANNEL_IDLE_ID = "cherry_spc_idle";
    private static final int SERVICE_NOTIFICATION_ID = 9001;

    private static final String FIREBASE_BASE = "https://cherry-spc-cloud-default-rtdb.asia-southeast1.firebasedatabase.app";
    public static final String PREFS_NAME = "CherrySPC_Prefs";

    private PowerManager.WakeLock mWakeLock;
    private Thread mWorkerThread;
    private final AtomicBoolean mIsRunning = new AtomicBoolean(false);

    // Inactivity and deduplication trackers
    private final Map<String, Long> mLastSeenTimestamps = new ConcurrentHashMap<>();
    private final Map<String, String> mStationCncMap = new ConcurrentHashMap<>();
    private final Map<String, Long> mLastIdleNotified = new ConcurrentHashMap<>();
    private final Map<String, String> mPrevMeasSnapshot = new ConcurrentHashMap<>();
    private String mLastAlertKey = "";
    private String mLastReadingKey = "";
    private boolean mInitialAlertPolled = false;
    private boolean mInitialLatestPolled = false;
    private boolean mInitialMeasurementsPolled = false;

    @Override
    public void onCreate() {
        super.onCreate();
        createNotificationChannels();

        // 1. Acquire partial wake lock so CPU can continue monitoring when screen is turned off
        try {
            PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
            if (pm != null) {
                mWakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "CherrySPC:SentinelWakeLock");
                mWakeLock.acquire();
            }
        } catch (Exception e) {
            Log.e(TAG, "Error acquiring wake lock", e);
        }

        // 2. Start as a Foreground Service with an ongoing sentinel notification
        Notification notification = createForegroundNotification();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(SERVICE_NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } else {
            startForeground(SERVICE_NOTIFICATION_ID, notification);
        }

        // 3. Start background network polling/monitoring thread
        mIsRunning.set(true);
        mWorkerThread = new Thread(this::backgroundMonitoringLoop, "CherrySPC-SentinelLoop");
        mWorkerThread.start();
        Log.i(TAG, "Cherry SPC 24/7 Sentinel Service started successfully.");
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        // START_STICKY ensures Android restarts this service if killed due to low memory
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        mIsRunning.set(false);
        if (mWorkerThread != null) {
            mWorkerThread.interrupt();
        }
        if (mWakeLock != null && mWakeLock.isHeld()) {
            try {
                mWakeLock.release();
            } catch (Exception ignored) {
            }
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    /* ============================================================
       BACKGROUND SENTINEL LOOP
       ============================================================ */
    private void backgroundMonitoringLoop() {
        while (mIsRunning.get()) {
            try {
                // 0. Poll Plant Calendar & Holiday status periodically (every 30s)
                pollPlantCalendar();

                // 1. Check live quality alert
                pollLiveAlerts();

                // 2. Check latest reading
                pollLatestReading();

                // 3. Check recent measurements across all stations/channels
                pollMeasurementsStations();

                // 4. Check station inactivity / idle thresholds
                checkStationInactivity();

                // Sleep between polling checks (5 seconds for rapid responsiveness)
                Thread.sleep(5000);
            } catch (InterruptedException e) {
                break;
            } catch (Exception e) {
                Log.e(TAG, "Error in background loop: " + e.getMessage());
                try {
                    Thread.sleep(8000);
                } catch (InterruptedException ignored) {
                    break;
                }
            }
        }
    }

    /* ============================================================
       FIREBASE LIVE ALERT MONITORING
       ============================================================ */
    private void pollLiveAlerts() {
        try {
            String jsonStr = httpGet(FIREBASE_BASE + "/live_alert.json");
            if (jsonStr == null) return;
            String trimmedAlert = jsonStr.trim();
            if (trimmedAlert.isEmpty() || "null".equals(trimmedAlert)) {
                mInitialAlertPolled = true;
                return;
            }

            JSONObject obj = new JSONObject(jsonStr);
            String alertType = obj.optString("alert_type", obj.optString("type", ""));
            String agId = obj.optString("airgauge_id", obj.optString("ag_id", obj.optString("gauge_id", "")));
            String chId = obj.optString("channel_no", obj.optString("ch_no", obj.optString("channel", "")));
            String reading = obj.optString("reading_str", obj.optString("reading_val", ""));
            String cnc = obj.optString("machine_id", obj.optString("cnc_id", "--"));
            String comp = obj.optString("component_id", obj.optString("comp_id", "PART"));
            String recId = obj.optString("record_id", obj.optString("id", ""));
            String date = obj.optString("date", "");
            String time = obj.optString("time", "");

            String fullAg = formatAgId(agId);
            String fullCh = formatChId(chId);
            String stationKey = fullAg + "|" + fullCh;
            String dedupKey = recId + "|" + fullAg + "|" + fullCh + "|" + reading + "|" + alertType + "|" + date + "|" + time;
            long now = System.currentTimeMillis();

            if (!mInitialAlertPolled) {
                mLastAlertKey = dedupKey;
                mInitialAlertPolled = true;
                long parsedMs = parseTimestampMs(date, time);
                long seedTs = (parsedMs > 0) ? Math.min(parsedMs, now) : now;
                Long existing = mLastSeenTimestamps.get(stationKey);
                if (existing == null || seedTs > existing) {
                    mLastSeenTimestamps.put(stationKey, seedTs);
                }
                if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                    mStationCncMap.put(stationKey, cnc);
                }
                return;
            }

            if (dedupKey.equals(mLastAlertKey)) return;
            mLastAlertKey = dedupKey;

            // Genuine new live alert marks station active and clears idle throttle
            mLastSeenTimestamps.put(stationKey, now);
            mLastIdleNotified.remove(stationKey);
            if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                mStationCncMap.put(stationKey, cnc);
            }

            boolean isRej = "REJECT".equalsIgnoreCase(alertType) || "REJECTED".equalsIgnoreCase(alertType);
            boolean isRew = "REWORK".equalsIgnoreCase(alertType);

            SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            boolean rejectEnabled = prefs.getBoolean("rejectAlert", prefs.getBoolean("rejectPush", true));
            boolean reworkEnabled = prefs.getBoolean("reworkAlert", prefs.getBoolean("reworkChime", true));

            if ((isRej && rejectEnabled) || (isRew && reworkEnabled)) {
                wakeDeviceScreen(this);
                vibrateDevice(isRej ? "REJECT" : "REWORK");
                sendQualityNotification(fullAg, fullCh, cnc, comp, reading, isRej ? "REJECT" : "REWORK");
            }
        } catch (Exception e) {
            // quiet catch for network glitches
        }
    }

    /* ============================================================
       FIREBASE LATEST READING MONITORING
       ============================================================ */
    private void pollLatestReading() {
        try {
            String jsonStr = httpGet(FIREBASE_BASE + "/latest_reading.json");
            if (jsonStr == null) return;
            String trimmedLatest = jsonStr.trim();
            if (trimmedLatest.isEmpty() || "null".equals(trimmedLatest)) {
                mInitialLatestPolled = true;
                return;
            }

            JSONObject obj = new JSONObject(jsonStr);
            String agId = obj.optString("airgauge_id", obj.optString("ag_id", obj.optString("gauge_id", "")));
            String chId = obj.optString("channel_no", obj.optString("ch_no", obj.optString("channel", "")));
            String reading = obj.optString("reading_str", obj.optString("reading_val", ""));
            String status = obj.optString("status", "ACCEPTED");
            String cnc = obj.optString("machine_id", obj.optString("cnc_id", "--"));
            String comp = obj.optString("component_id", obj.optString("comp_id", "PART"));
            String recId = obj.optString("record_id", obj.optString("id", ""));
            String date = obj.optString("date", "");
            String time = obj.optString("time", "");

            String fullAg = formatAgId(agId);
            String fullCh = formatChId(chId);
            String stationKey = fullAg + "|" + fullCh;
            String readKey = stationKey + "|" + recId + "|" + reading + "|" + status + "|" + date + "|" + time;
            long now = System.currentTimeMillis();

            if (!mInitialLatestPolled) {
                mLastReadingKey = readKey;
                mInitialLatestPolled = true;
                long parsedMs = parseTimestampMs(date, time);
                long seedTs = (parsedMs > 0) ? Math.min(parsedMs, now) : now;
                Long existing = mLastSeenTimestamps.get(stationKey);
                if (existing == null || seedTs > existing) {
                    mLastSeenTimestamps.put(stationKey, seedTs);
                }
                if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                    mStationCncMap.put(stationKey, cnc);
                }
                return;
            }

            if (readKey.equals(mLastReadingKey)) return;
            mLastReadingKey = readKey;

            // Only update last-seen and clear idle throttle when a genuine new live reading arrives
            mLastSeenTimestamps.put(stationKey, now);
            mLastIdleNotified.remove(stationKey);
            if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                mStationCncMap.put(stationKey, cnc);
            }

            boolean isRej = "REJECT".equalsIgnoreCase(status) || "REJECTED".equalsIgnoreCase(status);
            boolean isRew = "REWORK".equalsIgnoreCase(status);

            SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            boolean rejectEnabled = prefs.getBoolean("rejectAlert", prefs.getBoolean("rejectPush", true));
            boolean reworkEnabled = prefs.getBoolean("reworkAlert", prefs.getBoolean("reworkChime", true));

            if ((isRej && rejectEnabled) || (isRew && reworkEnabled)) {
                wakeDeviceScreen(this);
                vibrateDevice(isRej ? "REJECT" : "REWORK");
                sendQualityNotification(fullAg, fullCh, cnc, comp, reading, isRej ? "REJECT" : "REWORK");
            }
        } catch (Exception e) {
            // quiet catch
        }
    }

    /* ============================================================
       ALL-STATION MEASUREMENTS POLLING FOR BACKGROUND IDLE TRACKING
       ============================================================ */
    private void pollMeasurementsStations() {
        try {
            String jsonStr = httpGet(FIREBASE_BASE + "/measurements.json?orderBy=%22$key%22&limitToLast=200");
            if (jsonStr == null) return;
            String trimmed = jsonStr.trim();
            if (trimmed.isEmpty() || "null".equals(trimmed)) {
                mInitialMeasurementsPolled = true;
                return;
            }

            Map<String, String> currSnapshot = new HashMap<>();
            long now = System.currentTimeMillis();

            if (trimmed.startsWith("{")) {
                JSONObject root = new JSONObject(trimmed);
                Iterator<String> keys = root.keys();
                while (keys.hasNext()) {
                    String k = keys.next();
                    JSONObject obj = root.optJSONObject(k);
                    if (obj != null) {
                        processMeasurementEntryForIdle(k, obj, now, currSnapshot);
                    }
                }
            } else if (trimmed.startsWith("[")) {
                JSONArray arr = new JSONArray(trimmed);
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject obj = arr.optJSONObject(i);
                    if (obj != null) {
                        processMeasurementEntryForIdle(String.valueOf(i), obj, now, currSnapshot);
                    }
                }
            }

            if (!currSnapshot.isEmpty()) {
                mPrevMeasSnapshot.clear();
                mPrevMeasSnapshot.putAll(currSnapshot);
            }
            mInitialMeasurementsPolled = true;
        } catch (Exception e) {
            // quiet catch
        }
    }

    private void processMeasurementEntryForIdle(String entryKey, JSONObject obj, long now, Map<String, String> currSnapshot) {
        String agId = obj.optString("airgauge_id", obj.optString("ag_id", obj.optString("gauge_id", "")));
        String chId = obj.optString("channel_no", obj.optString("ch_no", obj.optString("channel", "")));
        String reading = obj.optString("reading_str", obj.optString("reading_val", ""));
        String status = obj.optString("status", "ACCEPTED");
        String cnc = obj.optString("machine_id", obj.optString("cnc_id", "--"));
        String recId = obj.optString("record_id", obj.optString("id", ""));
        String date = obj.optString("date", "");
        String time = obj.optString("time", "");

        String fullAg = formatAgId(agId);
        String fullCh = formatChId(chId);
        String stationKey = fullAg + "|" + fullCh;
        String sig = stationKey + "|" + recId + "|" + reading + "|" + status + "|" + date + "|" + time;
        currSnapshot.put(entryKey, sig);

        if (!mInitialMeasurementsPolled) {
            long parsedMs = parseTimestampMs(date, time);
            long seedTs = (parsedMs > 0) ? Math.min(parsedMs, now) : now;
            Long existing = mLastSeenTimestamps.get(stationKey);
            if (existing == null || seedTs > existing) {
                mLastSeenTimestamps.put(stationKey, seedTs);
            }
            if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                mStationCncMap.put(stationKey, cnc);
            }
        } else {
            String prevSig = mPrevMeasSnapshot.get(entryKey);
            if (prevSig == null || !prevSig.equals(sig)) {
                mLastSeenTimestamps.put(stationKey, now);
                mLastIdleNotified.remove(stationKey);
                if (cnc != null && !cnc.isEmpty() && !"--".equals(cnc)) {
                    mStationCncMap.put(stationKey, cnc);
                }
            }
        }
    }

    private long parseTimestampMs(String dateStr, String timeStr) {
        if (timeStr == null) return 0;
        String rawTime = timeStr.trim();
        if (rawTime.isEmpty() || "--:--:--".equals(rawTime) || "--".equals(rawTime)) return 0;
        try {
            String upper = rawTime.toUpperCase(Locale.US);
            boolean isPM = upper.contains("PM");
            boolean isAM = upper.contains("AM");
            String cleanTime = upper.replace("AM", "").replace("PM", "").trim();
            String[] tParts = cleanTime.split(":");
            if (tParts.length < 2) return 0;

            int h = Integer.parseInt(tParts[0].trim());
            int m = Integer.parseInt(tParts[1].trim());
            int s = (tParts.length >= 3) ? Integer.parseInt(tParts[2].trim()) : 0;
            if (isPM && h < 12) h += 12;
            if (isAM && h == 12) h = 0;

            Calendar cal = Calendar.getInstance();
            long nowMs = cal.getTimeInMillis();
            boolean hasDate = false;
            if (dateStr != null && !dateStr.trim().isEmpty()) {
                String[] dParts = dateStr.trim().split("[/\\-.]");
                if (dParts.length == 3) {
                    int year, month, day;
                    if (dParts[0].trim().length() == 4) {
                        year = Integer.parseInt(dParts[0].trim());
                        month = Integer.parseInt(dParts[1].trim()) - 1;
                        day = Integer.parseInt(dParts[2].trim());
                    } else {
                        day = Integer.parseInt(dParts[0].trim());
                        month = Integer.parseInt(dParts[1].trim()) - 1;
                        int yr = Integer.parseInt(dParts[2].trim());
                        year = (yr < 100) ? (2000 + yr) : yr;
                    }
                    cal.set(year, month, day, h, m, s);
                    cal.set(Calendar.MILLISECOND, 0);
                    hasDate = true;
                }
            }
            if (!hasDate) {
                cal.set(Calendar.HOUR_OF_DAY, h);
                cal.set(Calendar.MINUTE, m);
                cal.set(Calendar.SECOND, s);
                cal.set(Calendar.MILLISECOND, 0);
                if (cal.getTimeInMillis() - nowMs > 12L * 3600L * 1000L) {
                    cal.add(Calendar.DAY_OF_MONTH, -1);
                }
            }
            return cal.getTimeInMillis();
        } catch (Exception e) {
            return 0;
        }
    }

    /* ============================================================
       PLANT OPERATING CALENDAR, WEEKENDS & HOLIDAYS
       ============================================================ */
    private long mLastCalendarPollMs = 0;
    private String mCurrentPlantClosedReason = null;

    private void pollPlantCalendar() {
        long now = System.currentTimeMillis();
        if (now - mLastCalendarPollMs < 30000L) return; // poll every 30s
        mLastCalendarPollMs = now;
        try {
            String jsonStr = httpGet(FIREBASE_BASE + "/cherry_spc_config/plant_calendar.json");
            if (jsonStr == null || jsonStr.trim().isEmpty() || "null".equals(jsonStr.trim())) return;
            JSONObject obj = new JSONObject(jsonStr.trim());
            SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            SharedPreferences.Editor editor = prefs.edit();

            JSONObject ov = obj.optJSONObject("plant_status_override");
            if (ov != null) {
                editor.putBoolean("calendar_plant_closed", ov.optBoolean("is_closed", false));
                editor.putString("calendar_closed_reason", ov.optString("reason", "Plant Closed by Admin"));
            } else {
                editor.putBoolean("calendar_plant_closed", false);
            }

            JSONObject wDays = obj.optJSONObject("working_days");
            if (wDays != null) {
                editor.putBoolean("working_day_mon", wDays.optBoolean("mon", true));
                editor.putBoolean("working_day_tue", wDays.optBoolean("tue", true));
                editor.putBoolean("working_day_wed", wDays.optBoolean("wed", true));
                editor.putBoolean("working_day_thu", wDays.optBoolean("thu", true));
                editor.putBoolean("working_day_fri", wDays.optBoolean("fri", true));
                editor.putBoolean("working_day_sat", wDays.optBoolean("sat", true));
                editor.putBoolean("working_day_sun", wDays.optBoolean("sun", false));
            }

            JSONArray hols = obj.optJSONArray("holidays");
            if (hols != null) {
                editor.putString("calendar_holidays_json", hols.toString());
            }

            editor.apply();
        } catch (Exception e) {
            Log.d(TAG, "Calendar poll error: " + e.getMessage());
        }

        // Also sync Shift / Breaks, Idle limits & Operational Grace, and Station Non-Op status from PC Cloud Admin
        try {
            String shiftStr = httpGet(FIREBASE_BASE + "/cherry_spc_config/shift.json");
            if (shiftStr != null && !shiftStr.trim().isEmpty() && !"null".equals(shiftStr.trim())) {
                SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
                prefs.edit().putString("shift_cfg_json", shiftStr.trim()).apply();
            }
        } catch (Exception e) {
            Log.d(TAG, "Shift poll error: " + e.getMessage());
        }

        try {
            String idleStr = httpGet(FIREBASE_BASE + "/cherry_spc_config/idle.json");
            if (idleStr != null && !idleStr.trim().isEmpty() && !"null".equals(idleStr.trim())) {
                JSONObject idleObj = new JSONObject(idleStr.trim());
                SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
                SharedPreferences.Editor ed = prefs.edit();
                int gMin = idleObj.optInt("idleMinutes", 10);
                if (gMin > 0) ed.putInt("global_idleMinutes", gMin);
                ed.putBoolean("alertOnIdle", idleObj.optBoolean("alertOnIdle", true));
                JSONObject stationsObj = idleObj.optJSONObject("stations");
                if (stationsObj != null) {
                    java.util.Iterator<String> sit = stationsObj.keys();
                    while (sit.hasNext()) {
                        String sk = sit.next();
                        String normSk = sk.replaceAll("^(AG-\\d+)_(CH-\\d+)$", "$1|$2");
                        Object rawVal = stationsObj.opt(sk);
                        int mins = -1;
                        if (rawVal instanceof JSONObject) mins = ((JSONObject) rawVal).optInt("idleMinutes", -1);
                        else if (rawVal instanceof Number) mins = ((Number) rawVal).intValue();
                        if (mins > 0) ed.putInt("idle_" + normSk, mins);
                    }
                }
                JSONObject graceObj = idleObj.optJSONObject("operationalGrace");
                if (graceObj != null) {
                    java.util.Iterator<String> git = graceObj.keys();
                    while (git.hasNext()) {
                        String gk = git.next();
                        String normGk = gk.replaceAll("^(AG-\\d+)_(CH-\\d+)$", "$1|$2");
                        long gTs = graceObj.optLong(gk, 0L);
                        if (gTs > prefs.getLong("grace_" + normGk, 0L)) {
                            ed.putLong("grace_" + normGk, gTs);
                        }
                    }
                }
                ed.apply();
            }
        } catch (Exception e) {
            Log.d(TAG, "Idle poll error: " + e.getMessage());
        }

        try {
            String stStr = httpGet(FIREBASE_BASE + "/cherry_spc_config/station_status.json");
            if (stStr != null && !stStr.trim().isEmpty()) {
                SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
                SharedPreferences.Editor ed = prefs.edit();
                for (String existingKey : new ArrayList<>(prefs.getAll().keySet())) {
                    if (existingKey.startsWith("nonop_") || existingKey.startsWith("op_explicit_")) {
                        ed.remove(existingKey);
                    }
                }
                if (!"null".equals(stStr.trim())) {
                    JSONObject stObj = new JSONObject(stStr.trim());
                    java.util.Iterator<String> kit = stObj.keys();
                    while (kit.hasNext()) {
                        String k = kit.next();
                        String normK = k.replaceAll("^(AG-\\d+)_(CH-\\d+)$", "$1|$2");
                        JSONObject entry = stObj.optJSONObject(k);
                        if (entry != null) {
                            boolean isOp = entry.optBoolean("operational", true);
                            if (!isOp) ed.putBoolean("nonop_" + normK, true);
                            else ed.putBoolean("op_explicit_" + normK, true);
                        }
                    }
                }
                ed.apply();
            }
        } catch (Exception e) {
            Log.d(TAG, "Station status poll error: " + e.getMessage());
        }
    }

    private int parseHmToMinutes(String hm, int fallbackMin) {
        if (hm == null || !hm.contains(":")) return fallbackMin;
        try {
            String[] p = hm.trim().split(":");
            int h = Integer.parseInt(p[0].trim());
            int m = Integer.parseInt(p[1].trim());
            return h * 60 + m;
        } catch (Exception e) {
            return fallbackMin;
        }
    }

    private boolean isMinInWindow(int minOfDay, int startMin, int endMin) {
        if (startMin == endMin) return true;
        if (startMin < endMin) return minOfDay >= startMin && minOfDay < endMin;
        return minOfDay >= startMin || minOfDay < endMin;
    }

    /**
     * Returns -1L when currently Off-Shift or inside a Scheduled Break (idle alerts muted),
     * or the active work-block start timestamp (shift start, latest break end, or day start)
     * so inactivity timers always restart from 0m 0s after breaks, day start, or shift start.
     */
    private long resolveActiveWorkBlockStartMs(long nowMs, SharedPreferences prefs) {
        Calendar nowCal = Calendar.getInstance();
        nowCal.setTimeInMillis(nowMs);
        long dayStartMs = 0L;
        Calendar dayCal = (Calendar) nowCal.clone();
        dayCal.set(Calendar.HOUR_OF_DAY, 0);
        dayCal.set(Calendar.MINUTE, 0);
        dayCal.set(Calendar.SECOND, 0);
        dayCal.set(Calendar.MILLISECOND, 0);
        dayStartMs = dayCal.getTimeInMillis();

        String shiftRaw = prefs.getString("shift_cfg_json", "");
        if (shiftRaw == null || shiftRaw.trim().isEmpty()) {
            return dayStartMs;
        }
        try {
            JSONObject cfg = new JSONObject(shiftRaw);
            String preset = cfg.optString("preset", "3_shifts");
            int minOfDay = nowCal.get(Calendar.HOUR_OF_DAY) * 60 + nowCal.get(Calendar.MINUTE);

            List<JSONObject> shifts = new ArrayList<>();
            JSONObject s1 = cfg.optJSONObject("shift1");
            if (s1 != null && !s1.optString("start", "").equals(s1.optString("end", ""))) shifts.add(s1);
            if (!"general".equals(preset) && !"1_shift".equals(preset)) {
                JSONObject s2 = cfg.optJSONObject("shift2");
                if (s2 != null && !s2.optString("start", "").equals(s2.optString("end", ""))) shifts.add(s2);
            }
            if ("3_shifts".equals(preset)) {
                JSONObject s3 = cfg.optJSONObject("shift3");
                if (s3 != null && !s3.optString("start", "").equals(s3.optString("end", ""))) shifts.add(s3);
            }

            long matchedShiftStart = -1L;
            if (shifts.isEmpty()) {
                matchedShiftStart = dayStartMs;
            } else {
                for (JSONObject sh : shifts) {
                    int sMin = parseHmToMinutes(sh.optString("start", "00:00"), 0);
                    int eMin = parseHmToMinutes(sh.optString("end", "00:00"), 0);
                    if (isMinInWindow(minOfDay, sMin, eMin)) {
                        Calendar sc = (Calendar) dayCal.clone();
                        sc.set(Calendar.HOUR_OF_DAY, sMin / 60);
                        sc.set(Calendar.MINUTE, sMin % 60);
                        if (sMin > eMin && minOfDay < eMin) sc.add(Calendar.DAY_OF_MONTH, -1);
                        matchedShiftStart = sc.getTimeInMillis();
                        break;
                    }
                }
            }
            if (matchedShiftStart < 0L) {
                return -1L; // Off-Shift
            }

            JSONArray breaks = cfg.optJSONArray("breaks");
            long latestBreakEnd = 0L;
            if (breaks != null) {
                for (int dOff = -1; dOff <= 0; dOff++) {
                    Calendar bd = (Calendar) dayCal.clone();
                    bd.add(Calendar.DAY_OF_MONTH, dOff);
                    for (int bi = 0; bi < breaks.length(); bi++) {
                        JSONObject brk = breaks.optJSONObject(bi);
                        if (brk == null) continue;
                        String bs = brk.optString("start", "");
                        String be = brk.optString("end", "");
                        if (bs.isEmpty() || be.isEmpty() || bs.equals(be)) continue;
                        int sMin = parseHmToMinutes(bs, -1);
                        int eMin = parseHmToMinutes(be, -1);
                        if (sMin < 0 || eMin < 0) continue;
                        Calendar bStartCal = (Calendar) bd.clone();
                        bStartCal.set(Calendar.HOUR_OF_DAY, sMin / 60);
                        bStartCal.set(Calendar.MINUTE, sMin % 60);
                        long bStart = bStartCal.getTimeInMillis();
                        Calendar bEndCal = (Calendar) bd.clone();
                        bEndCal.set(Calendar.HOUR_OF_DAY, eMin / 60);
                        bEndCal.set(Calendar.MINUTE, eMin % 60);
                        if (eMin <= sMin) bEndCal.add(Calendar.DAY_OF_MONTH, 1);
                        long bEnd = bEndCal.getTimeInMillis();
                        if (nowMs >= bStart && nowMs < bEnd) {
                            return -1L; // Currently on Scheduled Break
                        }
                        if (bEnd <= nowMs && bEnd > matchedShiftStart && bEnd > latestBreakEnd) {
                            latestBreakEnd = bEnd;
                        }
                    }
                }
            }
            return Math.max(matchedShiftStart, Math.max(latestBreakEnd, dayStartMs));
        } catch (Exception e) {
            return dayStartMs;
        }
    }

    private String getPlantClosedReason(SharedPreferences prefs) {
        if (prefs.getBoolean("calendar_plant_closed", false)) {
            return prefs.getString("calendar_closed_reason", "Plant Closed by Admin");
        }

        Calendar cal = Calendar.getInstance();
        int dayOfWeek = cal.get(Calendar.DAY_OF_WEEK);
        String dayKey;
        String dayName;
        switch (dayOfWeek) {
            case Calendar.SUNDAY: dayKey = "sun"; dayName = "Sunday"; break;
            case Calendar.MONDAY: dayKey = "mon"; dayName = "Monday"; break;
            case Calendar.TUESDAY: dayKey = "tue"; dayName = "Tuesday"; break;
            case Calendar.WEDNESDAY: dayKey = "wed"; dayName = "Wednesday"; break;
            case Calendar.THURSDAY: dayKey = "thu"; dayName = "Thursday"; break;
            case Calendar.FRIDAY: dayKey = "fri"; dayName = "Friday"; break;
            case Calendar.SATURDAY: dayKey = "sat"; dayName = "Saturday"; break;
            default: dayKey = "sun"; dayName = "Sunday"; break;
        }
        boolean isWorking = prefs.getBoolean("working_day_" + dayKey, !dayKey.equals("sun"));
        if (!isWorking) {
            return "Weekly Off (" + dayName + ")";
        }

        int yr = cal.get(Calendar.YEAR);
        int mo = cal.get(Calendar.MONTH) + 1;
        int day = cal.get(Calendar.DAY_OF_MONTH);
        String todayIso = String.format(Locale.US, "%04d-%02d-%02d", yr, mo, day);
        String holidaysJson = prefs.getString("calendar_holidays_json", "");
        if (!holidaysJson.isEmpty()) {
            try {
                JSONArray arr = new JSONArray(holidaysJson);
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject h = arr.getJSONObject(i);
                    if (todayIso.equals(h.optString("date", ""))) {
                        return "Holiday: " + h.optString("name", "Declared Holiday");
                    }
                }
            } catch (Exception ignored) {}
        }
        return null;
    }

    private void updateForegroundNotification(String subtitle) {
        try {
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) {
                Intent intent = new Intent(this, MainActivity.class);
                PendingIntent pi = PendingIntent.getActivity(this, 0, intent,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

                Notification.Builder builder;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    builder = new Notification.Builder(this, CHANNEL_SERVICE_ID);
                } else {
                    builder = new Notification.Builder(this);
                }

                String title = (mCurrentPlantClosedReason != null)
                        ? "Cherry SPC Sentinel · Plant Closed"
                        : "Cherry SPC 24/7 Sentinel Active";

                builder.setSmallIcon(android.R.drawable.stat_notify_sync)
                        .setContentTitle(title)
                        .setContentText(subtitle)
                        .setContentIntent(pi)
                        .setOngoing(true);

                nm.notify(SERVICE_NOTIFICATION_ID, builder.build());
            }
        } catch (Exception e) {
            Log.d(TAG, "Error updating notification: " + e.getMessage());
        }
    }

    /* ============================================================
       STATION INACTIVITY / IDLE TIME MONITORING
       ============================================================ */
    private void checkStationInactivity() {
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        boolean alertOnIdle = prefs.getBoolean("idleAlert", true) && prefs.getBoolean("alertOnIdle", true);
        if (!alertOnIdle) return;

        // Check if plant is closed / weekly off / on holiday
        String closedReason = getPlantClosedReason(prefs);
        if (closedReason != null) {
            mLastIdleNotified.clear();
            if (!closedReason.equals(mCurrentPlantClosedReason)) {
                mCurrentPlantClosedReason = closedReason;
                updateForegroundNotification(closedReason + " · Inactivity alerts muted");
            }
            return;
        } else if (mCurrentPlantClosedReason != null) {
            mCurrentPlantClosedReason = null;
            updateForegroundNotification("Monitoring plant air gauges & machine inactivity in background");
        }

        long now = System.currentTimeMillis();

        // Mute idle notifications during Off-Shift or Scheduled Breaks; restart timer at 0m 0s after break/day/shift start
        long activeBlockStartMs = resolveActiveWorkBlockStartMs(now, prefs);
        if (activeBlockStartMs < 0L) {
            mLastIdleNotified.clear();
            return;
        }

        for (Map.Entry<String, Long> entry : mLastSeenTimestamps.entrySet()) {
            String stationKey = entry.getKey(); // e.g. "AG-01|CH-01"
            if (isStationNonOperational(prefs, stationKey)) {
                mLastIdleNotified.remove(stationKey);
                continue;
            }
            String[] keyParts = stationKey.split("\\|");
            long graceTs = prefs.getLong("grace_" + stationKey, 0L);
            if (keyParts.length > 0) {
                long agGrace = prefs.getLong("grace_" + keyParts[0] + "|ALL", 0L);
                if (agGrace > graceTs) graceTs = agGrace;
            }
            long lastSeen = Math.max(entry.getValue(), Math.max(graceTs, activeBlockStartMs));

            int thresholdMinutes = getStationIdleThreshold(stationKey);
            long limitMs = thresholdMinutes * 60L * 1000L;
            long elapsedMs = now - lastSeen;

            if (elapsedMs >= limitMs) {
                // Idle time counts ONLY duration AFTER the idle limit is reached
                // (e.g., 11:40 last record + 3m limit -> at 11:45, idle = 2m, not 5m)
                long idleExcessMs = Math.max(0L, elapsedMs - limitMs);
                int idleMinutes = (int) (idleExcessMs / (60L * 1000L));

                // Station is INACTIVE
                Long lastNotif = mLastIdleNotified.get(stationKey);
                long throttlePeriod = Math.max(5, thresholdMinutes) * 60L * 1000L;

                if (lastNotif == null || (now - lastNotif >= throttlePeriod)) {
                    mLastIdleNotified.put(stationKey, now);

                    String[] parts = stationKey.split("\\|");
                    String ag = parts[0];
                    String ch = parts.length > 1 ? parts[1] : "CH-01";
                    String cnc = mStationCncMap.getOrDefault(stationKey, "--");

                    wakeDeviceScreen(this);
                    vibrateDevice("IDLE");
                    sendIdleSystemNotification(ag, ch, cnc, idleMinutes, thresholdMinutes);
                }
            }
        }
    }

    private boolean isStationNonOperational(SharedPreferences prefs, String stationKey) {
        if (prefs.getBoolean("nonop_" + stationKey, false)) {
            return true;
        }
        if (prefs.getBoolean("op_explicit_" + stationKey, false)) {
            return false;
        }
        String[] parts = stationKey.split("\\|");
        if (parts.length > 0 && prefs.getBoolean("nonop_" + parts[0] + "|ALL", false)) {
            return true;
        }
        return false;
    }

    private int getStationIdleThreshold(String stationKey) {
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        // Look for custom station override, then global default
        int customMin = prefs.getInt("idle_" + stationKey, -1);
        if (customMin > 0) return customMin;

        String[] parts = stationKey.split("\\|");
        if (parts.length > 0) {
            int agMin = prefs.getInt("idle_" + parts[0], -1);
            if (agMin > 0) return agMin;
        }
        return prefs.getInt("global_idleMinutes", 10);
    }

    /* ============================================================
       SYSTEM NOTIFICATIONS (HEADS-UP OVER LOCKSCREEN & SOUND)
       ============================================================ */
    private void sendQualityNotification(String ag, String ch, String machine, String comp, String reading, String type) {
        Intent intent = new Intent(this, MainActivity.class);
        intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(this, (int) System.currentTimeMillis(), intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Uri soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        String cncTag = resolveMachineDisplay(prefs, machine, false);
        if ("--".equals(cncTag)) {
            cncTag = "Machine ID --";
        }

        String title = "🚨 " + type.toUpperCase() + " ALERT - " + cncTag + " (" + ag + " · " + ch + ")";
        String message = "Part " + comp + " measured " + reading + "mm. Immediate inspection required!";

        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            builder = new Notification.Builder(this, CHANNEL_ALERTS_ID);
        } else {
            builder = new Notification.Builder(this);
        }

        builder.setSmallIcon(android.R.drawable.stat_notify_error)
                .setContentTitle(title)
                .setContentText(message)
                .setAutoCancel(true)
                .setSound(soundUri)
                .setContentIntent(pi)
                .setPriority(Notification.PRIORITY_MAX);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN) {
            builder.setStyle(new Notification.BigTextStyle().bigText(message));
        }

        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            nm.notify((int) System.currentTimeMillis(), builder.build());
        }
    }

    private void sendIdleSystemNotification(String ag, String ch, String machine, int elapsedMinutes, int thresholdMinutes) {
        Intent intent = new Intent(this, MainActivity.class);
        intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(this, (int) System.currentTimeMillis(), intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Uri soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        String resolvedMach = resolveMachineDisplay(prefs, machine, false);
        String cncTag = (!"--".equals(resolvedMach)) ? (" (" + resolvedMach + ")") : "";

        String title = "🛑 STATION INACTIVE - " + ag + " · " + ch + cncTag;
        String durText = (elapsedMinutes <= 0)
                ? "less than 1 minute past its " + thresholdMinutes + "m limit"
                : (elapsedMinutes + " minute" + (elapsedMinutes == 1 ? "" : "s") + " (Limit: " + thresholdMinutes + "m)");
        String message = "Station " + ag + " · " + ch + cncTag + " has been idle for " + durText + " without measurements!";

        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            builder = new Notification.Builder(this, CHANNEL_IDLE_ID);
        } else {
            builder = new Notification.Builder(this);
        }

        builder.setSmallIcon(android.R.drawable.stat_notify_more)
                .setContentTitle(title)
                .setContentText(message)
                .setAutoCancel(true)
                .setSound(soundUri)
                .setContentIntent(pi)
                .setPriority(Notification.PRIORITY_MAX);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN) {
            builder.setStyle(new Notification.BigTextStyle().bigText(message));
        }

        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            nm.notify((int) System.currentTimeMillis(), builder.build());
        }
    }

    /* ============================================================
       WAKE DEVICE SCREEN (WAKES PHONE EVEN IF OFF/LOCKED)
       ============================================================ */
    public static void wakeDeviceScreen(Context context) {
        try {
            PowerManager pm = (PowerManager) context.getSystemService(Context.POWER_SERVICE);
            if (pm != null && !pm.isInteractive()) {
                PowerManager.WakeLock screenLock = pm.newWakeLock(
                        PowerManager.FULL_WAKE_LOCK | PowerManager.ACQUIRE_CAUSES_WAKEUP | PowerManager.ON_AFTER_RELEASE,
                        "CherrySPC:UrgentScreenWakeLock"
                );
                screenLock.acquire(8000); // Screen lights up for 8 seconds so operator sees alert!
            }
        } catch (Exception e) {
            Log.e(TAG, "Could not wake screen", e);
        }
    }

    private void vibrateDevice(String type) {
        try {
            Vibrator v = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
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
            Log.e(TAG, "Error vibrating", e);
        }
    }

    /* ============================================================
       NOTIFICATION CHANNELS SETUP
       ============================================================ */
    private void createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm == null) return;

            // 1. Ongoing Sentinel Foreground Channel (Low priority, non-intrusive)
            NotificationChannel sentinelChannel = new NotificationChannel(
                    CHANNEL_SERVICE_ID,
                    "24/7 Plant Sentinel Service",
                    NotificationManager.IMPORTANCE_LOW
            );
            sentinelChannel.setDescription("Keeps machine monitoring active in background even when app is closed");
            sentinelChannel.setShowBadge(false);
            nm.createNotificationChannel(sentinelChannel);

            // 2. Reject & Rework Alerts (High priority, sound, vibration, heads-up)
            NotificationChannel alertChannel = new NotificationChannel(
                    CHANNEL_ALERTS_ID,
                    "Quality Reject & Rework Alerts",
                    NotificationManager.IMPORTANCE_HIGH
            );
            alertChannel.setDescription("Urgent alerts when reading fails quality tolerance");
            alertChannel.enableVibration(true);
            alertChannel.setVibrationPattern(new long[]{0, 500, 200, 500, 200, 800});
            alertChannel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            nm.createNotificationChannel(alertChannel);

            // 3. Station Inactivity Channel (High priority, warning sound)
            NotificationChannel idleChannel = new NotificationChannel(
                    CHANNEL_IDLE_ID,
                    "Station Inactivity Alerts",
                    NotificationManager.IMPORTANCE_HIGH
            );
            idleChannel.setDescription("Alerts when air gauges stop reporting measurements");
            idleChannel.enableVibration(true);
            idleChannel.setVibrationPattern(new long[]{0, 400, 200, 400});
            idleChannel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            nm.createNotificationChannel(idleChannel);
        }
    }

    private Notification createForegroundNotification() {
        Intent intent = new Intent(this, MainActivity.class);
        PendingIntent pi = PendingIntent.getActivity(this, 0, intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            builder = new Notification.Builder(this, CHANNEL_SERVICE_ID);
        } else {
            builder = new Notification.Builder(this);
        }

        builder.setSmallIcon(android.R.drawable.stat_notify_sync)
                .setContentTitle("Cherry SPC 24/7 Sentinel Active")
                .setContentText("Monitoring plant air gauges & machine inactivity in background")
                .setContentIntent(pi)
                .setOngoing(true);

        return builder.build();
    }

    /* ============================================================
       LIGHTWEIGHT HTTP GET UTILITY (Zero External Dependencies)
       ============================================================ */
    private String httpGet(String urlStr) {
        HttpURLConnection conn = null;
        BufferedReader reader = null;
        try {
            URL url = new URL(urlStr);
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(8000);
            conn.setRequestProperty("Accept", "application/json");

            int code = conn.getResponseCode();
            if (code == 200) {
                reader = new BufferedReader(new InputStreamReader(conn.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = reader.readLine()) != null) {
                    sb.append(line);
                }
                return sb.toString();
            }
        } catch (Exception ignored) {
        } finally {
            if (reader != null) {
                try { reader.close(); } catch (Exception ignored) {}
            }
            if (conn != null) {
                conn.disconnect();
            }
        }
        return null;
    }

    private String formatAgId(String raw) {
        if (raw == null || raw.trim().isEmpty()) return "AG-01";
        String s = raw.trim();
        String num = s.replaceAll("\\D", "");
        int n = 1;
        try { if (!num.isEmpty()) n = Integer.parseInt(num); } catch (Exception ignored) {}
        return String.format(Locale.US, "AG-%02d", n);
    }

    private String formatChId(String raw) {
        if (raw == null || raw.trim().isEmpty()) return "CH-01";
        String s = raw.trim();
        String num = s.replaceAll("\\D", "");
        int n = 1;
        try { if (!num.isEmpty()) n = Integer.parseInt(num); } catch (Exception ignored) {}
        return String.format(Locale.US, "CH-%02d", n);
    }

    public static String cleanMachineId(String raw) {
        if (raw == null) return "";
        String s = raw.trim();
        if (s.isEmpty() || "--".equals(s) || "---".equals(s) || "null".equalsIgnoreCase(s) || "undefined".equalsIgnoreCase(s)) {
            return "";
        }
        s = s.replaceFirst("(?i)^(?:MACHINE\\s*ID[\\s:_-]*|MACHINE[\\s:_-]+|M-?ID[\\s:_-]+|CNC[\\s:_-]*(?=\\d)|(?:CNC|MACHINE)[\\s:_-]+)", "").trim();
        if (s.isEmpty() || "--".equals(s) || "---".equals(s) || "null".equalsIgnoreCase(s) || "undefined".equalsIgnoreCase(s)) {
            return "";
        }
        return s;
    }

    public static String resolveMachineDisplay(SharedPreferences prefs, String rawMachine, boolean allowAlreadyFormatted) {
        if (rawMachine == null) return "--";
        String trimmed = rawMachine.trim();
        String clean = cleanMachineId(trimmed);
        if (clean.isEmpty()) return "--";

        if (prefs != null) {
            String masterJson = prefs.getString("machineMasterJson", "");
            if (masterJson != null && !masterJson.trim().isEmpty()) {
                try {
                    JSONObject map = new JSONObject(masterJson);
                    Iterator<String> it1 = map.keys();
                    while (it1.hasNext()) {
                        String k = it1.next();
                        JSONObject e = map.optJSONObject(k);
                        if (e == null) continue;
                        String eId = e.optString("id", k).trim();
                        if (k.equalsIgnoreCase(trimmed) || eId.equalsIgnoreCase(trimmed)) {
                            String name = e.optString("name", "").trim();
                            if (!name.isEmpty()) return name;
                        }
                    }
                    Iterator<String> it2 = map.keys();
                    while (it2.hasNext()) {
                        String k2 = it2.next();
                        JSONObject e2 = map.optJSONObject(k2);
                        if (e2 == null) continue;
                        String c2 = cleanMachineId(e2.optString("id", k2));
                        if (!c2.isEmpty() && c2.equalsIgnoreCase(clean)) {
                            String name2 = e2.optString("name", "").trim();
                            if (!name2.isEmpty()) return name2;
                        }
                    }
                    if (clean.matches("\\d+")) {
                        long targetNum = Long.parseLong(clean);
                        Iterator<String> it3 = map.keys();
                        while (it3.hasNext()) {
                            String k3 = it3.next();
                            JSONObject e3 = map.optJSONObject(k3);
                            if (e3 == null) continue;
                            String c3 = cleanMachineId(e3.optString("id", k3));
                            if (c3.matches("\\d+") && Long.parseLong(c3) == targetNum) {
                                String name3 = e3.optString("name", "").trim();
                                if (!name3.isEmpty()) return name3;
                            }
                        }
                    }
                } catch (Exception ignored) {
                }
            }
        }

        if (allowAlreadyFormatted) {
            if ("Low Cpk".equalsIgnoreCase(trimmed) ||
                trimmed.regionMatches(true, 0, "Machine ID ", 0, "Machine ID ".length()) ||
                !trimmed.matches("(?i)(?:CNC[\\s:_-]*)?\\d+")) {
                return trimmed;
            }
        }

        return "Machine ID " + clean;
    }
}

