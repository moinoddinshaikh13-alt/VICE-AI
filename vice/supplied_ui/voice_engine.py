"""Voice adapters using VICE's existing Core Audio, Sherpa, ASR and TTS.

There is deliberately no QtAudio/PyAudio microphone stream here. VICE owns the
single Windows capture endpoint through vice.voice and vice.wakeword.
"""
from __future__ import annotations

import threading
import time
import os
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from vice.config import load_config
from vice.voice import listen_once, SpeechController
from vice.wakeword import WakeWordListener
from vice.voice_manager import VoiceManager
from vice.voice_lifecycle import VoiceLifecycle


# One shared state object reflects the single audio pipeline owned by VICE.
VOICE_LIFECYCLE = VoiceLifecycle("READY")


def get_voice_lifecycle():
    return VOICE_LIFECYCLE


def _read_porcupine_access_key():
    """Read the optional wake-word service key from Windows Credential Manager."""
    try:
        from vice.credential_vault import ServiceCredentialVault
        return ServiceCredentialVault().read("picovoice")
    except (KeyError, RuntimeError, OSError):
        return None
    except Exception:
        # Missing/invalid service credentials must not break the Sherpa fallback.
        return None


def _lifecycle_transition(target):
    """Best-effort state publication; never let diagnostics break audio cleanup."""
    return VOICE_LIFECYCLE.transition(target)

_ANALYZERS = set()
_ANALYZERS_LOCK = threading.RLock()


class MicrophoneAnalyzer(QObject):
    levelsChanged = Signal(float, float, float, float)
    statusChanged = Signal(str)

    def __init__(self, sample_rate: int = 16000, parent=None):
        super().__init__(parent)
        self._active = False
        with _ANALYZERS_LOCK:
            _ANALYZERS.add(self)

    def start(self):
        # No second capture stream. Levels arrive from listen_once's existing
        # Core Audio PCM callback and are forwarded to the orb.
        self._active = True
        self.statusChanged.emit("Using VICE's shared Windows Core Audio capture")
        return True

    def stop(self):
        self._active = False
        self.levelsChanged.emit(0.0, 0.0, 0.0, 0.0)
        self.statusChanged.emit("Microphone idle")

    @staticmethod
    def publish(levels):
        if not levels or len(levels) != 4:
            return
        with _ANALYZERS_LOCK:
            targets = list(_ANALYZERS)
        for analyzer in targets:
            if analyzer._active:
                analyzer.levelsChanged.emit(*(float(x) for x in levels))


