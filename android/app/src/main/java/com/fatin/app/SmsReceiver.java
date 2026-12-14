package com.fatin.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Telephony;
import android.telephony.SmsMessage;
import android.util.Log;

/**
 * Reads incoming SMS directly (RECEIVE_SMS), so a scam SMS is caught even when the
 * messaging app hides its notification text. The check runs on the phone; nothing is
 * stored or sent. If the notification listener sees the same SMS, FatinApp dedupes it.
 *
 * Note: Google Play only allows SMS permissions for default SMS apps or approved use
 * cases. For Play distribution this receiver would be removed and the notification
 * listener alone used; for the demo build (side-loaded APK) it is fine.
 */
public class SmsReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (!Telephony.Sms.Intents.SMS_RECEIVED_ACTION.equals(intent.getAction())) return;
        SmsMessage[] parts = Telephony.Sms.Intents.getMessagesFromIntent(intent);
        if (parts == null || parts.length == 0) return;
        StringBuilder body = new StringBuilder();
        String from = null;
        for (SmsMessage p : parts) {
            if (p == null) continue;
            if (from == null) from = p.getDisplayOriginatingAddress();
            if (p.getMessageBody() != null) body.append(p.getMessageBody());
        }
        final String text = body.toString();
        final String source = "SMS" + (from == null ? "" : " (" + from + ")");
        final String sender = from;
        final Context app = context.getApplicationContext();
        final PendingResult pending = goAsync();
        new Thread(() -> {
            try {
                FatinApp.checkIncoming(app, source, text, false, "sms", sender);
            } catch (Exception e) {
                Log.e("Fatin", "sms check failed", e);
            } finally {
                pending.finish();
            }
        }).start();
    }
}
