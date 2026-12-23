"""Reliable, opt-in, offline VICE wake-word service.

The wake-word path is deliberately separate from full-sentence ASR:
Sherpa-ONNX streaming KWS runs on CPU, while the existing voice pipeline owns
speech recognition after a confirmed wake event. The service owns exactly one
microphone stream and reports health from the capture worker, not thread state.
"""
from __future__ import annotations

import importlib.util
import logging
import math
import os
import threading
import time
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
FRAME_SAMPLES = 1280                 # 80 ms at 16 kHz
FRAME_SECONDS = FRAME_SAMPLES / SAMPLE_RATE
STABLE_STREAM_SECONDS = 30.0
FIRST_FRAME_TIMEOUT_SECONDS = 5.0
MAX_RETRY_DELAY_SECONDS = 8.0
MAX_STREAM_RETRIES = 3
WAKE_PHRASES = frozenset({"vice", "hey vice"})


def _normalize_pcm16_frame(data, frame_samples=FRAME_SAMPLES) -> bytes:
    """Convert supported capture buffers to one complete mono int16 PCM frame.

    PortAudio RawInputStream returns bytes, while the shared resampler and
    adapters may return array-like or custom bytes-coercible buffers. Normalize
    once at this boundary before NumPy or Sherpa sees the frame. Empty reads
    remain a no-frame signal; malformed non-empty frames fail closed.
    """
    try:
        audio = bytes(data)
    except (TypeError, ValueError, BufferError) as exc:
        raise ValueError(
            "Wake-word audio frame is not bytes-compatible PCM data."
        ) from exc
    if not audio:
        return b""
    if len(audio) % 2:
        raise ValueError("Wake-word audio frame is not aligned to 16-bit PCM samples.")
    expected_samples = max(1, int(frame_samples))
    expected_bytes = expected_samples * 2
    if len(audio) != expected_bytes:
        raise ValueError(
            f"Wake-word audio frame has {len(audio) // 2} samples; "
            f"expected exactly {expected_samples}."
        )
    return audio


class WakeWordUnavailable(RuntimeError):
    """Raised when the local wake-word runtime or model is unavailable."""


def _sherpa_model_files(model_path: Path) -> tuple[Path, ...]:
    """Required assets for the pinned streaming Zipformer KWS model."""
    return (
        model_path / "tokens.txt",
        model_path / "en.phone",
        model_path / "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
        model_path / "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
        model_path / "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
        model_path / "keywords.txt",
    )


def _model_is_ready(model_path: Path) -> bool:
    files = _sherpa_model_files(model_path)
    try:
        if not all(path.is_file() and path.stat().st_size > 0 for path in files):
            return False
    except OSError:
        return False
    try:
        keywords = (model_path / "keywords.txt").read_text(encoding="utf-8")
    except OSError:
        return False
    return (
        "@VICE" in keywords and "@HEY_VICE" in keywords
        and "#0.15" in keywords and "#0.12" in keywords
    )


def _normalize_keyword_result(result) -> str:
    """Normalize Sherpa's string/result-object variants to a phrase."""
    if result is None:
        return ""
    if isinstance(result, str):
        value = result
    elif isinstance(result, dict):
        value = result.get("keyword") or result.get("text") or ""
    else:
        value = getattr(result, "keyword", None) or getattr(result, "text", None) or str(result)
    value = str(value).strip().casefold().replace("_", " ")
    return " ".join(value.split())


def _is_vice_keyword(result) -> bool:
    """Accept only the configured wake phrases, never arbitrary non-empty output."""
    return _normalize_keyword_result(result) in WAKE_PHRASES