class SpeechCaptureWorker(QThread):
    transcribed = Signal(str)
    error = Signal(str)
    stream_opened = Signal(object)
    listening_started = Signal(object)
    reconnecting = Signal(object, str)
    finished_listening = Signal()

    def __init__(self, device_index=None, parent=None, *, max_capture_seconds=None,
                 start_timeout_seconds=None, romanize_hindi=True):
        super().__init__(parent)
        self.device_index = device_index
        self.max_capture_seconds = max_capture_seconds
        self.start_timeout_seconds = start_timeout_seconds
        # Conversational voice uses Romanized Hindi/Hinglish; dictation opts out
        # so text inserted into the composer remains the verbatim ASR result.
        self.romanize_hindi = bool(romanize_hindi)
        self._cancel = threading.Event()

    @property
    def cancelled(self):
        return self._cancel.is_set()

    def stop(self):
        self._cancel.set()

    def _on_stream_open(self):
        if self._cancel.is_set():
            return
        self.stream_opened.emit(self)

    def _on_stream_ready(self):
        if self._cancel.is_set():
            return
        _lifecycle_transition("LISTENING")
        self.listening_started.emit(self)

    def _on_stream_reconnecting(self, message):
        if self._cancel.is_set():
            return
        _lifecycle_transition("INTERRUPTED")
        self.reconnecting.emit(self, str(message))

    def run(self):
        _lifecycle_transition("STARTING")
        try:
            cfg = load_config()
            model_path = Path(cfg.get("vosk_model_path", "models/vosk-model-small-en-us-0.15"))
            if not model_path.is_absolute():
                model_path = Path(__file__).resolve().parents[2] / model_path
            capture_seconds = (
                self.max_capture_seconds
                if self.max_capture_seconds is not None
                else cfg.get("voice_max_capture_seconds", 30)
            )
            start_timeout = (
                self.start_timeout_seconds
                if self.start_timeout_seconds is not None
                else cfg.get("voice_start_timeout_seconds", 8)
            )
            text = listen_once(
                str(model_path),
                seconds=max(3, min(int(capture_seconds), 60)),
                engine=cfg.get("voice_recognition_engine", "auto"),
                model_size=cfg.get("voice_model_size", "small"),
                device=cfg.get("voice_device", "auto"),
                compute_type=cfg.get("voice_compute_type", "int8_float16"),
                language=cfg.get("asr_language", "auto"),
                initial_prompt=cfg.get("voice_initial_prompt", ""),
                silence_seconds=max(0.35, min(float(cfg.get("voice_silence_seconds", 0.85)), 2.5)),
                start_timeout_seconds=max(2.0, min(float(start_timeout), 15.0)),
                input_device=self.device_index if self.device_index is not None else cfg.get("voice_input_device", "default"),
                cancel_event=self._cancel,
                on_stream_open=self._on_stream_open,
                on_stream_ready=self._on_stream_ready,
                on_stream_reconnecting=self._on_stream_reconnecting,
                on_audio_spectrum=lambda rms, bass, mid, treble: MicrophoneAnalyzer.publish((rms, bass, mid, treble)),
            )
            if not self._cancel.is_set() and text:
                if self.romanize_hindi:
                    try:
                        from vice.transliteration import romanize_hindi_text
                        text = romanize_hindi_text(str(text))
                    except Exception:
                        # Preserve the raw recognizer output if normalization fails.
                        pass
                self.transcribed.emit(str(text))
        except Exception as exc:
            _lifecycle_transition("ERROR")
            if not self._cancel.is_set():
                self.error.emit(str(exc))
        finally:
            if get_voice_lifecycle().state != "ERROR":
                _lifecycle_transition("READY")
            self.finished_listening.emit()


