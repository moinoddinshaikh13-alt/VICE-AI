"""Optional offline voice helpers. Install voice-requirements.txt and a Vosk model."""
import json
import threading
import queue
import time
from pathlib import Path

class VoiceUnavailable(RuntimeError):
    pass


def listen_once(model_path: str, seconds: int = 7) -> str:
    """Record a short push-to-talk clip and transcribe it locally with Vosk."""
    try:
        import sounddevice as sd
        from vosk import Model, KaldiRecognizer
    except ImportError as exc:
        raise VoiceUnavailable(
            "Offline speech input is optional. Install voice-requirements.txt first."
        ) from exc
    path = Path(model_path)
    if not path.exists():
        raise VoiceUnavailable(
            f"Vosk model not found at {path}. Run setup_voice_model.bat."
        )
    try:
        model = Model(str(path))
        audio = sd.rec(int(seconds * 16000), samplerate=16000, channels=1, dtype="int16")
        sd.wait()
        recognizer = KaldiRecognizer(model, 16000)
        recognizer.AcceptWaveform(audio.tobytes())
        result = json.loads(recognizer.FinalResult())
        return result.get("text", "").strip()
    except Exception as exc:
        raise VoiceUnavailable(f"Microphone or speech recognition error: {exc}") from exc


def speak_local(text: str):
    """Speak using offline Windows/local TTS through pyttsx3."""
    from .speech_text import prepare_speech_text
    text = prepare_speech_text(text)
    if not text:
        return
    try:
        import pyttsx3
    except ImportError as exc:
        raise VoiceUnavailable("Install voice-requirements.txt to enable offline speech output.") from exc
    engine = pyttsx3.init()
    engine.setProperty("rate", 175)
    engine.say(text)
    engine.runAndWait()


class SpeechController:
    """Single local TTS worker with queueing and a cooperative stop command."""

    def __init__(self, rate=175, volume=1.0, voice_id="", on_finished=None):
        self.rate = max(100, min(int(rate), 240))
        self.volume = max(0.0, min(float(volume), 1.0))
        self.voice_id = str(voice_id)
        self._queue = queue.Queue(maxsize=4)
        self._thread = None
        self._shutdown = threading.Event()
        self._stop_requested = threading.Event()
        self._lock = threading.Lock()
        self._error = None
        self._on_finished = on_finished
        self._speaking = threading.Event()

    def speak(self, text):
        from .speech_text import prepare_speech_text
        value = prepare_speech_text(str(text))
        if not value:
            return
        value = value[:4000]
        self._ensure_worker()
        while True:
            try:
                self._queue.put_nowait(value)
                break
            except queue.Full:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break

    def _ensure_worker(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._shutdown.clear()
            self._error = None
            self._thread = threading.Thread(target=self._run, name="VICE-Speech", daemon=True)
            self._thread.start()

    def _run(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", self.rate)
            engine.setProperty("volume", self.volume)
            if self.voice_id:
                engine.setProperty("voice", self.voice_id)
            engine.startLoop(False)
            try:
                while not self._shutdown.is_set():
                    if self._stop_requested.is_set():
                        engine.stop()
                        self._stop_requested.clear()
                    try:
                        item = self._queue.get(timeout=0.01)
                    except queue.Empty:
                        item = None
                    if item is not None and not self._shutdown.is_set():
                        engine.say(item)
                    engine.iterate()
                    busy_now = bool(engine.isBusy())
                    if busy_now:
                        self._speaking.set()
                    elif self._speaking.is_set():
                        self._speaking.clear()
                        if self._on_finished:
                            try:
                                self._on_finished()
                            except Exception:
                                pass
                    time.sleep(0.01)
            finally:
                engine.stop()
                engine.endLoop()
        except ImportError:
            self._error = "Install voice-requirements.txt to enable offline speech output."
        except Exception as exc:
            self._error = f"Local speech output error: {exc}"

    def stop(self):
        self._stop_requested.set()
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        deadline = time.monotonic() + 0.5
        while self._speaking.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)

    def shutdown(self):
        self._shutdown.set()
        self.stop()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2)

    @property
    def error(self):
        return self._error



def inspect_voice_setup(model_path: str):
    """Return local, read-only readiness checks for microphone, Vosk and TTS."""
    import importlib.util

    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ready": bool(ok), "detail": str(detail)[:400]})

    modules = {}
    for label, module in (
        ("Vosk speech recognition", "vosk"),
        ("Microphone audio input", "sounddevice"),
        ("Local speech output", "pyttsx3"),
    ):
        try:
            present = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            present = False
        modules[module] = present
        add(label, present, "Installed." if present else f"Missing package: {module}. Run setup_voice_model.bat.")

    model = Path(model_path).expanduser()
    model_files = (model / "am" / "final.mdl", model / "conf" / "model.conf")
    model_ok = model.is_dir() and all(item.is_file() for item in model_files)
    add("Vosk model", model_ok,
        f"Model files found at {model}." if model_ok else
        f"Model is missing or incomplete at {model}. Run setup_voice_model.bat.")

    if modules["sounddevice"]:
        try:
            import sounddevice as sd
            input_device = sd.query_devices(kind="input")
            input_name = input_device.get("name", "Default input device")
            add("Microphone device", True, f"Default input: {input_name}.")
        except Exception as exc:
            add("Microphone device", False, f"No usable default input device: {type(exc).__name__}: {exc}")
        try:
            import sounddevice as sd
            output_device = sd.query_devices(kind="output")
            output_name = output_device.get("name", "Default output device")
            add("Audio output device", True, f"Default output: {output_name}.")
        except Exception as exc:
            add("Audio output device", False, f"No usable default output device: {type(exc).__name__}: {exc}")
    else:
        add("Microphone device", False, "Cannot inspect microphone until sounddevice is installed.")
        add("Audio output device", False, "Cannot inspect audio output until sounddevice is installed.")

    ready = {
        "listen": all(item["ready"] for item in checks
                      if item["check"] in {"Vosk speech recognition", "Microphone audio input", "Vosk model", "Microphone device"}),
        "speak": modules["pyttsx3"],
        "wake_word": all(item["ready"] for item in checks
                         if item["check"] in {"Vosk speech recognition", "Microphone audio input", "Vosk model", "Microphone device"}),
    }
    return {"checks": checks, **ready}
