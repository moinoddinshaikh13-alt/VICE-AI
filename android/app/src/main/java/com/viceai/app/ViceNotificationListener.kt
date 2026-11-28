package com.viceai.app

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import org.json.JSONArray
import org.json.JSONObject

/** Optional, user-enabled local notification mirror. It never forwards notification content to the PC. */
class ViceNotificationListener : NotificationListenerService() {
    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        if (sbn == null || sbn.packageName == packageName) return
        val extras = sbn.notification.extras
        val title = extras.getCharSequence("android.title")?.toString()?.take(160).orEmpty()
        val body = extras.getCharSequence("android.text")?.toString()?.take(500).orEmpty()
        if (title.isBlank() && body.isBlank()) return
        val prefs = getSharedPreferences("vice_local_notifications", MODE_PRIVATE)
        val old = try { JSONArray(prefs.getString("items", "[]")) } catch (_: Exception) { JSONArray() }
        val next = JSONArray()
        next.put(JSONObject().put("package", sbn.packageName.take(120))
            .put("title", title).put("text", body).put("time", sbn.postTime))
        for (i in 0 until minOf(old.length(), 19)) next.put(old.getJSONObject(i))
        prefs.edit().putString("items", next.toString()).apply()
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification?) { }
}
