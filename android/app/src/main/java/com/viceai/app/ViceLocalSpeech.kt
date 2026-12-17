package com.viceai.app

import android.content.Context
import android.speech.tts.TextToSpeech
import java.util.Locale

/**
 * Explicit, local-only speech output for Android companion replies.
 *
 * A voice is selected only when Android reports that it does not require a
 * network connection. VICE never falls back to a network TTS voice.
 */
class ViceLocalSpeech(
    context: Context,
    private val onState: (Boolean, String) -> Unit
) {
    private val lock = Any()
    @Volatile private var engine: TextToSpeech? = null
    @Volatile private var ready = false
    @Volatile private var closed = false
    private var pendingInitStatus: Int? = null

    init {
        val created = TextToSpeech(context.applicationContext) { status ->
            synchronized(lock) {
                val active = engine
                if (active == null) {
                    pendingInitStatus = status
                } else {
                    configure(active, status)
                }
            }
        }
        synchronized(lock) {
            engine = created
            pendingInitStatus?.let { status ->
                pendingInitStatus = null
                configure(created, status)
            }
        }
    }

    private fun configure(active: TextToSpeech, status: Int) {
        if (closed) return
        if (status != TextToSpeech.SUCCESS) {
            ready = false
            onState(false, "Android's speech engine could not initialize.")
            return
        }

        val preferredLocale = Locale.getDefault()
        val matchingOfflineVoices = active.voices.orEmpty().filter { voice ->
            !voice.isNetworkConnectionRequired &&
                voice.locale.language.equals(preferredLocale.language, ignoreCase = true)
        }
        val selected = matchingOfflineVoices.firstOrNull { it.locale == preferredLocale }
            ?: matchingOfflineVoices.firstOrNull()

        if (selected == null) {
            ready = false
            onState(
                false,
                "No installed offline speech voice matches ${preferredLocale.displayName}. " +
                    "Install an offline voice in Android text-to-speech settings. VICE will not use network speech."
            )
            return
        }

        active.voice = selected
        val languageStatus = active.setLanguage(selected.locale)
        ready = languageStatus != TextToSpeech.LANG_MISSING_DATA &&
            languageStatus != TextToSpeech.LANG_NOT_SUPPORTED
        if (ready) {
            onState(true, "Offline speech ready: ${selected.locale.displayName}.")
        } else {
            onState(false, "The installed offline speech voice is missing language data.")
        }
    }

    fun speak(text: String): Boolean {
        val value = text.trim().take(4000)
        if (!ready || value.isEmpty()) return false
        val active = engine ?: return false
        return try {
            active.speak(value, TextToSpeech.QUEUE_FLUSH, null, "vice-companion-reply") ==
                TextToSpeech.SUCCESS
        } catch (_: Exception) {
            false
        }
    }

    fun stop() {
        try {
            engine?.stop()
        } catch (_: Exception) {
            // A concurrent engine shutdown is treated as already stopped.
        }
    }

    fun shutdown() {
        synchronized(lock) {
            closed = true
            ready = false
            try {
                engine?.stop()
                engine?.shutdown()
            } catch (_: Exception) {
                // Cleanup must not crash the companion activity.
            } finally {
                engine = null
            }
        }
    }
}