class WakeWordWorker(QThread):
    wake_detected = Signal(str)
    status_error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_event = threading.Event()
        self._listener = None

    def stop(self):
        self._stop_event.set()
        if self._listener is not None:
            self._listener.stop(wait=False)

    @property
    def listener_status(self):
        """Return a safe snapshot of the actual wake-word capture service."""
        listener = self._listener
        if listener is None:
            return {
                "state": "STARTING" if self.isRunning() else "STOPPED",
                "listening": False,
                "worker_alive": self.isRunning(),
                "last_error": None,
            }
        try:
            status = listener.status
            return dict(status) if isinstance(status, dict) else {}
        except Exception as exc:
            return {
                "state": "UNKNOWN",
                "listening": False,
                "worker_alive": self.isRunning(),
                "last_error": f"{type(exc).__name__}: {exc}",
            }

    def run(self):
        _lifecycle_transition("STARTING")
        try:
            cfg = load_config()
            root = Path(__file__).resolve().parents[2]
            legacy_model = Path(cfg.get("vosk_model_path", "models/vosk-model-small-en-us-0.15"))
            if not legacy_model.is_absolute():
                legacy_model = root / legacy_model
            configured_keyword_model = cfg.get("wake_word_model_path")
            # Migrate the rejected GigaSpeech candidate path back to the retained
            # phonetic zh-en wake model. Preserve genuinely custom model paths.
            if configured_keyword_model and Path(str(configured_keyword_model)).name == (
                "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
            ):
                configured_keyword_model = None
            keyword_model = Path(configured_keyword_model or (
                Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ViceAI" / "models" /
                "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
            ))
            if not keyword_model.is_absolute():
                keyword_model = root / keyword_model
            # Porcupine is an optional production-grade custom wake-word
            # backend. Auto mode uses it only when its local .ppn model, package
            # and Credential Manager AccessKey are all present; otherwise Sherpa stays
            # available as the offline fallback.
            detector_engine = (
                os.environ.get("VICE_WAKEWORD_ENGINE")
                or cfg.get("wake_word_engine", "auto")
            )
            porcupine_model_path = (
                cfg.get("porcupine_keyword_path")
                or os.environ.get("VICE_PORCUPINE_KEYWORD_PATH")
            )
            self._listener = WakeWordListener(
                str(legacy_model), "vice",
                input_device=cfg.get("voice_input_device", "default"),
                keyword_model_path=str(keyword_model),
                detector_engine=detector_engine,
                porcupine_access_key=_read_porcupine_access_key(),
                porcupine_keyword_path=porcupine_model_path,
                porcupine_sensitivity=cfg.get("porcupine_sensitivity", 0.55),
            )
            reconnect_state = {
                "announced": False,
                "stream_open_announced": False,
            }
            last_diagnostic_emit = 0.0

            def on_ready():
                # A successful stream reopen ends the previous recovery episode.
                reconnect_state["announced"] = False
                _lifecycle_transition("LISTENING")
                self.status_error.emit("Wake-word listener listening · say Hey VICE")

            def on_status(snapshot):
                nonlocal last_diagnostic_emit
                # Expose open-but-no-frames state without announcing listening
                # or stacking duplicate status notifications for one stream.
                waiting_for_frames = bool(
                    snapshot.get("stream_open") and not snapshot.get("audio_frames")
                )
                if waiting_for_frames and not reconnect_state["stream_open_announced"]:
                    reconnect_state["stream_open_announced"] = True
                    self.status_error.emit(
                        "Microphone stream open · waiting for audio frames…"
                    )
                    return
                elif not waiting_for_frames:
                    reconnect_state["stream_open_announced"] = False

                # Sherpa reports status snapshots at audio cadence. Throttle the
                # UI to 1 Hz and expose only device/level metadata, never PCM.
                if snapshot.get("state") != "LISTENING":
                    return
                now = time.monotonic()
                if now - last_diagnostic_emit < 1.0:
                    return
                last_diagnostic_emit = now
                level = max(0.0, min(1.0, float(snapshot.get("audio_level") or 0.0)))
                if level < 0.025:
                    signal = "very low"
                elif level < 0.08:
                    signal = "low"
                else:
                    signal = "active"
                device = str(snapshot.get("input_device") or "Windows default microphone")
                host = str(snapshot.get("input_host_api") or "audio input")
                self.status_error.emit(
                    f"Wake-word active · {device} ({host}) · mic signal {signal} "
                    f"({level * 100:.0f}%) · {int(snapshot.get('audio_frames') or 0)} frames"
                )

            def on_reconnecting(message):
                # Avoid stacking a toast/status update for every backoff retry.
                if reconnect_state["announced"]:
                    return
                reconnect_state["announced"] = True
                _lifecycle_transition("INTERRUPTED")
                self.status_error.emit(
                    f"Wake-word listener reconnecting: {message}"
                )

            self._listener.start(
                lambda: (self.wake_detected.emit(""), self._stop_event.set()),
                on_error=lambda message: ( _lifecycle_transition("ERROR"), self.status_error.emit(str(message)) ),
                on_ready=on_ready,
                on_reconnecting=on_reconnecting,
                on_status=on_status,
            )
            while not self._stop_event.wait(0.1):
                if not self._listener.is_alive:
                    break
        except Exception as exc:
            _lifecycle_transition("ERROR")
            self.status_error.emit(str(exc))
        finally:
            _lifecycle_transition("STOPPING")
            if self._listener is not None:
                self._listener.stop(wait=True, timeout=4)
            _lifecycle_transition("OFF")


