"""Opt-in offline wake-word listener with Sherpa-ONNX KWS and Vosk fallback.

Sherpa open-vocabulary keyword spotting is preferred when its model is installed.
Vosk remains a compatibility fallback and must not use a forced one-word grammar.
"""
import json
import logging
import string
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)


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


def _sherpa_model_files(model_path: Path):
    """Return required streaming KWS files, or an empty tuple when incomplete."""
    return (
        model_path / "tokens.txt",
        model_path / "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
        model_path / "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
        model_path / "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
        model_path / "keywords.txt",
    )


def _create_sherpa_keyword_spotter(model_path: Path, sherpa_onnx_module=None):
    """Create the small CPU open-vocabulary spotter for VICE / HEY VICE."""
    if sherpa_onnx_module is None:
        import sherpa_onnx as sherpa_onnx_module
    files = _sherpa_model_files(Path(model_path))
    if not all(path.is_file() for path in files):
        raise WakeWordUnavailable(f"Open-vocabulary wake-word model is incomplete: {model_path}")
    tokens, encoder, decoder, joiner, keywords = files
    return sherpa_onnx_module.KeywordSpotter(
        tokens=str(tokens),
        encoder=str(encoder),
        decoder=str(decoder),
        joiner=str(joiner),
        num_threads=1,
        sample_rate=16000,
        feature_dim=80,
        max_active_paths=4,
        keywords_file=str(keywords),
        keywords_score=1.0,
        keywords_threshold=0.25,
        num_trailing_blanks=1,
        provider="cpu",
    )

def _retry_stream_allowed(retry_count, monitor_available):
    """Permit bounded recovery retries even when endpoint notifications are unavailable.

    Core Audio notifications accelerate recovery, but their absence must not turn a
    transient PortAudio/device error into a permanently disabled wake listener.
    Each retry re-resolves the configured/default endpoint and remains bounded.
    """
    try:
        return 0 < int(retry_count) <= 8
    except (TypeError, ValueError):
        return False


