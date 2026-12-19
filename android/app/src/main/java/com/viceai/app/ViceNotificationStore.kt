package com.viceai.app

import android.content.Context
import android.content.SharedPreferences
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.nio.charset.StandardCharsets
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.PublicKey
import java.security.SecureRandom
import java.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.OAEPParameterSpec
import javax.crypto.spec.PSource
import javax.crypto.spec.SecretKeySpec
import java.security.spec.MGF1ParameterSpec

/**
 * Encrypted, bounded local notification history.
 *
 * Each notification is encrypted with a fresh AES-GCM key. That short-lived
 * key is wrapped with an Android Keystore RSA public key, so the listener can
 * append while the app is in the background without using the private key.
 * The matching RSA private key requires strong biometric authentication for
 * decryption. Notification content is never forwarded to the PC.
 *
 * Older AES-GCM and plaintext SharedPreferences formats are migrated only
 * after the new encrypted representation has been committed successfully.
 */
internal object ViceNotificationStore {
    private const val PREFS_NAME = "vice_local_notifications"
    private const val ENCRYPTED_KEY = "items_encrypted"
    private const val LEGACY_KEY = "items"
    private const val LEGACY_AES_KEY_ALIAS = "vice_notification_history_aes_v1"
    private const val RSA_KEY_ALIAS = "vice_notification_history_rsa_v2"
    private const val RSA_PREFIX = "rsa-v2:"
    private const val MAX_HISTORY = 20
    private const val MAX_HISTORY_BYTES = 128 * 1024
    private const val MAX_LEGACY_BYTES = 128 * 1024
    private const val IV_BYTES = 12
    private const val AUTH_WINDOW_SECONDS = 60
    private val OAEP_PARAMETERS = OAEPParameterSpec(
        "SHA-256", "MGF1", MGF1ParameterSpec.SHA1, PSource.PSpecified.DEFAULT
    )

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

    internal data class EncryptedRecord(
        val version: Int,
        val wrappedKey: String,
        val iv: String,
        val ciphertext: String
    ) {
        fun toJson(): JSONObject = JSONObject()
            .put("version", version)
            .put("key", wrappedKey)
            .put("iv", iv)
            .put("data", ciphertext)

        companion object {
            fun fromJson(record: JSONObject): EncryptedRecord = EncryptedRecord(
                version = record.optInt("version", -1),
                wrappedKey = record.optString("key", ""),
                iv = record.optString("iv", ""),
                ciphertext = record.optString("data", "")
            )
        }
    }

    internal fun encryptRecord(
        plaintext: ByteArray,
        publicKey: PublicKey,
        random: SecureRandom = SecureRandom()
    ): EncryptedRecord {
        require(plaintext.isNotEmpty() && plaintext.size <= 4096) {
            "Notification record size is outside the supported limit."
        }
        val dataKeyGenerator = KeyGenerator.getInstance("AES")
        dataKeyGenerator.init(256, random)
        val dataKey = dataKeyGenerator.generateKey()
        val iv = ByteArray(IV_BYTES).also(random::nextBytes)
        val contentCipher = Cipher.getInstance("AES/GCM/NoPadding")
        contentCipher.init(Cipher.ENCRYPT_MODE, dataKey, GCMParameterSpec(128, iv))
        val ciphertext = contentCipher.doFinal(plaintext)

        val wrappingCipher = Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding")
        wrappingCipher.init(Cipher.ENCRYPT_MODE, publicKey, OAEP_PARAMETERS, random)
        val wrappedKey = wrappingCipher.doFinal(dataKey.encoded)
        return EncryptedRecord(
            version = 2,
            wrappedKey = Base64.getEncoder().withoutPadding().encodeToString(wrappedKey),
            iv = Base64.getEncoder().withoutPadding().encodeToString(iv),
            ciphertext = Base64.getEncoder().withoutPadding().encodeToString(ciphertext)
        )
    }

