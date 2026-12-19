package com.viceai.app

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log

/** Optional, user-enabled local notification mirror. Content is encrypted on-device and never forwarded to the PC. */
class ViceNotificationListener : NotificationListenerService() {
    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        if (sbn == null || sbn.packageName == packageName) return
        val extras = sbn.notification.extras
        val title = extras.getCharSequence("android.title")?.toString()?.take(160).orEmpty()
        val body = extras.getCharSequence("android.text")?.toString()?.take(500).orEmpty()
        if (title.isBlank() && body.isBlank()) return
        try {
            ViceNotificationStore.append(this, sbn.packageName, title, body, sbn.postTime)
        } catch (error: Exception) {
            // Do not log notification content or exception messages.
            Log.w("VICE", "Local notification encryption failed (${error.javaClass.simpleName}).")
        }
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification?) { }
}
