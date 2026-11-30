"""Opt-in offline Vosk wake-word listener. Microphone is active only while run() is called."""
import json
import threading
from pathlib import Path

class WakeWordUnavailable(RuntimeError):
    pass

def _has_wake_word(result_text: str, wake_word: str = "vice") -> bool:
    """Safely inspect a Vosk final or partial result for the configured phrase."""
    try:
        payload = json.loads(result_text or "{}")
    except (TypeError, ValueError):
        return False
    words = str(payload.get("text") or payload.get("partial") or "").lower().split()
    return wake_word.lower() in words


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
        required_model_files = (self.model_path / "am" / "final.mdl", self.model_path / "conf" / "model.conf")
        if not self.model_path.is_dir() or not all(path.is_file() for path in required_model_files):
            raise WakeWordUnavailable(f"Vosk model is missing or incomplete: {self.model_path}. Run setup_voice_model.bat.")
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
                            detected = _has_wake_word(recognizer.Result(), self.wake_word)
                        else:
                            # Partial results reduce wake latency; final results are still checked
                            # so short phrases are not missed at an endpoint.
                            detected = _has_wake_word(recognizer.PartialResult(), self.wake_word)
                        if detected and not self._triggered.is_set():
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
