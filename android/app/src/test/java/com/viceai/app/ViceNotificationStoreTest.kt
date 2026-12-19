package com.viceai.app

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.nio.charset.StandardCharsets
import javax.crypto.spec.SecretKeySpec

class ViceNotificationStoreTest {
    private val key = SecretKeySpec(ByteArray(32) { index -> (index + 1).toByte() }, "AES")

    @Test
    fun encryptedPayloadRoundTripsWithoutStoringPlaintext() {
        val plaintext = """[{"package":"com.example.chat","title":"Private","text":"message body"}]"""
            .toByteArray(StandardCharsets.UTF_8)

        val encoded = ViceNotificationStore.encryptPayload(plaintext, key)

        assertNotEquals(String(plaintext, StandardCharsets.UTF_8), encoded)
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(encoded, key))
    }

    @Test
    fun encryptedPayloadUsesFreshNonceForEachWrite() {
        val plaintext = "same notification".toByteArray(StandardCharsets.UTF_8)

        val first = ViceNotificationStore.encryptPayload(plaintext, key)
        val second = ViceNotificationStore.encryptPayload(plaintext, key)

        assertNotEquals(first, second)
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(first, key))
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(second, key))
    }

    @Test
    fun modifiedCiphertextFailsAuthentication() {
        val encoded = ViceNotificationStore.encryptPayload(
            "private".toByteArray(StandardCharsets.UTF_8), key
        )
        val bytes = java.util.Base64.getDecoder().decode(encoded)
        bytes[bytes.lastIndex] = (bytes.last().toInt() xor 0x01).toByte()
        val tampered = java.util.Base64.getEncoder().withoutPadding().encodeToString(bytes)

        assertThrows(Exception::class.java) {
            ViceNotificationStore.decryptPayload(tampered, key)
        }
    }
}
