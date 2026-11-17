package com.cherry.spc;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.util.Log;

/**
 * Automatically launches the Cherry SPC 24/7 Plant Sentinel Service
 * whenever the phone or plant tablet boots up / powers on.
 */
public class BootReceiver extends BroadcastReceiver {

    private static final String TAG = "CherrySPC_Boot";

    @Override
    public void onReceive(Context context, Intent intent) {
        String action = intent != null ? intent.getAction() : null;
        Log.i(TAG, "BootReceiver received action: " + action);

        if (Intent.ACTION_BOOT_COMPLETED.equals(action)
                || "android.intent.action.QUICKBOOT_POWERON".equals(action)
                || "com.htc.intent.action.QUICKBOOT_POWERON".equals(action)
                || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)) {

            try {
                Intent serviceIntent = new Intent(context, PlantMonitorService.class);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    context.startForegroundService(serviceIntent);
                } else {
                    context.startService(serviceIntent);
                }
                Log.i(TAG, "Successfully started PlantMonitorService on device boot.");
            } catch (Exception e) {
                Log.e(TAG, "Failed to start PlantMonitorService on boot", e);
            }
        }
    }
}

