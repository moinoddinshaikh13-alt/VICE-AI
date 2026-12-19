package com.viceai.app

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Encrypted, bounded local notification history.
 *
 * The previous release stored a small history as plaintext SharedPreferences.
 * On first read, that legacy value is migrated to AES-GCM and removed only
 * after the encrypted value has been durably committed.
 */
internal object ViceNotificationStore {
    private const val PREFS_NAME = "vice_local_notifications"
    private const val ENCRYPTED_KEY = "items_encrypted"
    private const val LEGACY_KEY = "items"
    private const val KEY_ALIAS = "vice_notification_history_aes_v1"
    private const val MAX_HISTORY = 20
    private const val MAX_LEGACY_BYTES = 128 * 1024
    private const val IV_BYTES = 12

    internal fun encryptPayload(
        plaintext: ByteArray,
        key: SecretKey,
        random: SecureRandom = SecureRandom()
    ): String {
        val iv = ByteArray(IV_BYTES).also(random::nextBytes)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key, GCMParameterSpec(128, iv))
        val encrypted = cipher.doFinal(plaintext)
        return Base64.getEncoder().withoutPadding().encodeToString(iv + encrypted)
    }

    internal fun decryptPayload(encoded: String, key: SecretKey): ByteArray {
        val combined = Base64.getDecoder().decode(encoded)
        require(combined.size > IV_BYTES + 16) { "Encrypted notification history is truncated." }
        val iv = combined.copyOfRange(0, IV_BYTES)
        val ciphertext = combined.copyOfRange(IV_BYTES, combined.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, iv))
        return cipher.doFinal(ciphertext)
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val existing = store.getKey(KEY_ALIAS, null) as? SecretKey
        if (existing != null) return existing
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
        return generator.generateKey()
    }

    private fun preferences(context: Context): SharedPreferences =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private fun readEntries(prefs: SharedPreferences): JSONArray {
        val encrypted = prefs.getString(ENCRYPTED_KEY, null)
        if (encrypted != null) {
            val plaintext = decryptPayload(encrypted, key())
            if (prefs.contains(LEGACY_KEY) && !prefs.edit().remove(LEGACY_KEY).commit()) {
                throw IllegalStateException("Legacy plaintext notification history could not be removed.")
            }
            return JSONArray(String(plaintext, StandardCharsets.UTF_8))
        }

        val legacy = prefs.getString(LEGACY_KEY, null) ?: return JSONArray()
        require(legacy.toByteArray(StandardCharsets.UTF_8).size <= MAX_LEGACY_BYTES) {
            "Legacy notification history exceeds the migration safety limit."
        }
        val old = JSONArray(legacy)
        val migrated = JSONArray()
        for (index in 0 until minOf(old.length(), MAX_HISTORY)) {
            migrated.put(old.getJSONObject(index))
        }
        val encryptedMigration = encryptPayload(
            migrated.toString().toByteArray(StandardCharsets.UTF_8), key()
        )
        // Commit encrypted content before deleting the old plaintext value.
        if (!prefs.edit().putString(ENCRYPTED_KEY, encryptedMigration)
                .remove(LEGACY_KEY).commit()) {
            throw IllegalStateException("Encrypted notification history migration could not be committed.")
        }
        return migrated
    }

    fun list(context: Context): List<JSONObject> {
        val entries = readEntries(preferences(context))
        return (0 until entries.length()).map { entries.getJSONObject(it) }
    }

    fun append(context: Context, packageName: String, title: String, body: String, timestamp: Long) {
        val prefs = preferences(context)
        val old = readEntries(prefs)
        val next = JSONArray()
        next.put(
            JSONObject()
                .put("package", packageName.take(120))
                .put("title", title.take(160))
                .put("text", body.take(500))
                .put("time", timestamp)
        )
        for (index in 0 until minOf(old.length(), MAX_HISTORY - 1)) {
            next.put(old.getJSONObject(index))
        }
        val encrypted = encryptPayload(next.toString().toByteArray(StandardCharsets.UTF_8), key())
        if (!prefs.edit().putString(ENCRYPTED_KEY, encrypted).remove(LEGACY_KEY).commit()) {
            throw IllegalStateException("Encrypted notification history could not be saved.")
        }
    }

    fun clear(context: Context) {
        if (!preferences(context).edit().remove(ENCRYPTED_KEY).remove(LEGACY_KEY).commit()) {
            throw IllegalStateException("Notification history could not be cleared.")
        }
    }
}
