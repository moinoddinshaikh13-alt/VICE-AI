"""Opt-in offline Vosk wake-word listener.

Use the unrestricted recognizer and inspect final word results. A one-word grammar
forces arbitrary speech into that word and is not suitable for wake-word detection.
"""
import json
import threading
from pathlib import Path

class WakeWordUnavailable(RuntimeError):
    pass


def _has_wake_word(result_text: str, wake_word: str = "vice", min_confidence: float = 0.72) -> bool:
    """Match the exact wake token; reject low-confidence Vosk word results."""
    try:
        payload = json.loads(result_text or "{}")
    except (TypeError, ValueError):
        return False
    target = wake_word.strip().lower()
    if not target:
        return False
    # Vosk emits partial hypotheses before the user pauses. Check these so the
    # wake listener does not have to wait for a full silence-delimited utterance.
    partial = str(payload.get("partial") or "").lower().split()
    if target in [word.strip(".,!?;:\"'()[]{}") for word in partial]:
        return True
    words = payload.get("result")
    if isinstance(words, list):
        for item in words:
            if not isinstance(item, dict):
                continue
            token = str(item.get("word") or "").strip(".,!?;:\"'()[]{}").lower()
            try:
                confidence = float(item.get("conf", 0.0))
            except (TypeError, ValueError):
                continue
            if token == target and confidence >= min_confidence:
                return True
        return False
    text = str(payload.get("text") or "").lower().split()
    return target in [word.strip(".,!?;:\"'()[]{}") for word in text]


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

    def start(self, on_wake, on_error=None, on_ready=None):
        if self._thread and self._thread.is_alive():
            return
        required = (self.model_path / "am" / "final.mdl", self.model_path / "conf" / "model.conf")
        if not self.model_path.is_dir() or not all(path.is_file() for path in required):
            raise WakeWordUnavailable(f"Vosk model is missing or incomplete: {self.model_path}. Run setup_voice_model.bat.")
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
        except ImportError as exc:
            raise WakeWordUnavailable("Install voice-requirements.txt to enable offline wake-word detection.") from exc
        self._stop.clear()
        self._triggered.clear()
        self.listening = False

        def worker():
            try:
                model = Model(str(self.model_path))
                recognizer = KaldiRecognizer(model, self.sample_rate)
                recognizer.SetWords(True)
                with sd.RawInputStream(samplerate=self.sample_rate, blocksize=8000,
                                       dtype="int16", channels=1) as stream:
                    self.listening = True
                    if on_ready:
                        on_ready()
                    while not self._stop.is_set() and not self._triggered.is_set():
                        data, _overflowed = stream.read(4000)
                        audio_bytes = bytes(data)
                        if recognizer.AcceptWaveform(audio_bytes):
                            detected = _has_wake_word(recognizer.Result(), self.wake_word)
                        else:
                            detected = _has_wake_word(recognizer.PartialResult(), self.wake_word)
                        if detected:
                            self._triggered.set()
                            self._stop.set()
                            on_wake()
                            break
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
