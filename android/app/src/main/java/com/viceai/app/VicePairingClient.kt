package com.viceai.app

import android.content.Context
import android.os.Build
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import androidx.biometric.BiometricManager
import org.json.JSONObject
import org.json.JSONArray
import android.content.ContentResolver
import android.net.Uri
import java.io.ByteArrayOutputStream
import java.net.URL
import java.security.KeyStore
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.spec.GCMParameterSpec
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManager
import javax.net.ssl.X509TrustManager
import java.security.cert.X509Certificate

data class PairedDevice(val deviceId: String, val deviceName: String)
data class ViceRemoteAction(
    val actionId: String,
    val fingerprint: String,
    val app: String,
    val description: String,
    val stepUpChallenge: String
)
data class ViceSharedFile(val fileId: String, val name: String, val bytes: Long)

internal object ViceStepUpMessage {
    fun build(deviceId: String, actionId: String, fingerprint: String, challenge: String): ByteArray {
        return ("VICE-STEP-UP-V1\n" + deviceId + "\n" + actionId + "\n" +
            fingerprint + "\n" + challenge).toByteArray(Charsets.UTF_8)
    }
}

internal object ViceCertificatePin {
    fun normalize(fingerprint: String): String {
        val normalized = fingerprint.replace(":", "").lowercase()
        require(normalized.matches(Regex("[0-9a-f]{64}"))) {
            "TLS fingerprint must be 64 hexadecimal characters."
        }
        return normalized
    }

    fun verify(actualFingerprint: String, expectedFingerprint: String) {
        val actual = normalize(actualFingerprint)
        val expected = normalize(expectedFingerprint)
        if (!MessageDigest.isEqual(
                actual.toByteArray(Charsets.US_ASCII),
                expected.toByteArray(Charsets.US_ASCII)
            )) {
            throw java.security.cert.CertificateException("VICE TLS certificate fingerprint mismatch.")
        }
    }
}

class VicePairingClient(private val context: Context) {
    private val prefs = context.getSharedPreferences("vice_secure_pairing", Context.MODE_PRIVATE)
    private val alias = "vice_pairing_keystore_v1"
    private val stepUpAlias = "vice_step_up_signing_v1"

