"""Opt-in offline Vosk wake-word listener. Microphone is active only while run() is called."""
import json
import threading
from pathlib import Path

class WakeWordUnavailable(RuntimeError):
    pass

class WakeWordListener:
    def __init__(self, model_path: str, wake_word: str = "vice", sample_rate: int = 16000):
        self.model_path = Path(model_path)
        self.wake_word = wake_word.strip().lower()
        self.sample_rate = sample_rate
        self._stop = threading.Event()
        self._thread = None
        self.listening = False
        self._triggered = threading.Event()
        if self.wake_word != "vice":
            raise ValueError("VICE wake phrase is fixed to 'vice' in this release.")

    def start(self, on_wake, on_error=None):
        if self._thread and self._thread.is_alive():
            return
        if not self.model_path.exists():
            raise WakeWordUnavailable(f"Vosk model not found: {self.model_path}")
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
        except ImportError as exc:
            raise WakeWordUnavailable("Install voice-requirements.txt to enable offline wake-word detection.") from exc
        self._stop.clear()
        self._triggered.clear()
        self.listening = True
        def worker():
            try:
                model = Model(str(self.model_path))
                recognizer = KaldiRecognizer(model, self.sample_rate, json.dumps([self.wake_word]))
                with sd.RawInputStream(samplerate=self.sample_rate, blocksize=8000, dtype="int16", channels=1) as stream:
                    while not self._stop.is_set() and not self._triggered.is_set():
                        data, overflowed = stream.read(4000)
                        if recognizer.AcceptWaveform(bytes(data)):
                            result = json.loads(recognizer.Result())
                            words = result.get("text", "").lower().split()
                            if self.wake_word in words and not self._triggered.is_set():
                                self._triggered.set()
                                self._stop.set()
                                on_wake()
            except Exception as exc:
                if not self._stop.is_set() and on_error:
                    on_error(str(exc))
            finally:
                self.listening = False
        self._thread = threading.Thread(target=worker, name="VICE-WakeWord", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self.listening = False
