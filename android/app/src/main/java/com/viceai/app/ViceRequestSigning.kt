package com.viceai.app

import java.security.MessageDigest
import java.util.Locale
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * Implements the exact canonical request format used by vice.pairing.request_signature.
 * Kept as pure JVM code so wire compatibility can be regression-tested without an emulator.
 */
internal object ViceRequestSigning {
    fun sha256Hex(value: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(value)
            .joinToString("") { "%02x".format(it) }

    fun canonicalMessage(
        method: String,
        path: String,
        timestamp: Long,
        nonce: String,
        body: ByteArray
    ): String {
        require(method.isNotBlank() && method == method.trim()) { "Invalid HTTP method." }
        require(path.startsWith("/") && !path.contains("\r") && !path.contains("\n")) {
            "Invalid request path."
        }
        require(timestamp > 0) { "Invalid request timestamp." }
        require(nonce.isNotBlank() && !nonce.contains("\r") && !nonce.contains("\n")) {
            "Invalid request nonce."
        }
        return listOf(method.uppercase(Locale.ROOT), path, timestamp.toString(), nonce, sha256Hex(body))
            .joinToString("\n")
    }

    fun signature(
        token: String,
        method: String,
        path: String,
        timestamp: Long,
        nonce: String,
        body: ByteArray
    ): String {
        require(token.isNotBlank()) { "Missing request token." }
        val message = canonicalMessage(method, path, timestamp, nonce, body)
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(token.toByteArray(Charsets.UTF_8), "HmacSHA256"))
        return mac.doFinal(message.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
    }
}