    private fun key(): java.security.Key {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val existing = store.getKey(alias, null)
        if (existing != null) return existing
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                alias,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            ).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build()
        )
        return generator.generateKey()
    }

    private fun stepUpKeyPair(createIfMissing: Boolean): KeyPair {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        try {
            val privateKey = store.getKey(stepUpAlias, null) as? PrivateKey
            val certificate = store.getCertificate(stepUpAlias)
            if (privateKey != null && certificate != null) {
                return KeyPair(certificate.publicKey, privateKey)
            }
        } catch (error: KeyPermanentlyInvalidatedException) {
            throw IllegalStateException(
                "This phone's biometric enrollment changed. Revoke/unpair it on the PC, then pair again.",
                error
            )
        }
        if (!createIfMissing) {
            throw IllegalStateException("The biometric signing key is missing. Revoke this phone and pair it again.")
        }
        val generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")
        val builder = KeyGenParameterSpec.Builder(stepUpAlias, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            builder.setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG)
        } else {
            builder.setUserAuthenticationValidityDurationSeconds(-1)
        }
        generator.initialize(builder.build())
        return generator.generateKeyPair()
    }

    fun prepareStepUpSignature(action: ViceRemoteAction): Signature {
        val deviceId = prefs.getString("device_id", null)
            ?: throw IllegalStateException("This phone is not paired.")
        val pair = stepUpKeyPair(createIfMissing = false)
        val signature = Signature.getInstance("SHA256withECDSA")
        try {
            signature.initSign(pair.private)
        } catch (error: KeyPermanentlyInvalidatedException) {
            throw IllegalStateException(
                "This phone's biometric enrollment changed. Revoke/unpair it on the PC, then pair again.",
                error
            )
        }
        signature.update(
            ViceStepUpMessage.build(
                deviceId, action.actionId, action.fingerprint, action.stepUpChallenge
            )
        )
        return signature
    }

    private fun saveToken(token: String) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val encrypted = cipher.doFinal(token.toByteArray(Charsets.UTF_8))
        val iv = cipher.iv
        val combined = iv + encrypted
        val encoded = android.util.Base64.encodeToString(combined, android.util.Base64.NO_WRAP)
        prefs.edit().putString("token", encoded).apply()
    }

    private fun loadToken(): String? {
        val encoded = prefs.getString("token", null) ?: return null
        return try {
            val all = android.util.Base64.decode(encoded, android.util.Base64.NO_WRAP)
            val iv = all.copyOfRange(0, 12)
            val ciphertext = all.copyOfRange(12, all.size)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
            String(cipher.doFinal(ciphertext), Charsets.UTF_8)
        } catch (_: Exception) {
            null
        }
    }

    private fun pinnedConnection(url: String, fingerprint: String): HttpsURLConnection {
        val expected = ViceCertificatePin.normalize(fingerprint)
        val trust = object : X509TrustManager {
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {
                throw java.security.cert.CertificateException("Client certificates are not used.")
            }
            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                if (chain.isEmpty()) throw java.security.cert.CertificateException("Server certificate missing.")
                // Pinning authenticates the exact certificate; also enforce its validity dates.
                chain[0].checkValidity()
                val actual = MessageDigest.getInstance("SHA-256")
                    .digest(chain[0].encoded).joinToString("") { "%02x".format(it) }
                ViceCertificatePin.verify(actual, expected)
            }
        }
        val ssl = SSLContext.getInstance("TLS")
        ssl.init(null, arrayOf<TrustManager>(trust), SecureRandom())
        return (URL(url).openConnection() as HttpsURLConnection).apply {
            sslSocketFactory = ssl.socketFactory
            // Hostname verification is replaced by exact SHA-256 certificate pin validation above.
            hostnameVerifier = javax.net.ssl.HostnameVerifier { _, _ -> true }
            connectTimeout = 8000
            readTimeout = 10000
            instanceFollowRedirects = false
            setRequestProperty("Cache-Control", "no-store")
        }
    }

    fun pair(baseUrl: String, fingerprint: String, code: String, deviceName: String): PairedDevice {
        require(code.matches(Regex("[0-9]{8}"))) { "Enter the 8-digit pairing code shown on the PC." }
        val biometricStatus = BiometricManager.from(context).canAuthenticate(
            BiometricManager.Authenticators.BIOMETRIC_STRONG
        )
        check(biometricStatus == BiometricManager.BIOMETRIC_SUCCESS) {
            "Set up a strong fingerprint or face biometric on this phone before pairing VICE."
        }
        val stepUpKeyPair = stepUpKeyPair(createIfMissing = true)
        val publicKey = android.util.Base64.encodeToString(
            stepUpKeyPair.public.encoded, android.util.Base64.NO_WRAP
        )
        val base = normalizeBase(baseUrl)
        val connection = pinnedConnection("$base/v1/pair", fingerprint)
        connection.requestMethod = "POST"
        connection.doOutput = true
        connection.setRequestProperty("Content-Type", "application/json")
        val body = JSONObject()
            .put("code", code)
            .put("device_name", deviceName)
            .put("step_up_public_key", publicKey)
            .toString().toByteArray()
        connection.outputStream.use { it.write(body) }
        val status = connection.responseCode
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val result = stream.bufferedReader().use { JSONObject(it.readText()) }
        connection.disconnect()
        if (status !in 200..299) throw IllegalStateException(result.optString("error", "Pairing failed."))
        val token = result.getString("token")
        val deviceId = result.getString("device_id")
        saveToken(token)
        prefs.edit().putString("base_url", base).putString("fingerprint", fingerprint)
            .putString("device_id", deviceId).putString("device_name", deviceName).apply()
        return PairedDevice(deviceId, deviceName)
    }

    private fun signedRequest(
        method: String,
        path: String,
        body: ByteArray,
        contentType: String? = null,
        extraHeaders: Map<String, String> = emptyMap(),
        readTimeoutMs: Int = 10000
    ): JSONObject {
        val base = prefs.getString("base_url", null) ?: throw IllegalStateException("This phone is not paired.")
        val fingerprint = prefs.getString("fingerprint", null) ?: throw IllegalStateException("Missing TLS pin.")
        val deviceId = prefs.getString("device_id", null) ?: throw IllegalStateException("Missing device ID.")
        val token = loadToken() ?: throw IllegalStateException("Secure token is unavailable. Pair this phone again.")
        val timestamp = System.currentTimeMillis() / 1000L
        val nonceBytes = ByteArray(24).also { SecureRandom().nextBytes(it) }
        val nonce = android.util.Base64.encodeToString(nonceBytes, android.util.Base64.NO_WRAP)
        val signature = ViceRequestSigning.signature(
            token, method, path, timestamp, nonce, body
        )
        val connection = pinnedConnection("$base$path", fingerprint)
        connection.requestMethod = method
        connection.setRequestProperty("X-Vice-Device", deviceId)
        connection.setRequestProperty("X-Vice-Token", token)
        connection.setRequestProperty("X-Vice-Timestamp", timestamp.toString())
        connection.setRequestProperty("X-Vice-Nonce", nonce)
        connection.setRequestProperty("X-Vice-Signature", signature)
        connection.setRequestProperty("Cache-Control", "no-store")
        if (contentType != null) connection.setRequestProperty("Content-Type", contentType)
        connection.readTimeout = readTimeoutMs.coerceIn(1000, 240000)
        extraHeaders.forEach { (key, value) -> connection.setRequestProperty(key, value) }
        if (method != "GET") {
            connection.doOutput = true
            connection.setFixedLengthStreamingMode(body.size)
            connection.outputStream.use { it.write(body) }
        }
        val status = connection.responseCode
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val result = stream?.bufferedReader()?.use { JSONObject(it.readText()) }
            ?: JSONObject().put("error", "No response body")
        connection.disconnect()
        if (status !in 200..299) throw IllegalStateException(result.optString("detail", result.optString("error", "Request rejected.")))
        return result
    }

    fun sendChat(message: String): String {
        val value = message.trim()
        require(value.isNotEmpty() && value.length <= 4000) { "Message must contain 1 to 4000 characters." }
        val body = JSONObject().put("message", value).toString().toByteArray(Charsets.UTF_8)
        val result = signedRequest("POST", "/v1/chat", body, "application/json", readTimeoutMs = 200000)
        require(result.optBoolean("actions_executed", false).not()) { "Unexpected action response; no action should be executed by chat." }
        return result.optString("answer", "No answer returned.")
    }

    fun listApps(): List<String> {
        val result = signedRequest("GET", "/v1/apps", ByteArray(0))
        val array = result.optJSONArray("apps") ?: JSONArray()
        return (0 until array.length()).map { array.getString(it) }
    }

    fun pcSystemReport(): String {
        val result = signedRequest("GET", "/v1/system", ByteArray(0))
        return result.optString("report", "No system report returned.")
    }

    fun pcStorageReport(): String {
        val result = signedRequest("GET", "/v1/storage", ByteArray(0))
        return result.optString("report", "No storage report returned.")
    }

    fun proposeOpen(app: String): ViceRemoteAction {
        val body = JSONObject().put("operation", "open_app").put("app", app)
            .toString().toByteArray(Charsets.UTF_8)
        val result = signedRequest("POST", "/v1/action/propose", body, "application/json")
        return ViceRemoteAction(
            result.getString("action_id"),
            result.getString("fingerprint"),
            result.getString("app"),
            result.getString("description"),
            result.getString("step_up_challenge")
        )
    }

    fun approveAction(action: ViceRemoteAction, stepUpSignature: String): String {
        require(stepUpSignature.isNotBlank() && stepUpSignature.length <= 2048) {
            "Biometric step-up signature is invalid."
        }
        val body = JSONObject().put("action_id", action.actionId)
            .put("fingerprint", action.fingerprint)
            .put("step_up_signature", stepUpSignature)
            .toString().toByteArray(Charsets.UTF_8)
        val result = signedRequest("POST", "/v1/action/approve", body, "application/json")
        return result.optString("result", "Action completed.")
    }

    fun rejectAction(action: ViceRemoteAction): String {
        val body = JSONObject().put("action_id", action.actionId)
            .toString().toByteArray(Charsets.UTF_8)
        val result = signedRequest("POST", "/v1/action/reject", body, "application/json")
        return result.optString("message", "Action rejected.")
    }

    fun emergencyStop(): String {
        val result = signedRequest("POST", "/v1/emergency/stop", "{}".toByteArray(Charsets.UTF_8), "application/json")
        return result.optString("message", "Emergency stop active.")
    }

    fun resumeCompanion(): String {
        val result = signedRequest("POST", "/v1/emergency/resume", "{}".toByteArray(Charsets.UTF_8), "application/json")
        return result.optString("message", "Companion resumed.")
    }

    fun uploadFile(resolver: ContentResolver, uri: Uri, displayName: String): String {
        val safeName = displayName.replace(Regex("[^A-Za-z0-9._ -]+"), "_")
            .trim(' ', '.').take(120)
        require(safeName.isNotBlank() && safeName !in setOf(".", "..")) { "Invalid file name." }
        val output = ByteArrayOutputStream()
        resolver.openInputStream(uri)?.use { input ->
            val buffer = ByteArray(64 * 1024)
            var total = 0
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                total += read
                require(total <= 25 * 1024 * 1024) { "File exceeds the 25 MB upload limit." }
                output.write(buffer, 0, read)
            }
        } ?: throw IllegalStateException("Cannot open the selected file.")
        val bytes = output.toByteArray()
        require(bytes.isNotEmpty()) { "Empty files are not accepted." }
        val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
            .joinToString("") { "%02x".format(it) }
        val result = signedRequest(
            "POST", "/v1/transfers/upload", bytes, "application/octet-stream",
            mapOf("X-Vice-Filename" to safeName, "X-Vice-SHA256" to digest)
        )
        return "Transferred ${result.optString("filename")} (${result.optLong("bytes")} bytes). SHA-256 verified. Saved in Documents/ViceTransfers on the PC."
    }

    fun listSharedFiles(): List<ViceSharedFile> {
        val result = signedRequest("GET", "/v1/transfers/list", ByteArray(0))
        val array = result.optJSONArray("files") ?: JSONArray()
        return (0 until array.length()).map { i ->
            val item = array.getJSONObject(i)
            ViceSharedFile(item.getString("file_id"), item.getString("name"), item.getLong("bytes"))
        }
    }

    fun downloadSharedFile(file: ViceSharedFile): String {
        require(file.fileId.matches(Regex("[0-9a-f]{32}"))) { "Invalid shared file ID." }
        val base = prefs.getString("base_url", null) ?: throw IllegalStateException("This phone is not paired.")
        val fingerprint = prefs.getString("fingerprint", null) ?: throw IllegalStateException("Missing TLS pin.")
        val deviceId = prefs.getString("device_id", null) ?: throw IllegalStateException("Missing device ID.")
        val token = loadToken() ?: throw IllegalStateException("Secure token is unavailable.")
        val path = "/v1/transfers/download/${file.fileId}"
        val timestamp = System.currentTimeMillis() / 1000L
        val nonce = android.util.Base64.encodeToString(ByteArray(24).also { SecureRandom().nextBytes(it) }, android.util.Base64.NO_WRAP)
        val signature = ViceRequestSigning.signature(
            token, "GET", path, timestamp, nonce, ByteArray(0)
        )
        val connection = pinnedConnection("$base$path", fingerprint)
        connection.requestMethod = "GET"
        connection.setRequestProperty("X-Vice-Device", deviceId)
        connection.setRequestProperty("X-Vice-Token", token)
        connection.setRequestProperty("X-Vice-Timestamp", timestamp.toString())
        connection.setRequestProperty("X-Vice-Nonce", nonce)
        connection.setRequestProperty("X-Vice-Signature", signature)
        val status = connection.responseCode
        if (status !in 200..299) {
            val error = connection.errorStream?.bufferedReader()?.use { it.readText() } ?: "Download rejected."
            connection.disconnect()
            throw IllegalStateException(error.take(240))
        }
        val bytes = connection.inputStream.use { input ->
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(64 * 1024)
            var total = 0
            while (true) {
                val n = input.read(buffer)
                if (n < 0) break
                total += n
                require(total <= 25 * 1024 * 1024) { "Download exceeds 25 MB." }
                out.write(buffer, 0, n)
            }
            out.toByteArray()
        }
        val expected = connection.getHeaderField("X-Vice-SHA256") ?: ""
        val actual = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
        connection.disconnect()
        require(expected == actual) { "Downloaded file failed SHA-256 verification." }
        val safeName = file.name.replace(Regex("[^A-Za-z0-9._ -]+"), "_").trim(' ', '.').take(120)
        require(safeName.isNotBlank()) { "Invalid downloaded filename." }
        val dir = java.io.File(context.filesDir, "ViceDownloads")
        require(dir.exists() || dir.mkdirs()) { "Cannot create download folder." }
        val target = java.io.File(dir, safeName)
        require(!target.exists()) { "A file with this name already exists. Rename or move the existing file first." }
        val temp = java.io.File(dir, ".${java.util.UUID.randomUUID()}.part")
        try {
            temp.outputStream().use { it.write(bytes); it.fd.sync() }
            require(temp.renameTo(target)) { "Could not safely place downloaded file." }
        } finally { temp.delete() }
        return "Downloaded ${target.name} (${bytes.size} bytes), SHA-256 verified. App-private path: ${target.absolutePath}"
    }

    fun ping(): String {
        val base = prefs.getString("base_url", null) ?: throw IllegalStateException("This phone is not paired.")
        val fingerprint = prefs.getString("fingerprint", null) ?: throw IllegalStateException("Missing TLS pin.")
        val deviceId = prefs.getString("device_id", null) ?: throw IllegalStateException("Missing device ID.")
        val token = loadToken() ?: throw IllegalStateException("Secure token is unavailable. Pair this phone again.")
        val path = "/v1/ping"
        val timestamp = System.currentTimeMillis() / 1000L
        val nonceBytes = ByteArray(24).also { SecureRandom().nextBytes(it) }
        val nonce = android.util.Base64.encodeToString(nonceBytes, android.util.Base64.NO_WRAP)
        val signature = ViceRequestSigning.signature(
            token, "GET", path, timestamp, nonce, ByteArray(0)
        )
        val connection = pinnedConnection("$base$path", fingerprint)
        connection.requestMethod = "GET"
        connection.setRequestProperty("X-Vice-Device", deviceId)
        connection.setRequestProperty("X-Vice-Token", token)
        connection.setRequestProperty("X-Vice-Timestamp", timestamp.toString())
        connection.setRequestProperty("X-Vice-Nonce", nonce)
        connection.setRequestProperty("X-Vice-Signature", signature)
        val status = connection.responseCode
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val result = stream.bufferedReader().use { JSONObject(it.readText()) }
        connection.disconnect()
        if (status !in 200..299) throw IllegalStateException(result.optString("error", "Connection rejected."))
        return result.optString("message", "Connected securely.")
    }

    fun isPaired(): Boolean = prefs.contains("device_id") && loadToken() != null

    fun unpairFromPc(): String {
        val result = signedRequest(
            "POST", "/v1/unpair", "{}".toByteArray(Charsets.UTF_8), "application/json"
        )
        val message = result.optString(
            "message", "Phone access revoked on this PC. Local credentials can now be cleared."
        )
        // Do not destroy the only local token until the PC confirms server-side revocation.
        unpairLocal()
        return message
    }

    fun unpairLocal() {
        prefs.edit().clear().apply()
        // Removing the Android Keystore key also destroys the locally encrypted token.
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        store.deleteEntry(alias)
        store.deleteEntry(stepUpAlias)
    }

    private fun normalizeBase(value: String): String {
        val trimmed = value.trim().trimEnd('/')
        val parsed = android.net.Uri.parse(trimmed)
        require(parsed.scheme == "https" && !parsed.host.isNullOrBlank()) {
            "Use an HTTPS address, for example https://192.168.1.10:8765"
        }
        require(parsed.userInfo == null && parsed.query == null && parsed.fragment == null &&
            (parsed.path.isNullOrEmpty() || parsed.path == "/")) {
            "Enter only the PC HTTPS origin, without credentials, path, query or fragment."
        }
        require(parsed.port == -1 || parsed.port in 1..65535) { "Invalid server port." }
        return trimmed
    }
}
