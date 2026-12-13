# VICE v10 neural orb integration

The v10 Voice workspace uses the supplied `neural_orb_widget.py` OpenGL widget directly. Its four shader presets remain the source of truth for Idle, Listening, Thinking and Speaking.

## Audio ownership

VICE continues to own microphone capture through its existing voice and Sherpa wake-word services. The supplied `audio_engine.py` is a standalone QAudioSource microphone analyzer; starting it alongside VICE's PortAudio/WASAPI capture would create a second independent microphone stream and could interfere with endpoint selection or device hand-off. The standalone `main_window.py` is a demo window, not part of the VICE application shell.

The current VICE push-to-talk and wake-word callbacks expose a normalized RMS envelope. The v10 adapter feeds that real envelope to the orb and derives restrained shader band weights from it. Those band weights are not FFT measurements. A future enhancement can expose FFT bands from VICE's existing capture frames without opening a second microphone stream.

## Speaking state

Speaking state is taken from VICE's existing speech service. The adapter drives the orb's harmonic pulse envelope while that real TTS state is active. It does not instantiate the supplied `QTextToSpeech` controller, because VICE already owns its configured speech/TTS provider; starting another TTS engine would produce a second voice output.

## Runtime requirements

Install the `desktop` optional dependency group. It includes PySide6, PyOpenGL and NumPy. The orb pauses its animation timer when the Voice workspace is not active or the window is minimized, and resumes when the orb becomes visible again. If the OpenGL context cannot initialize, the supplied widget uses its built-in QPainter fallback.