def _create_sherpa_keyword_spotter(model_path: Path, sherpa_onnx_module=None):
    """Build one CPU-only streaming spotter with conservative resource use."""
    if sherpa_onnx_module is None:
        try:
            import sherpa_onnx as sherpa_onnx_module
        except ImportError as exc:
            raise WakeWordUnavailable(
                "Sherpa-ONNX is not installed. Run setup_voice_model.bat to install the offline wake-word runtime."
            ) from exc

    model_path = Path(model_path)
    if not _model_is_ready(model_path):
        raise WakeWordUnavailable(
            f"The VICE wake-word model is missing or incomplete at {model_path}. "
            "Run setup_voice_model.bat to install or repair it."
        )

    files = _sherpa_model_files(model_path)
    tokens, _lexicon, encoder, decoder, joiner, keywords = files
    try:
        return sherpa_onnx_module.KeywordSpotter(
            tokens=str(tokens),
            encoder=str(encoder),
            decoder=str(decoder),
            joiner=str(joiner),
            num_threads=1,
            sample_rate=SAMPLE_RATE,
            feature_dim=80,
            max_active_paths=4,
            keywords_file=str(keywords),
            keywords_score=1.0,
            keywords_threshold=0.25,
            num_trailing_blanks=1,
            provider="cpu",
        )
    except Exception as exc:
        raise WakeWordUnavailable(
            f"Sherpa-ONNX could not initialize the VICE keyword model: {type(exc).__name__}: {exc}"
        ) from exc



class _PorcupineStream:
    """Buffer input into the native frames required by Porcupine."""

    def __init__(self, owner):
        self.owner = owner
        self.pending = []
        self.last_result = -1

    def accept_waveform(self, sample_rate, samples):
        if int(sample_rate) != self.owner.sample_rate:
            raise ValueError(
                f"Porcupine expects {self.owner.sample_rate} Hz audio, received {sample_rate} Hz."
            )
        import numpy as np

        values = np.asarray(samples, dtype=np.float32).reshape(-1)
        pcm = np.clip(np.rint(values * 32768.0), -32768, 32767).astype(np.int16)
        self.pending.extend(int(value) for value in pcm)


class _PorcupineSpotterAdapter:
    """Expose Porcupine through the streaming interface used by WakeWordListener."""

    detector_name = "Picovoice Porcupine"
    sample_rate = 16000

    def __init__(self, engine):
        self.engine = engine
        self.sample_rate = int(engine.sample_rate)
        self.frame_length = int(engine.frame_length)
        if self.sample_rate != SAMPLE_RATE or self.frame_length <= 0:
            try:
                engine.delete()
            finally:
                raise WakeWordUnavailable(
                    "The configured Porcupine model must accept 16 kHz audio and a valid frame length."
                )

    def create_stream(self):
        return _PorcupineStream(self)

    def is_ready(self, stream):
        return len(stream.pending) >= self.frame_length

    def decode_stream(self, stream):
        frame = stream.pending[:self.frame_length]
        del stream.pending[:self.frame_length]
        stream.last_result = int(self.engine.process(frame))

    @staticmethod
    def get_result(stream):
        return "hey vice" if stream.last_result >= 0 else ""

    @staticmethod
    def reset_stream(stream):
        stream.pending.clear()
        stream.last_result = -1

    def close(self):
        self.engine.delete()


def _default_porcupine_keyword_path() -> Path:
    """Return the per-user, non-repository location for the custom Windows model."""
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    return root / "ViceAI" / "models" / "porcupine" / "hey-vice_windows.ppn"


def _create_porcupine_keyword_spotter(
    access_key,
    keyword_model_path,
    *,
    sensitivity=0.55,
    porcupine_module=None,
):
    """Create the optional on-device custom 'Hey VICE' Porcupine detector."""
    if not str(access_key or "").strip():
        raise WakeWordUnavailable(
            "Porcupine requires a stored Picovoice AccessKey. Run scripts/setup_porcupine_wakeword.py to enter it securely."
        )
    model_path = Path(keyword_model_path)
    if not model_path.is_file() or model_path.stat().st_size <= 0:
        raise WakeWordUnavailable(
            f"The custom Porcupine wake model is missing at {model_path}. "
            "Run scripts/setup_porcupine_wakeword.py."
        )
    try:
        sensitivity = float(sensitivity)
    except (TypeError, ValueError) as exc:
        raise WakeWordUnavailable("Porcupine sensitivity must be a number from 0 to 1.") from exc
    if not 0.0 <= sensitivity <= 1.0:
        raise WakeWordUnavailable("Porcupine sensitivity must be between 0 and 1.")
    if porcupine_module is None:
        try:
            import pvporcupine as porcupine_module
        except ImportError as exc:
            raise WakeWordUnavailable(
                "Porcupine is not installed. Install voice-optional-requirements.txt."
            ) from exc
    try:
        engine = porcupine_module.create(
            access_key=str(access_key).strip(),
            keyword_paths=[str(model_path)],
            sensitivities=[sensitivity],
        )
        return _PorcupineSpotterAdapter(engine)
    except WakeWordUnavailable:
        raise
    except Exception as exc:
        raise WakeWordUnavailable(
            f"Porcupine could not initialize the custom Hey VICE model ({type(exc).__name__}). "
            "Check the AccessKey, model file and Picovoice runtime requirements."
        ) from exc



