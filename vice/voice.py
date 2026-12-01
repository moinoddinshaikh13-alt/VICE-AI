"""Optional offline voice helpers. Install voice-requirements.txt and a Vosk model."""
import json
import threading
import queue
import time
import tempfile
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

    def __init__(self, rate=175, volume=1.0, voice_id="", on_finished=None,
                 engine_mode="auto", piper_voice_id="", piper_models_dir=None, style="natural"):
        self.rate = max(100, min(int(rate), 240))
        self.volume = max(0.0, min(float(volume), 1.0))
        self.voice_id = str(voice_id)
        self.engine_mode = str(engine_mode or "auto").lower()
        if self.engine_mode not in {"auto", "piper", "windows"}:
            self.engine_mode = "auto"
        self.piper_voice_id = str(piper_voice_id or "")
        from .voice_manager import VOICE_STYLES, default_voice_directory
        self.style = str(style or "natural").lower()
        if self.style not in VOICE_STYLES:
            self.style = "natural"
        self._voice_styles = VOICE_STYLES
        if piper_models_dir is None:
            piper_models_dir = default_voice_directory()
        self.piper_models_dir = Path(piper_models_dir).expanduser()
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
        # Piper is preferred when the selected local model is present. Any missing
        # optional Piper component falls back to the existing Windows TTS engine.
        if self.engine_mode in {"auto", "piper"} and self.piper_voice_id:
            if self._run_piper() or self._shutdown.is_set():
                return
        self._run_windows()

    def _run_piper(self):
        model_path = self.piper_models_dir / f"{self.piper_voice_id}.onnx"
        config_path = self.piper_models_dir / f"{self.piper_voice_id}.onnx.json"
        if not model_path.is_file() or not config_path.is_file():
            return False
        pending_item = None
        try:
            import winsound
            from piper import PiperVoice, SynthesisConfig
            voice = PiperVoice.load(str(model_path))
            while not self._shutdown.is_set():
                try:
                    item = self._queue.get(timeout=0.05)
                except queue.Empty:
                    continue
                if self._shutdown.is_set():
                    break
                pending_item = item
                if self._stop_requested.is_set():
                    self._stop_requested.clear()
                    pending_item = None
                    continue
                temp_path = None
                self._speaking.set()
                try:
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp:
                        temp_path = Path(temp.name)
                    style = self._voice_styles.get(self.style, self._voice_styles["natural"])
                    effective_rate = float(self.rate) * style["rate_multiplier"]
                    synthesis = SynthesisConfig(
                        volume=self.volume,
                        length_scale=max(0.65, min(1.8, 175.0 / effective_rate)),
                        noise_scale=style["noise_scale"],
                        noise_w_scale=style["noise_w_scale"],
                    )
                    with __import__("wave").open(str(temp_path), "wb") as wav_file:
                        voice.synthesize_wav(item, wav_file, syn_config=synthesis)
                    if not self._shutdown.is_set() and not self._stop_requested.is_set():
                        with __import__("wave").open(str(temp_path), "rb") as wav_file:
                            duration = wav_file.getnframes() / max(1, wav_file.getframerate())
                        winsound.PlaySound(
                            str(temp_path), winsound.SND_FILENAME | winsound.SND_ASYNC
                        )
                        deadline = time.monotonic() + duration + 0.25
                        while (time.monotonic() < deadline
                               and not self._shutdown.is_set()
                               and not self._stop_requested.is_set()):
                            time.sleep(0.02)
                        winsound.PlaySound(None, winsound.SND_PURGE)
                finally:
                    self._speaking.clear()
                    if temp_path:
                        try:
                            temp_path.unlink(missing_ok=True)
                        except OSError:
                            pass
                    if self._on_finished:
                        try:
                            self._on_finished()
                        except Exception:
                            pass
                if self._stop_requested.is_set():
                    self._stop_requested.clear()
                pending_item = None
            return True
        except Exception:
            # Preserve the in-flight utterance so the Windows fallback can speak it.
            if pending_item and not self._shutdown.is_set() and not self._stop_requested.is_set():
                try:
                    self._queue.put_nowait(pending_item)
                except queue.Full:
                    pass
            # A broken or unavailable Piper install must never take speech output
            # down; the Windows voice engine remains the fallback.
            return False

    def _run_windows(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            style = self._voice_styles.get(self.style, self._voice_styles["natural"])
            engine.setProperty("rate", max(80, min(300, int(self.rate * style["rate_multiplier"]))))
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

    def update_settings(self, *, rate=None, volume=None, voice_id=None,
                        engine_mode=None, piper_voice_id=None, piper_models_dir=None, style=None):
        """Stop the current engine cleanly, then apply a new voice for the next utterance."""
        old_thread = self._thread
        self.shutdown()
        if old_thread and old_thread.is_alive():
            raise RuntimeError("The previous speech engine did not stop; voice settings were not changed.")
        if rate is not None:
            self.rate = max(100, min(int(rate), 240))
        if volume is not None:
            self.volume = max(0.0, min(float(volume), 1.0))
        if voice_id is not None:
            self.voice_id = str(voice_id)
        if engine_mode is not None:
            selected = str(engine_mode).lower()
            self.engine_mode = selected if selected in {"auto", "piper", "windows"} else "auto"
        if piper_voice_id is not None:
            self.piper_voice_id = str(piper_voice_id)
        if style is not None:
            selected_style = str(style).lower()
            self.style = selected_style if selected_style in self._voice_styles else "natural"
        if piper_models_dir is not None:
            self.piper_models_dir = Path(piper_models_dir).expanduser()
        self._queue = queue.Queue(maxsize=4)
        self._shutdown.clear()
        self._stop_requested.clear()
        self._speaking.clear()
        self._thread = None
        self._error = None

    def stop(self):
        self._stop_requested.set()
        if self.engine_mode in {"auto", "piper"}:
            try:
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except (ImportError, RuntimeError):
                pass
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
        ("Piper neural speech output", "piper"),
    ):
        try:
            present = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            present = False
        modules[module] = present
        if present:
            detail = "Installed."
        elif module == "piper":
            detail = "Optional: run setup_voice_model.bat and opt in to Piper, or install piper-requirements.txt to enable neural voices."
        else:
            detail = f"Missing package: {module}. Run setup_voice_model.bat."
        add(label, present, detail)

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
        "speak": modules["pyttsx3"] or modules["piper"],
        "wake_word": all(item["ready"] for item in checks
                         if item["check"] in {"Vosk speech recognition", "Microphone audio input", "Vosk model", "Microphone device"}),
    }
    return {"checks": checks, **ready}