    internal fun decryptRecord(record: EncryptedRecord, rsaCipher: Cipher): ByteArray {
        require(record.version == 2) {
            "Unsupported encrypted notification record version."
        }
        val wrappedKey = Base64.getDecoder().decode(record.wrappedKey)
        val iv = Base64.getDecoder().decode(record.iv)
        val ciphertext = Base64.getDecoder().decode(record.ciphertext)
        require(wrappedKey.isNotEmpty() && iv.size == IV_BYTES && ciphertext.size > 16) {
            "Encrypted notification record is malformed."
        }
        val rawKey = rsaCipher.doFinal(wrappedKey)
        require(rawKey.size == 32) { "Encrypted notification data key is invalid." }
        val dataKey = SecretKeySpec(rawKey, "AES")
        val contentCipher = Cipher.getInstance("AES/GCM/NoPadding")
        contentCipher.init(Cipher.DECRYPT_MODE, dataKey, GCMParameterSpec(128, iv))
        return contentCipher.doFinal(ciphertext)
    }

    private fun rsaCipher(mode: Int, key: java.security.Key): Cipher {
        return Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding").apply {
            init(mode, key, OAEP_PARAMETERS)
        }
    }

    private fun notificationKeyPair(): KeyPair {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val publicKey = store.getCertificate(RSA_KEY_ALIAS)?.publicKey
        val privateKey = store.getKey(RSA_KEY_ALIAS, null) as? PrivateKey
        if (publicKey != null && privateKey != null) {
            return KeyPair(publicKey, privateKey)
        }
        if (store.containsAlias(RSA_KEY_ALIAS)) {
            throw IllegalStateException("Biometric notification key is incomplete; existing history was preserved.")
        }

        val generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_RSA, "AndroidKeyStore")
        val builder = KeyGenParameterSpec.Builder(
            RSA_KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        )
            .setDigests(KeyProperties.DIGEST_SHA256, KeyProperties.DIGEST_SHA1)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_RSA_OAEP)
            .setKeySize(3072)
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            builder.setUserAuthenticationParameters(
                AUTH_WINDOW_SECONDS,
                KeyProperties.AUTH_BIOMETRIC_STRONG
            )
        } else {
            @Suppress("DEPRECATION")
            builder.setUserAuthenticationValidityDurationSeconds(AUTH_WINDOW_SECONDS)
        }
        generator.initialize(builder.build())
        return generator.generateKeyPair()
    }

    /** Create a cipher to pass to BiometricPrompt.CryptoObject before viewing history. */
    fun createDecryptionCipher(context: Context): Cipher {
        // Context is accepted to keep the call site explicit about the protected
        // local store; the key itself is scoped to this app's Android Keystore.
        context.applicationContext
        return rsaCipher(Cipher.DECRYPT_MODE, notificationKeyPair().private)
    }

    private fun legacyAesKey(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val existing = store.getKey(LEGACY_AES_KEY_ALIAS, null) as? SecretKey
        if (existing != null) return existing
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                LEGACY_AES_KEY_ALIAS,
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

    private fun encodeRecords(records: JSONArray): String {
        val encoded = RSA_PREFIX + Base64.getEncoder().withoutPadding().encodeToString(
            records.toString().toByteArray(StandardCharsets.UTF_8)
        )
        require(encoded.toByteArray(StandardCharsets.UTF_8).size <= MAX_HISTORY_BYTES) {
            "Encrypted notification history exceeds the supported size limit."
        }
        return encoded
    }

    private fun persistRecords(prefs: SharedPreferences, records: JSONArray) {
        val encoded = encodeRecords(records)
        if (!prefs.edit().putString(ENCRYPTED_KEY, encoded).remove(LEGACY_KEY).commit()) {
            throw IllegalStateException("Encrypted notification history could not be committed.")
        }
    }

    private fun encryptEntries(entries: JSONArray): JSONArray {
        val publicKey = notificationKeyPair().public
        val encrypted = JSONArray()
        for (index in 0 until minOf(entries.length(), MAX_HISTORY)) {
            val entry = entries.getJSONObject(index)
            encrypted.put(
                encryptRecord(entry.toString().toByteArray(StandardCharsets.UTF_8), publicKey).toJson()
            )
        }
        return encrypted
    }

    private fun readEncryptedRecords(prefs: SharedPreferences): JSONArray {
        val stored = prefs.getString(ENCRYPTED_KEY, null)
        if (stored != null && stored.startsWith(RSA_PREFIX)) {
            require(stored.toByteArray(StandardCharsets.UTF_8).size <= MAX_HISTORY_BYTES) {
                "Encrypted notification history exceeds the supported size limit."
            }
            val raw = Base64.getDecoder().decode(stored.removePrefix(RSA_PREFIX))
            val records = JSONArray(String(raw, StandardCharsets.UTF_8))
            require(records.length() <= MAX_HISTORY) {
                "Encrypted notification history exceeds the supported entry limit."
            }
            return records
        }

        if (stored != null) {
            // Legacy AES-GCM history is migrated without weakening the new key:
            // decrypt with the old app key, then wrap each entry for biometric
            // private-key decryption. Commit before removing the legacy AES key.
            val plaintext = decryptPayload(stored, legacyAesKey())
            val legacyEntries = JSONArray(String(plaintext, StandardCharsets.UTF_8))
            val migrated = encryptEntries(legacyEntries)
            persistRecords(prefs, migrated)
            KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
                .deleteEntry(LEGACY_AES_KEY_ALIAS)
            return migrated
        }

        val legacy = prefs.getString(LEGACY_KEY, null) ?: return JSONArray()
        require(legacy.toByteArray(StandardCharsets.UTF_8).size <= MAX_LEGACY_BYTES) {
            "Legacy notification history exceeds the migration safety limit."
        }
        val old = JSONArray(legacy)
        val migrated = encryptEntries(old)
        // Commit encrypted records before deleting the old plaintext value.
        persistRecords(prefs, migrated)
        return migrated
    }

    fun list(context: Context, authenticatedCipher: Cipher): List<JSONObject> {
        val records = readEncryptedRecords(preferences(context))
        if (records.length() == 0) return emptyList()
        val privateKey = notificationKeyPair().private
        return (0 until records.length()).map { index ->
            // The first cipher is the CryptoObject authenticated by BiometricPrompt.
            // Further operations are allowed only during the short Keystore auth window.
            val cipher = if (index == 0) authenticatedCipher else rsaCipher(
                Cipher.DECRYPT_MODE, privateKey
            )
            val plaintext = decryptRecord(EncryptedRecord.fromJson(records.getJSONObject(index)), cipher)
            JSONObject(String(plaintext, StandardCharsets.UTF_8))
        }
    }

    fun append(context: Context, packageName: String, title: String, body: String, timestamp: Long) {
        val prefs = preferences(context)
        // Appending needs only the public key; background listener work never
        // decrypts existing notification contents or prompts for authentication.
        val old = readEncryptedRecords(prefs)
        val record = JSONObject()
            .put("package", packageName.take(120))
            .put("title", title.take(160))
            .put("text", body.take(500))
            .put("time", timestamp)
        val next = JSONArray().put(
            encryptRecord(record.toString().toByteArray(StandardCharsets.UTF_8), notificationKeyPair().public).toJson()
        )
        for (index in 0 until minOf(old.length(), MAX_HISTORY - 1)) {
            next.put(old.getJSONObject(index))
        }
        persistRecords(prefs, next)
    }

    fun clear(context: Context) {
        if (!preferences(context).edit().remove(ENCRYPTED_KEY).remove(LEGACY_KEY).commit()) {
            throw IllegalStateException("Notification history could not be cleared.")
        }
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        store.deleteEntry(LEGACY_AES_KEY_ALIAS)
        store.deleteEntry(RSA_KEY_ALIAS)
    }
}
