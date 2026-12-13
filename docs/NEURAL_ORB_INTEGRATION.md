# VICE v10 neural orb integration

The v10 Voice workspace uses the supplied `neural_orb_widget.py` OpenGL widget directly. Its four shader presets remain the source of truth for Idle, Listening, Thinking and Speaking.

## Audio ownership

VICE continues to own microphone capture through its existing voice and Sherpa wake-word services. The supplied `audio_engine.py` is a standalone QAudioSource microphone analyzer; starting it alongside VICE's PortAudio/WASAPI capture would create a second independent microphone stream and could interfere with endpoint selection or device hand-off. The standalone `main_window.py` is a demo window, not part of the VICE application shell.

VICE push-to-talk now computes RMS plus bass, mid and treble FFT bands directly from each PCM frame already captured by the existing VICE voice pipeline. These values are delivered to the orb through Qt signals; no second microphone stream is opened. The Sherpa wake-word status currently exposes only a normalized RMS envelope, so its adapter derives restrained band weights from that RMS value until the wake-word service exposes spectral bands.

## Speaking state

Speaking state is taken from VICE's existing speech service. The adapter drives the orb's harmonic pulse envelope while that real TTS state is active. It does not instantiate the supplied `QTextToSpeech` controller, because VICE already owns its configured speech/TTS provider; starting another TTS engine would produce a second voice output.

## Runtime requirements

Install the `desktop` optional dependency group. It includes PySide6, PyOpenGL and NumPy. The orb pauses its animation timer when the Voice workspace is not active or the window is minimized, and resumes when the orb becomes visible again. If the OpenGL context cannot initialize, the supplied widget uses its built-in QPainter fallback.
