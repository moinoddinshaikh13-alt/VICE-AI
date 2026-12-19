package com.viceai.app

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.charset.StandardCharsets
import java.security.KeyPairGenerator
import java.security.spec.MGF1ParameterSpec
import javax.crypto.spec.OAEPParameterSpec
import javax.crypto.spec.PSource
import javax.crypto.spec.SecretKeySpec

class ViceNotificationStoreTest {
    private val key = SecretKeySpec(ByteArray(32) { index -> (index + 1).toByte() }, "AES")

    @Test
    fun legacyAesPayloadRoundTripsForMigrationOnly() {
        val plaintext = """[{"package":"com.example.chat","title":"Private","text":"message body"}]"""
            .toByteArray(StandardCharsets.UTF_8)
        val encoded = ViceNotificationStore.encryptPayload(plaintext, key)
        assertNotEquals(String(plaintext, StandardCharsets.UTF_8), encoded)
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(encoded, key))
    }

    @Test
    fun legacyAesPayloadUsesFreshNonceForEachWrite() {
        val plaintext = "same notification".toByteArray(StandardCharsets.UTF_8)
        val first = ViceNotificationStore.encryptPayload(plaintext, key)
        val second = ViceNotificationStore.encryptPayload(plaintext, key)
        assertNotEquals(first, second)
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(first, key))
        assertArrayEquals(plaintext, ViceNotificationStore.decryptPayload(second, key))
    }

    @Test
    fun notificationRecordEncryptsContentAndRoundTripsWithPrivateKey() {
        val pair = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
        val plaintext = """{"package":"com.example.chat","title":"Private","text":"message body"}"""
            .toByteArray(StandardCharsets.UTF_8)

        val record = ViceNotificationStore.encryptRecord(plaintext, pair.public)
        val encoded = listOf(record.wrappedKey, record.iv, record.ciphertext).joinToString(":")

        assertTrue(!encoded.contains("message body"))
        assertArrayEquals(
            plaintext,
            ViceNotificationStore.decryptRecord(record, newDecryptCipher(pair.private))
        )
    }

    @Test
    fun notificationRecordsUseFreshDataKeysAndNonces() {
        val pair = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
        val plaintext = "same notification".toByteArray(StandardCharsets.UTF_8)

        val first = ViceNotificationStore.encryptRecord(plaintext, pair.public)
        val second = ViceNotificationStore.encryptRecord(plaintext, pair.public)

        assertNotEquals(first.wrappedKey, second.wrappedKey)
        assertNotEquals(first.iv, second.iv)
        assertArrayEquals(plaintext, ViceNotificationStore.decryptRecord(first, newDecryptCipher(pair.private)))
        assertArrayEquals(plaintext, ViceNotificationStore.decryptRecord(second, newDecryptCipher(pair.private)))
    }

    @Test
    fun modifiedCiphertextFailsAuthentication() {
        val pair = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
        val record = ViceNotificationStore.encryptRecord(
            "private".toByteArray(StandardCharsets.UTF_8), pair.public
        )
        val data = java.util.Base64.getDecoder().decode(record.ciphertext)
        data[data.lastIndex] = (data.last().toInt() xor 0x01).toByte()
        val modified = record.copy(
            ciphertext = java.util.Base64.getEncoder().withoutPadding().encodeToString(data)
        )

        assertThrows(Exception::class.java) {
            ViceNotificationStore.decryptRecord(modified, newDecryptCipher(pair.private))
        }
    }

    @Test
    fun notificationRecordRejectsUnsupportedVersionAndOversizedPlaintext() {
        val pair = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
        assertThrows(IllegalArgumentException::class.java) {
            ViceNotificationStore.encryptRecord(ByteArray(4097) { 1 }, pair.public)
        }
        val record = ViceNotificationStore.encryptRecord(
            "private".toByteArray(StandardCharsets.UTF_8), pair.public
        )
        assertThrows(IllegalArgumentException::class.java) {
            ViceNotificationStore.decryptRecord(record.copy(version = 1), newDecryptCipher(pair.private))
        }
    }

    private fun newDecryptCipher(privateKey: java.security.PrivateKey) =
        javax.crypto.Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding").apply {
            init(
                javax.crypto.Cipher.DECRYPT_MODE,
                privateKey,
                OAEPParameterSpec(
                    "SHA-256", "MGF1", MGF1ParameterSpec.SHA1, PSource.PSpecified.DEFAULT
                )
            )
        }
}