def _retry_stream_allowed(retry_count, monitor_available=True):
    """Return whether another bounded ordinary stream-recovery attempt is allowed."""
    try:
        return 0 < int(retry_count) <= MAX_STREAM_RETRIES
    except (TypeError, ValueError):
        return False


class WakeWordListener:
    """Single-owner microphone service with explicit, observable lifecycle.

    Existing callback arguments remain supported. on_status is optional and
    receives a fresh immutable-by-convention status dictionary on transitions
    and audio heartbeats.
    """

    def __init__(
        self,
        model_path: str,
        wake_word: str = "vice",
        sample_rate: int = SAMPLE_RATE,
        input_device=None,
        keyword_model_path=None,
        *,
        detector_engine="sherpa",
        porcupine_access_key=None,
        porcupine_keyword_path=None,
        porcupine_sensitivity=0.55,
    ):
        self.model_path = Path(model_path)
        self.wake_word = str(wake_word or "").strip().casefold()
        self.sample_rate = int(sample_rate)
        self.input_device = input_device
        self.keyword_model_path = Path(keyword_model_path) if keyword_model_path else None
        self.detector_engine = str(detector_engine or "sherpa").strip().casefold()
        self.porcupine_access_key = str(porcupine_access_key or "").strip()
        self.porcupine_keyword_path = (
            Path(porcupine_keyword_path)
            if porcupine_keyword_path else _default_porcupine_keyword_path()
        )
        self.porcupine_sensitivity = porcupine_sensitivity
        self._active_engine = None
        self.first_frame_timeout_seconds = FIRST_FRAME_TIMEOUT_SECONDS
        if self.wake_word != "vice":
            raise ValueError("VICE's configured wake phrase is 'VICE'.")
        if self.sample_rate != SAMPLE_RATE:
            raise ValueError("VICE wake-word detectors require 16 kHz audio.")
        if self.detector_engine not in {"sherpa", "porcupine", "auto"}:
            raise ValueError("wake-word detector_engine must be sherpa, porcupine, or auto.")

        self._stop = threading.Event()
        self._device_changed = threading.Event()
        self._thread = None
        self._lock = threading.RLock()
        self._starting = False
        self._status = {
            "state": "STOPPED",
            "detector": "Sherpa-ONNX CPU KWS",
            "listening": False,
            "worker_alive": False,
            "sample_rate": SAMPLE_RATE,
            "frame_ms": 80,
            "input_device": None,
            "input_host_api": None,
            "stream_open": False,
            "audio_frames": 0,
            "audio_level": 0.0,
            "last_audio_at": None,
            "last_detection_at": None,
            "detections": 0,
            "retry_count": 0,
            "last_error": None,
        }
        self._triggered = threading.Event()
        self.listening = False

    def _snapshot(self):
        with self._lock:
            result = dict(self._status)
            result["worker_alive"] = bool(self._thread and self._thread.is_alive())
            result["listening"] = bool(self.listening)
            return result

    @property
    def status(self):
        return self._snapshot()

    @property
    def state(self):
        return self._snapshot()["state"]

    @property
    def is_alive(self):
        return bool(self._thread and self._thread.is_alive())

    @property
    def stop_requested(self):
        return self._stop.is_set()

    def _set_status(self, state=None, *, error=None, clear_error=False, **updates):
        with self._lock:
            if state is not None:
                self._status["state"] = state
            if clear_error:
                self._status["last_error"] = None
            elif error is not None:
                self._status["last_error"] = str(error)[:500]
            self._status.update(updates)
            self.listening = bool(
                self._status["state"] == "LISTENING"
                and self._status.get("stream_open")
            )
            snapshot = dict(self._status)
            snapshot["worker_alive"] = bool(self._thread and self._thread.is_alive())
            snapshot["listening"] = self.listening
        callback = getattr(self, "_on_status", None)
        if callback:
            try:
                callback(snapshot)
            except Exception:
                logger.exception("Wake-word status callback failed.")
        return snapshot

    def start(
        self,
        on_wake: Callable[[], None],
        on_error=None,
        on_ready=None,
        on_reconnecting=None,
        on_detector=None,
        on_status=None,
    ):
        """Start detection once; repeated start calls never create a second stream."""
        if not callable(on_wake):
            raise TypeError("on_wake must be callable.")
        with self._lock:
            # Reserve the start transition before creating the worker. This
            # prevents rapid/concurrent UI toggles from creating two streams.
            if self._starting or (self._thread and self._thread.is_alive()):
                return False
            self._starting = True

        self._on_status = on_status
        self._stop.clear()
        self._device_changed.clear()
        self._triggered.clear()
        self._set_status(
            "STARTING",
            clear_error=True,
            input_device=None,
            input_host_api=None,
            stream_open=False,
            audio_frames=0,
            last_audio_at=None,
            retry_count=0,
        )

        model_path = self.keyword_model_path
        if model_path is None:
            model_path = self.model_path
        engine = self.detector_engine
        if engine == "auto":
            try:
                porcupine_installed = importlib.util.find_spec("pvporcupine") is not None
            except (ImportError, ValueError):
                porcupine_installed = False
            engine = (
                "porcupine"
                if self.porcupine_access_key
                and self.porcupine_keyword_path.is_file()
                and porcupine_installed
                else "sherpa"
            )
        self._active_engine = engine
        if engine == "sherpa" and not _model_is_ready(model_path):
            message = (
                f"VICE's Sherpa wake-word model is missing or incomplete at {model_path}. "
                "Run setup_voice_model.bat."
            )
            self._set_status("ERROR", error=message, detector="Sherpa-ONNX CPU KWS")
            with self._lock:
                self._starting = False
            if on_error:
                on_error(message)
            raise WakeWordUnavailable(message)
        if engine == "porcupine" and (
            not self.porcupine_access_key
            or not self.porcupine_keyword_path.is_file()
            or self.porcupine_keyword_path.stat().st_size <= 0
        ):
            message = (
                "Porcupine requires a stored Picovoice AccessKey and a valid custom "
                "Hey VICE .ppn model. Run scripts/setup_porcupine_wakeword.py."
            )
            self._set_status("ERROR", error=message, detector="Picovoice Porcupine")
            with self._lock:
                self._starting = False
            if on_error:
                on_error(message)
            raise WakeWordUnavailable(message)

        def worker():
            monitor = None
            capture_acquired = False
            try:
                import numpy as np
                import sounddevice as sd
                from .voice import _read_audio_frames, _select_capture_sample_rate, resolve_input_device
                from .microphone_capture import acquire_microphone_capture, release_microphone_capture

                if self._active_engine == "porcupine":
                    try:
                        spotter = _create_porcupine_keyword_spotter(
                            self.porcupine_access_key,
                            self.porcupine_keyword_path,
                            sensitivity=self.porcupine_sensitivity,
                        )
                        frame_samples = spotter.frame_length
                        detector_name = spotter.detector_name
                    except WakeWordUnavailable as exc:
                        if self.detector_engine != "auto":
                            raise
                        # Auto mode must not strand the user if the optional SDK
                        # cannot authenticate or initialize at runtime. Keep the
                        # existing local Sherpa path as a visible fallback.
                        logger.warning(
                            "Porcupine could not initialize; falling back to Sherpa (%s).",
                            type(exc).__name__,
                        )
                        spotter = _create_sherpa_keyword_spotter(model_path)
                        frame_samples = FRAME_SAMPLES
                        detector_name = "Sherpa-ONNX CPU KWS (Porcupine fallback)"
                else:
                    spotter = _create_sherpa_keyword_spotter(model_path)
                    frame_samples = FRAME_SAMPLES
                    detector_name = "Sherpa-ONNX CPU KWS"
                keyword_stream = spotter.create_stream()

                try:
                    from .core_audio import register_capture_device_notifications
                    monitor = register_capture_device_notifications(self._device_changed.set)
                except Exception as exc:
                    logger.info("Core Audio device notifications unavailable: %s", type(exc).__name__)

                capture_acquired = acquire_microphone_capture(
                    "wake-word", cancel_event=self._stop, timeout_seconds=10.0
                )
                if not capture_acquired:
                    if self._stop.is_set():
                        return
                    raise WakeWordUnavailable(
                        "The microphone is already owned by another VICE capture session. "
                        "Stop dictation or voice capture before enabling wake word."
                    )

                retry_count = 0
                stream_opened_at = None
                while not self._stop.is_set() and not self._triggered.is_set():
                    native_stream = None
                    # Stability belongs to this specific stream attempt. Do not
                    # let a previous long-lived stream reset retries after a
                    # later stream fails before it successfully opens.
                    stream_opened_at = None
                    try:
                        # Consume stale notifications before resolving. Any device
                        # change after this point remains signalled until this stream
                        # is closed, so a rapid headset swap cannot be lost in a race.
                        self._device_changed.clear()
                        # Resolve the default endpoint on every open/reopen. The
                        # resolver maps IMMDevice identity to the WASAPI device;
                        # numeric PortAudio indexes are never persisted here.
                        selected_input = resolve_input_device(sd, self.input_device)
                        devices = sd.query_devices()
                        info = (
                            sd.query_devices(kind="input")
                            if selected_input is None
                            else devices[int(selected_input)]
                        )
                        host = ""
                        try:
                            host = str(sd.query_hostapis(info["hostapi"]).get("name", ""))
                        except Exception:
                            pass
                        capture_rate = _select_capture_sample_rate(
                            sd, selected_input, target_rate=SAMPLE_RATE
                        )
                        from .voice import _select_capture_channels, _MonoInputStream
                        capture_channels = _select_capture_channels(sd, selected_input, sample_rate=capture_rate)
                        native_blocksize = max(
                            1, int(round(frame_samples * capture_rate / SAMPLE_RATE))
                        )
                        native_stream = sd.RawInputStream(
                            samplerate=capture_rate,
                            blocksize=native_blocksize,
                            dtype="int16",
                            channels=capture_channels,
                            device=selected_input,
                        )
                        with native_stream:
                            # Report an opened stream separately from actual audio.
                            # LISTENING is withheld until a valid frame is accepted.
                            self._set_status(stream_open=True)
                            stream_started_at = time.monotonic()
                            first_frame_deadline = stream_started_at + self.first_frame_timeout_seconds
                            ready_announced = False
                            keyword_stream = spotter.create_stream()
                            # Opening a PortAudio stream is not proof that Windows is
                            # delivering microphone frames. Keep STARTING/RECOVERING
                            # until a valid frame has reached the KWS pipeline.
                            self._set_status(
                                input_device=str(info.get("name", "Windows default microphone")),
                                input_host_api=host or None,
                                sample_rate=capture_rate,
                                frame_ms=round(frame_samples * 1000 / SAMPLE_RATE, 1),
                                detector=detector_name,
                                retry_count=retry_count,
                                audio_level=0.0,
                            )
                            if on_detector:
                                on_detector(detector_name)

                            from .voice import _ResampledInputStream
                            mono_stream = _MonoInputStream(native_stream, capture_channels)
                            stream = (
                                _ResampledInputStream(
                                    mono_stream,
                                    input_rate=capture_rate,
                                    output_rate=SAMPLE_RATE,
                                )
                                if capture_rate != SAMPLE_RATE
                                else mono_stream
                            )

                            from array import array
                            last_status_emit = time.monotonic()
                            last_level_emit = last_status_emit
                            while not self._stop.is_set() and not self._device_changed.is_set():
                                data, overflowed = _read_audio_frames(
                                    stream,
                                    frame_samples,
                                    cancel_event=self._stop,
                                    device_changed=self._device_changed,
                                    timeout_seconds=2.5,
                                )
                                if self._stop.is_set() or self._device_changed.is_set():
                                    break
                                # Normalize bytes, memoryviews, arrays and adapter
                                # buffers once. Only a complete int16 frame may reach
                                # Sherpa or make the listener report healthy capture.
                                audio = _normalize_pcm16_frame(data, frame_samples)
                                if not audio:
                                    if not ready_announced and time.monotonic() >= first_frame_deadline:
                                        raise RuntimeError(
                                            "The microphone stream opened but delivered no audio frames."
                                        )
                                    time.sleep(0.01)
                                    continue
                                samples = (
                                    np.frombuffer(audio, dtype=np.int16)
                                    .astype(np.float32)
                                    / 32768.0
                                )
                                if samples.size == 0:
                                    continue
                                keyword_stream.accept_waveform(SAMPLE_RATE, samples)
                                detected_keyword = ""
                                while spotter.is_ready(keyword_stream):
                                    spotter.decode_stream(keyword_stream)
                                    # Sherpa's result is transient: inspect it after
                                    # every decode and reset immediately, or a later
                                    # chunk can overwrite a valid wake event.
                                    candidate = spotter.get_result(keyword_stream)
                                    if candidate:
                                        spotter.reset_stream(keyword_stream)
                                        if _is_vice_keyword(candidate):
                                            detected_keyword = candidate
                                            break

                                now = time.monotonic()
                                pcm_samples = array("h")
                                pcm_samples.frombytes(audio)
                                rms_level = (
                                    math.sqrt(sum(sample * sample for sample in pcm_samples) / len(pcm_samples)) / 32768.0
                                    if pcm_samples else 0.0
                                )
                                audio_level = min(1.0, max(0.0, rms_level / 0.20))
                                with self._lock:
                                    self._status["audio_frames"] += 1
                                    self._status["audio_level"] = audio_level
                                    self._status["last_audio_at"] = now
                                if not ready_announced:
                                    # Only a valid frame accepted by the streaming
                                    # detector establishes a healthy listening state.
                                    stream_opened_at = now
                                    self._set_status("LISTENING", clear_error=True)
                                    if on_ready:
                                        on_ready()
                                    ready_announced = True
                                if now - last_level_emit >= 0.10:
                                    self._set_status(audio_level=audio_level)
                                    last_level_emit = now
                                if overflowed:
                                    logger.debug("Wake-word input overflow; continuing with next audio frame.")

                                if detected_keyword:
                                    with self._lock:
                                        self._status["detections"] += 1
                                        self._status["last_detection_at"] = now
                                    self._set_status("TRIGGERED")
                                    logger.info("VICE wake phrase detected.")
                                    self._triggered.set()
                                    try:
                                        on_wake()
                                    except Exception:
                                        logger.exception("VICE wake callback failed.")
                                    self._stop.set()
                                    break

                                # Emit a low-frequency heartbeat so the UI can
                                # distinguish live capture from a stalled worker.
                                if now - last_status_emit >= 5.0:
                                    self._set_status(
                                        "LISTENING",
                                        audio_frames=self._snapshot()["audio_frames"],
                                        last_audio_at=now,
                                    )
                                    last_status_emit = now

                        self._set_status(stream_open=False)
                        if self._stop.is_set() or self._triggered.is_set():
                            break
                        if self._device_changed.is_set():
                            self._device_changed.clear()
                            retry_count = 0
                            self._set_status("RECOVERING", retry_count=retry_count)
                            if on_reconnecting:
                                try:
                                    on_reconnecting(
                                        "Windows default microphone changed; reopening the capture stream."
                                    )
                                except Exception:
                                    logger.exception("Wake-word reconnect callback failed.")
                            continue
                        raise RuntimeError("The microphone stream closed unexpectedly.")

                    except Exception as exc:
                        self._set_status(stream_open=False)
                        if self._stop.is_set():
                            break
                        now = time.monotonic()
                        if stream_opened_at is not None and now - stream_opened_at >= STABLE_STREAM_SECONDS:
                            retry_count = 0
                        if self._device_changed.is_set():
                            # A real endpoint transition starts a fresh recovery
                            # budget and should reopen promptly on the new device.
                            self._device_changed.clear()
                            retry_count = 0
                            delay = 0.15
                        else:
                            retry_count += 1
                            if not _retry_stream_allowed(retry_count):
                                raise WakeWordUnavailable(
                                    f"The microphone could not be reopened after "
                                    f"{MAX_STREAM_RETRIES} recovery attempts. Check the "
                                    "Windows input device, then restart Wake Word."
                                ) from exc
                            delay = min(
                                0.5 * (2 ** min(retry_count - 1, 4)),
                                MAX_RETRY_DELAY_SECONDS,
                            )
                        self._set_status(
                            "RECOVERING",
                            error=f"{type(exc).__name__}: {exc}",
                            retry_count=retry_count,
                        )
                        logger.warning(
                            "Wake-word stream recovery attempt %s in %.1fs (%s).",
                            retry_count, delay, type(exc).__name__,
                        )
                        if on_reconnecting:
                            try:
                                on_reconnecting(str(exc))
                            except Exception:
                                logger.exception("Wake-word reconnect callback failed.")
                        # Device changes use a short settle delay; ordinary
                        # failures use bounded exponential backoff.
                        self._stop.wait(delay)

            except Exception as exc:
                if not self._stop.is_set():
                    message = str(exc)
                    self._set_status("ERROR", error=f"{type(exc).__name__}: {message}")
                    logger.exception("Wake-word service stopped unexpectedly.")
                    if on_error:
                        try:
                            on_error(message)
                        except Exception:
                            logger.exception("Wake-word error callback failed.")
            finally:
                self.listening = False
                self._set_status(stream_open=False)
                if monitor is not None:
                    try:
                        monitor.close()
                    except Exception:
                        logger.debug("Could not close Core Audio notification monitor.", exc_info=True)
                if capture_acquired:
                    release_microphone_capture("wake-word")
                    capture_acquired = False
                if "spotter" in locals():
                    close_detector = getattr(spotter, "close", None)
                    if callable(close_detector):
                        try:
                            close_detector()
                        except Exception:
                            logger.debug("Could not close wake-word detector.", exc_info=True)
                if self._triggered.is_set():
                    final_state = "TRIGGERED"
                else:
                    with self._lock:
                        final_state = "ERROR" if self._status["state"] == "ERROR" else "STOPPED"
                self._set_status(final_state, listening=False, worker_alive=False)
                with self._lock:
                    self._starting = False
                logger.info("Wake-word service stopped: state=%s.", final_state)

        self._thread = threading.Thread(
            target=worker,
            name="VICE-WakeWord",
            daemon=True,
        )
        try:
            self._thread.start()
        except Exception:
            with self._lock:
                self._starting = False
            raise
        return True

    def stop(self, *, wait=False, timeout=3):
        """Request a clean stop; optionally wait for exclusive mic release."""
        self._stop.set()
        self._device_changed.set()
        if wait and self._thread and self._thread.is_alive():
            if threading.current_thread() is not self._thread:
                self._thread.join(timeout=max(0.0, float(timeout)))
        if (
            not self.is_alive
            and not self._triggered.is_set()
            and self.state != "ERROR"
        ):
            # A cleanup stop must not erase the diagnostic state of a worker
            # that has already failed and reported its terminal error.
            self._set_status("STOPPED", listening=False)
