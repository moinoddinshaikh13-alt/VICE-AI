package com.viceai.app

import org.junit.Assert.assertArrayEquals
import org.junit.Test

class ViceStepUpMessageTest {
    @Test
    fun messageMatchesServerCanonicalFormat() {
        val fingerprint = "a".repeat(64)
        val actual = ViceStepUpMessage.build("phone-1", "action-1", fingerprint, "challenge-1")
        val expected = "VICE-STEP-UP-V1\nphone-1\naction-1\n$fingerprint\nchallenge-1"
            .toByteArray(Charsets.UTF_8)
        assertArrayEquals(expected, actual)
    }
}
