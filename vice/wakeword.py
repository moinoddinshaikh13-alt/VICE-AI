"""Opt-in offline Vosk wake-word listener.

Use the unrestricted recognizer and inspect final word results. A one-word grammar
forces arbitrary speech into that word and is not suitable for wake-word detection.
"""
import json
import string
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
    # Partial hypotheses have no confidence score; the listener applies a
    # consecutive-match gate before accepting them. This helper only checks
    # exact token boundaries, never substrings such as "device".
    if "partial" in payload:
        partial = str(payload.get("partial") or "").lower().split()
        return target in [word.strip(string.punctuation) for word in partial]
    words = payload.get("result")
    if isinstance(words, list):
        for item in words:
            if not isinstance(item, dict):
                continue
            token = str(item.get("word") or "").strip(string.punctuation).lower()
            try:
                confidence = float(item.get("conf", 0.0))
            except (TypeError, ValueError):
                continue
            if token == target and confidence >= min_confidence:
                return True
        return False
    # Text-only final payloads have no word confidence; fail closed.
    return False


class WakeWordListener:
    def __init__(self, model_path: str, wake_word: str = "vice", sample_rate: int = 16000,
                 input_device=None):
        self.model_path = Path(model_path)
        self.wake_word = wake_word.strip().lower()
        self.sample_rate = sample_rate
        self.input_device = input_device
        self._stop = threading.Event()
        self._thread = None
        self.listening = False
        self._triggered = threading.Event()
        if self.wake_word != "vice":
            raise ValueError("VICE wake phrase is fixed to 'vice' in this release.")

    def start(self, on_wake, on_error=None, on_ready=None, on_reconnecting=None):
        if self._thread and self._thread.is_alive():
            return
        required = (self.model_path / "am" / "final.mdl", self.model_path / "conf" / "model.conf", self.model_path / "graph" / "words.txt")
        if not self.model_path.is_dir() or not all(path.is_file() for path in required):
            raise WakeWordUnavailable(f"Vosk model is missing or incomplete: {self.model_path}. Run setup_voice_model.bat.")
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
            from .voice import resolve_input_device
        except ImportError as exc:
            raise WakeWordUnavailable("Install voice-requirements.txt to enable offline wake-word detection.") from exc
        self._stop.clear()
        self._triggered.clear()
        self.listening = False

        def worker():
            monitor = None
            device_changed = threading.Event()
            try:
                model = Model(str(self.model_path))
                try:
                    from .core_audio import register_capture_device_notifications
                    monitor = register_capture_device_notifications(device_changed.set)
                except Exception:
                    monitor = None

                retry_count = 0
                while not self._stop.is_set() and not self._triggered.is_set():
                    try:
                        selected_input = resolve_input_device(sd, self.input_device)
                        recognizer = KaldiRecognizer(model, self.sample_rate)
                        recognizer.SetWords(True)
                        with sd.RawInputStream(
                            samplerate=self.sample_rate,
                            blocksize=8000,
                            dtype="int16",
                            channels=1,
                            device=selected_input,
                        ) as stream:
                            retry_count = 0
                            self.listening = True
                            if on_ready:
                                on_ready()
                            partial_candidate = ""
                            partial_matches = 0
                            while (
                                not self._stop.is_set()
                                and not self._triggered.is_set()
                                and not device_changed.is_set()
                            ):
                                data, _overflowed = stream.read(4000)
                                audio_bytes = bytes(data)
                                if recognizer.AcceptWaveform(audio_bytes):
                                    detected = _has_wake_word(
                                        recognizer.Result(), self.wake_word
                                    )
                                    partial_candidate = ""
                                    partial_matches = 0
                                else:
                                    partial_result = recognizer.PartialResult()
                                    try:
                                        partial_payload = json.loads(partial_result or "{}")
                                        partial_text = str(
                                            partial_payload.get("partial") or ""
                                        ).strip().lower()
                                    except (TypeError, ValueError):
                                        partial_text = ""
                                    if _has_wake_word(partial_result, self.wake_word):
                                        if partial_text == partial_candidate:
                                            partial_matches += 1
                                        else:
                                            partial_candidate = partial_text
                                            partial_matches = 1
                                    else:
                                        partial_candidate = ""
                                        partial_matches = 0
                                    detected = partial_matches >= 3
                                if detected:
                                    self._triggered.set()
                                    self._stop.set()
                                    on_wake()
                                    break

                        self.listening = False
                        if self._stop.is_set() or self._triggered.is_set():
                            break
                        if device_changed.is_set():
                            device_changed.clear()
                            retry_count = 0
                            continue
                        # An unexpected clean stream exit is treated like a
                        # recoverable device interruption, never a silent stop.
                        raise RuntimeError("The microphone stream ended unexpectedly.")
                    except Exception as exc:
                        self.listening = False
                        if self._stop.is_set():
                            break
                        retry_count += 1
                        if monitor is None or retry_count > 8:
                            if on_error:
                                on_error(str(exc))
                            break
                        if on_reconnecting:
                            on_reconnecting(str(exc))
                        # Keep the chosen endpoint; do not silently fall back to
                        # the laptop microphone while a headset is disconnected.
                        self._stop.wait(min(0.5 * retry_count, 2.0))
                        device_changed.clear()
            except Exception as exc:
                if not self._stop.is_set() and on_error:
                    on_error(str(exc))
            finally:
                self.listening = False
                if monitor is not None:
                    try:
                        monitor.close()
                    except Exception:
                        pass

        self._thread = threading.Thread(target=worker, name="VICE-WakeWord", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        self.listening = False