class TTSSpeaker(QObject):
    speaking_started = Signal()
    speaking_finished = Signal()
    speech_error = Signal(str)
    amplitudeChanged = Signal(float)
    controller_finished = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        cfg = load_config()
        self._voice_manager = VoiceManager(cfg.get("piper_models_dir"))
        self._controller = SpeechController(
            rate=cfg.get("voice_rate", 175),
            volume=cfg.get("voice_volume", 1.0),
            voice_id=cfg.get("voice_id", ""),
            engine_mode=cfg.get("voice_engine", "auto"),
            piper_voice_id=cfg.get("piper_voice_id", "en_US-amy-medium"),
            piper_models_dir=self._voice_manager.voices_dir,
            style=cfg.get("voice_style", "natural"),
        )
        self._speaking = False
        self._speech_generation = 0
        self._lock = threading.RLock()
        self._base_rate = max(100, min(240, int(cfg.get("voice_rate", 175))))
        # Worker completion is delivered through a Qt signal. The worker must
        # never block on this object's lock while shutdown/update_settings joins it.
        self.controller_finished.connect(self._on_finished)

    @property
    def error(self):
        return self._controller.error

    @property
    def is_speaking(self):
        with self._lock:
            return bool(self._speaking)

    def speak(self, text, rate=1.0):
        value = str(text or "").strip()
        if not value:
            return
        with self._lock:
            self._speech_generation += 1
            generation = self._speech_generation
            if self._speaking:
                self._controller.stop()
            target_rate = max(100, min(240, int(self._base_rate * float(rate))))
            if target_rate != self._controller.rate:
                self._controller.update_settings(rate=target_rate)
            self._speaking = True
            _lifecycle_transition("SPEAKING")
            self.speaking_started.emit()
            self.amplitudeChanged.emit(0.22)
            self._controller._on_finished = (
                lambda token=generation: self.controller_finished.emit(token)
            )
            try:
                self._controller.speak(value)
            except Exception:
                self._speaking = False
                _lifecycle_transition("ERROR")
                self.amplitudeChanged.emit(0.0)
                self.speaking_finished.emit()
                self.speech_error.emit(
                    "Voice output could not be started. Check the selected voice engine and its local dependencies."
                )

    def speak_response(self, text, rate=1.0, *, action_note="", user_request=""):
        """Speak a user-facing response after applying VICE's shared response policy."""
        from vice.action_feedback import build_voice_response

        value = build_voice_response(
            text, action_note=action_note, user_request=user_request
        )
        if not value:
            return False
        self.speak(value, rate)
        return True

    def reload_from_config(self):
        """Apply persisted voice preferences to the existing local speech engine."""
        cfg = load_config()
        manager = VoiceManager(cfg.get("piper_models_dir"))
        with self._lock:
            if self._speaking:
                self.stop()
            base_rate = max(100, min(240, int(cfg.get("voice_rate", 175))))
            self._controller.update_settings(
                rate=base_rate,
                volume=cfg.get("voice_volume", 1.0),
                voice_id=cfg.get("voice_id", ""),
                engine_mode=cfg.get("voice_engine", "auto"),
                piper_voice_id=cfg.get("piper_voice_id", "en_US-amy-medium"),
                piper_models_dir=manager.voices_dir,
                style=cfg.get("voice_style", "natural"),
            )
            self._voice_manager = manager
            self._base_rate = base_rate
        return True

    def _on_finished(self, generation=None):
        with self._lock:
            if generation is not None and generation != self._speech_generation:
                return
            if self._speaking:
                self._speaking = False
                _lifecycle_transition("READY")
                self.amplitudeChanged.emit(0.0)
                self.speaking_finished.emit()
                if self._controller.error:
                    self.speech_error.emit(
                        "Voice output failed. Check the selected voice engine and its local dependencies."
                    )

    def stop(self):
        with self._lock:
            self._speech_generation += 1
            generation = self._speech_generation
            self._controller.stop()
            self._on_finished(generation)

    def shutdown(self):
        with self._lock:
            self._speech_generation += 1
            generation = self._speech_generation
            self._controller.shutdown()
            self._on_finished(generation)