class WakeWordListener:
    def __init__(self, model_path: str, wake_word: str = "vice", sample_rate: int = 16000,
                 input_device=None, keyword_model_path=None):
        self.model_path = Path(model_path)
        self.wake_word = wake_word.strip().lower()
        self.sample_rate = sample_rate
        self.input_device = input_device
        self.keyword_model_path = Path(keyword_model_path) if keyword_model_path else None
        self._stop = threading.Event()
        self._thread = None
        self.listening = False
        self._triggered = threading.Event()
        if self.wake_word != "vice":
            raise ValueError("VICE wake phrase is fixed to 'vice' in this release.")

    def start(self, on_wake, on_error=None, on_ready=None, on_reconnecting=None, on_detector=None):
        if self._thread and self._thread.is_alive():
            return
        # The official small-en-us-0.15 model does not ship graph/words.txt.
        # Vosk loads its compiled graph from Gr.fst and HCLr.fst instead.
        vosk_required = (
            self.model_path / "am" / "final.mdl",
            self.model_path / "conf" / "model.conf",
            self.model_path / "graph" / "Gr.fst",
            self.model_path / "graph" / "HCLr.fst",
        )
        vosk_ready = self.model_path.is_dir() and all(path.is_file() for path in vosk_required)
        sherpa_ready = (
            self.keyword_model_path is not None
            and self.keyword_model_path.is_dir()
            and all(path.is_file() for path in _sherpa_model_files(self.keyword_model_path))
        )
        try:
            import sounddevice as sd
            from .voice import (
                _ResampledInputStream,
                _read_audio_frames,
                _select_capture_sample_rate,
                resolve_input_device,
            )
        except ImportError as exc:
            raise WakeWordUnavailable("Install voice-requirements.txt to enable offline wake-word detection.") from exc

        sherpa_onnx = None
        if sherpa_ready:
            try:
                import sherpa_onnx
            except ImportError:
                sherpa_ready = False
        Model = KaldiRecognizer = None
        if vosk_ready:
            try:
                from vosk import Model, KaldiRecognizer
            except ImportError:
                vosk_ready = False
        if not sherpa_ready and not vosk_ready:
            raise WakeWordUnavailable(
                "Neither a complete Sherpa KWS model nor the Vosk fallback is available. "
                "Run setup_voice_model.bat."
            )

        self._stop.clear()
        self._triggered.clear()
        self.listening = False

        def worker():
            monitor = None
            device_changed = threading.Event()
            try:
                detector_mode = "sherpa"
                spotter = None
                model = None
                if sherpa_ready:
                    try:
                        spotter = _create_sherpa_keyword_spotter(
                            self.keyword_model_path, sherpa_onnx
                        )
                    except Exception:
                        if not vosk_ready:
                            raise
                        detector_mode = "vosk"
                else:
                    detector_mode = "vosk"

                if detector_mode == "vosk":
                    model = Model(str(self.model_path))
                else:
                    import numpy as np

                try:
                    from .core_audio import register_capture_device_notifications
                    monitor = register_capture_device_notifications(device_changed.set)
                except Exception:
                    monitor = None

                retry_count = 0
                recovering_endpoint = False
                while not self._stop.is_set() and not self._triggered.is_set():
                    try:
                        selected_input = resolve_input_device(sd, self.input_device)
                        recognizer = None
                        keyword_stream = None
                        if detector_mode == "vosk":
                            recognizer = KaldiRecognizer(model, self.sample_rate)
                            recognizer.SetWords(True)
                        else:
                            keyword_stream = spotter.create_stream()

                        capture_rate = _select_capture_sample_rate(
                            sd, selected_input, target_rate=self.sample_rate
                        )
                        native_blocksize = max(
                            1, int(round(1600 * capture_rate / self.sample_rate))
                        )
                        with sd.RawInputStream(
                            samplerate=capture_rate,
                            blocksize=native_blocksize,
                            dtype="int16",
                            channels=1,
                            device=selected_input,
                        ) as native_stream:
                            stream = (
                                _ResampledInputStream(
                                    native_stream,
                                    input_rate=capture_rate,
                                    output_rate=self.sample_rate,
                                )
                                if capture_rate != self.sample_rate
                                else native_stream
                            )
                            retry_count = 0
                            recovering_endpoint = False
                            self.listening = True
                            logger.info(
                                "Wake-word microphone stream opened: detector=%s sample_rate=%s.",
                                detector_mode, capture_rate,
                            )
                            if on_detector:
                                on_detector("Sherpa ONNX KWS" if detector_mode == "sherpa" else "Vosk fallback")
                            if on_ready:
                                on_ready()
                            last_heartbeat = time.monotonic()
                            audio_blocks = 0
                            partial_candidate = ""
                            partial_matches = 0
                            while (
                                not self._stop.is_set()
                                and not self._triggered.is_set()
                                and not device_changed.is_set()
                            ):
                                data, _overflowed = _read_audio_frames(
                                    stream, 1600, cancel_event=self._stop,
                                    device_changed=device_changed,
                                )
                                if self._stop.is_set() or device_changed.is_set():
                                    break
                                audio_bytes = bytes(data)
                                audio_blocks += 1
                                now = time.monotonic()
                                if now - last_heartbeat >= 30:
                                    logger.info(
                                        "Wake-word detector active without a match: detector=%s blocks=%s.",
                                        detector_mode, audio_blocks,
                                    )
                                    last_heartbeat = now
                                    audio_blocks = 0
                                if detector_mode == "sherpa":
                                    samples = (
                                        np.frombuffer(audio_bytes, dtype=np.int16)
                                        .astype(np.float32) / 32768.0
                                    )
                                    keyword_stream.accept_waveform(self.sample_rate, samples)
                                    while spotter.is_ready(keyword_stream):
                                        spotter.decode_stream(keyword_stream)
                                    detected = bool(str(spotter.get_result(keyword_stream)).strip())
                                elif recognizer.AcceptWaveform(audio_bytes):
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
                                    logger.info("Wake-word match detected by %s.", detector_mode)
                                    self._triggered.set()
                                    self._stop.set()
                                    on_wake()
                                    break

                        self.listening = False
                        if self._stop.is_set() or self._triggered.is_set():
                            break
                        if device_changed.is_set():
                            recovering_endpoint = True
                            device_changed.clear()
                            retry_count = 0
                            continue
                        raise RuntimeError("The microphone stream ended unexpectedly.")
                    except Exception as exc:
                        self.listening = False
                        logger.warning(
                            "Wake-word capture attempt %s failed (%s).",
                            retry_count + 1, type(exc).__name__,
                        )
                        if self._stop.is_set():
                            break
                        if device_changed.is_set():
                            recovering_endpoint = True
                            device_changed.clear()
                            retry_count = 0
                        retry_count += 1
                        if not _retry_stream_allowed(retry_count, monitor is not None):
                            if on_error:
                                on_error(str(exc))
                            break
                        if on_reconnecting:
                            on_reconnecting(str(exc))
                        # Keep retrying the same saved endpoint after a Windows
                        # device-change notification; never switch to another mic.
                        delay = 1.0 if recovering_endpoint else min(0.5 * retry_count, 2.0)
                        self._stop.wait(delay)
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

    @property
    def is_alive(self):
        """Whether the capture worker still owns (or is releasing) its audio stream."""
        return bool(self._thread and self._thread.is_alive())

    @property
    def stop_requested(self):
        return self._stop.is_set()

    def stop(self, *, wait=False, timeout=3):
        """Request capture shutdown without blocking Tk unless a caller opts in."""
        self._stop.set()
        if wait and self._thread and self._thread.is_alive():
            if threading.current_thread() is not self._thread:
                self._thread.join(timeout=max(0.0, float(timeout)))
        self.listening = False
