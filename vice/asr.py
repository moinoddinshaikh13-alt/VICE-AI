"""Local ASR routing for VICE.

Qwen3-ASR runs in an isolated Python environment. Parakeet uses the already
installed sherpa-onnx runtime. Faster-Whisper remains the multilingual fallback.
Vosk is intentionally not a full-sentence ASR provider; it is only retained by
the wake-word compatibility path.
"""
from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import subprocess
import tempfile
import threading
import time
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

from .audio_temp import cleanup_stale_audio_files

logger = logging.getLogger(__name__)

QWEN_WORKER_STARTUP_TIMEOUT_SECONDS = 60
QWEN_INFERENCE_TIMEOUT_MIN_SECONDS = 20
QWEN_INFERENCE_TIMEOUT_MAX_SECONDS = 60
QWEN_INFERENCE_TIMEOUT_PER_AUDIO_SECOND = 3.0
QWEN_FAILURE_COOLDOWN_SECONDS = 60

QWEN_MODEL_ID = "Qwen/Qwen3-ASR-0.6B-hf"
QWEN_MODEL_REVISION = "7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c"
QWEN_REQUIRED_FILES = (
    "config.json", "generation_config.json", "processor_config.json",
    "tokenizer.json", "tokenizer_config.json", "chat_template.jinja",
    "model.safetensors",
)
PARAKEET_MODEL_NAME = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
# NeMo-TDT empty-output reports on Windows keep Auto on Faster-Whisper until
# Parakeet has passed target-device acceptance. Explicit selection remains available.
PARAKEET_AUTO_ENABLED = os.name != "nt"
PARAKEET_LANGUAGES = frozenset({
    "bg", "hr", "cs", "da", "nl", "en", "et", "fi", "fr", "de",
    "el", "hu", "it", "lv", "lt", "mt", "pl", "pt", "ro", "sk",
    "sl", "es", "sv", "ru", "uk",
})
QWEN_LANGUAGES = frozenset({
    "zh", "en", "yue", "ar", "de", "fr", "es", "pt", "id", "it",
    "ko", "ru", "th", "vi", "ja", "tr", "hi", "ms", "nl", "sv",
    "da", "fi", "pl", "cs", "fil", "fa", "el", "hu", "mk", "ro",
})
_LANGUAGE_LABELS = {
    "chinese": "zh", "english": "en", "cantonese": "yue",
    "arabic": "ar", "german": "de", "french": "fr", "spanish": "es",
    "portuguese": "pt", "indonesian": "id", "italian": "it",
    "korean": "ko", "russian": "ru", "thai": "th", "vietnamese": "vi",
    "japanese": "ja", "turkish": "tr", "hindi": "hi", "marathi": "mr", "malay": "ms",
    "dutch": "nl", "swedish": "sv", "danish": "da", "finnish": "fi",
    "polish": "pl", "czech": "cs", "filipino": "fil", "persian": "fa",
    "greek": "el", "hungarian": "hu", "macedonian": "mk", "romanian": "ro",
}


class ASRUnavailable(RuntimeError):
    """Raised when a requested local speech-recognition engine is unavailable."""


@dataclass(frozen=True)
class ASRResult:
    text: str
    engine: str
    language: str | None = None


def _data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "ViceAI"
    return Path.home() / ".viceai"


def qwen_environment_python() -> Path:
    return _data_root() / "asr-environments" / "qwen3-asr-py312" / "Scripts" / "python.exe"


def qwen_model_directory() -> Path:
    return _data_root() / "models" / "Qwen3-ASR-0.6B-hf"


def _qwen_inference_timeout(audio_sample_count: int) -> float:
    """Bound ASR latency while allowing proportionally longer dictation."""
    duration = max(0.1, float(audio_sample_count) / 16000.0)
    return min(
        float(QWEN_INFERENCE_TIMEOUT_MAX_SECONDS),
        max(
            float(QWEN_INFERENCE_TIMEOUT_MIN_SECONDS),
            duration * QWEN_INFERENCE_TIMEOUT_PER_AUDIO_SECOND,
        ),
    )


def _qwen_worker_environment() -> dict[str, str]:
    """Build a deterministic UTF-8 environment for the isolated worker protocol."""
    environment = os.environ.copy()
    environment["HF_HUB_OFFLINE"] = "1"
    environment["TRANSFORMERS_OFFLINE"] = "1"
    environment["TOKENIZERS_PARALLELISM"] = "false"
    # The worker exchanges JSON containing user prompts and file paths. Windows
    # console defaults such as cp1252 must never reinterpret the pipe as ANSI.
    environment["PYTHONIOENCODING"] = "utf-8"
    return environment


def parakeet_model_directory() -> Path:
    return _data_root() / "models" / PARAKEET_MODEL_NAME


def qwen_model_is_ready() -> bool:
    """Return true only when all pinned model, tokenizer and processor assets exist."""
    model_dir = qwen_model_directory()
    return all((model_dir / name).is_file() for name in QWEN_REQUIRED_FILES)


def parakeet_model_is_ready() -> bool:
    model_dir = parakeet_model_directory()
    return all(
        (model_dir / name).is_file()
        for name in ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
    )


def get_asr_status() -> dict:
    try:
        import importlib.util
        faster_available = importlib.util.find_spec("faster_whisper") is not None
        sherpa_available = importlib.util.find_spec("sherpa_onnx") is not None
    except (ImportError, ValueError):
        faster_available = False
        sherpa_available = False
    qwen_ready = qwen_environment_python().is_file() and qwen_model_is_ready()
    parakeet_ready = sherpa_available and parakeet_model_is_ready()
    return {
        "qwen_ready": qwen_ready,
        "parakeet_ready": parakeet_ready,
        "faster_whisper_ready": faster_available,
        "qwen_model_installed": qwen_model_is_ready(),
        "qwen_environment_installed": qwen_environment_python().is_file(),
        "parakeet_model_installed": parakeet_model_is_ready(),
        "sherpa_runtime_installed": sherpa_available,
    }


def _language_code(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip().casefold().replace("_", "-")
    if not normalized or normalized in {"auto", "automatic"}:
        return None
    if normalized in _LANGUAGE_LABELS:
        return _LANGUAGE_LABELS[normalized]
    if normalized in {"en-us", "en-gb", "en-au"}:
        return "en"
    if normalized in {"hi-in"}:
        return "hi"
    return normalized.split("-", 1)[0]


def _audio_bytes(audio) -> bytes:
    if isinstance(audio, array):
        samples = array("h", audio)
        if os.name == "nt" and samples.itemsize != 2:
            raise ASRUnavailable("The captured audio format is not 16-bit PCM.")
        return samples.tobytes()
    if isinstance(audio, (bytes, bytearray, memoryview)):
        raw = bytes(audio)
        if len(raw) % 2:
            raise ASRUnavailable("The captured audio buffer is not aligned to 16-bit PCM samples.")
        return raw
    try:
        import numpy as np
        samples = np.asarray(audio)
        if samples.dtype == np.int16:
            return samples.tobytes()
        samples = np.clip(samples.astype(np.float32), -1.0, 1.0)
        return (samples * 32767.0).astype(np.int16).tobytes()
    except Exception as exc:
        raise ASRUnavailable(f"Unsupported audio buffer for local ASR: {exc}") from exc


def _write_audio_wav(audio) -> Path:
    temp_root = _data_root() / "temp"
    temp_root.mkdir(parents=True, exist_ok=True)
    cleanup_stale_audio_files(
        temp_root, prefix="vice-asr-", max_age_seconds=24 * 60 * 60
    )
    fd, filename = tempfile.mkstemp(prefix="vice-asr-", suffix=".wav", dir=temp_root)
    os.close(fd)
    path = Path(filename)
    try:
        with wave.open(str(path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(_audio_bytes(audio))
        return path
    except Exception:
        path.unlink(missing_ok=True)
        raise


def _audio_sample_count(audio) -> int:
    """Return the number of mono 16-bit samples in a supported audio buffer."""
    if isinstance(audio, (bytes, bytearray, memoryview)):
        byte_count = memoryview(audio).nbytes
        if byte_count % 2:
            raise ASRUnavailable("The captured audio buffer is not aligned to 16-bit PCM samples.")
        return byte_count // 2
    size = getattr(audio, "size", None)
    if isinstance(size, int):
        return size
    try:
        return len(audio)
    except TypeError as exc:
        raise ASRUnavailable("Could not determine the captured audio sample count.") from exc


def _usable_transcript(text: str, audio) -> bool:
    value = str(text or "").strip()
    if not value:
        return False
    words = [word for word in value.casefold().split() if any(ch.isalnum() for ch in word)]
    if not words:
        return False
    duration = max(0.1, _audio_sample_count(audio) / 16000.0)
    if len(words) > max(60, duration * 12):
        return False
    if len(words) >= 8 and len(set(words)) / len(words) < 0.25:
        return False
    return True


def _get_qwen_language(result: ASRResult | None) -> str | None:
    if not result or not result.language:
        return None
    return _language_code(result.language)


class _QwenASRWorker:
    """Persistent worker process in the isolated Transformers environment."""

    def __init__(self):
        self._lock = threading.Lock()
        self._process = None
        self._responses = queue.Queue()
        self._reader = None
        self.device = "not loaded"
        self._retry_after = 0.0
        self._last_failure_reason = ""
        atexit.register(self.shutdown)

    def _set_cooldown(self, reason: str) -> None:
        self._last_failure_reason = str(reason or "previous worker failure")
        self._retry_after = time.monotonic() + QWEN_FAILURE_COOLDOWN_SECONDS

    def _read_responses(self, process, response_queue):
        try:
            for line in iter(process.stdout.readline, ""):
                line = line.strip()
                if not line:
                    continue
                try:
                    response_queue.put(json.loads(line))
                except json.JSONDecodeError:
                    logger.warning("Ignoring malformed Qwen worker protocol output.")
        finally:
            response_queue.put({"ok": False, "error": "Qwen ASR worker exited."})

    def _stop_locked(self):
        process = self._process
        reader = self._reader
        self._process = None
        self._reader = None
        if process is None:
            if reader and reader is not threading.current_thread():
                reader.join(timeout=1)
            return
        if process.poll() is None:
            try:
                process.stdin.write(json.dumps({"command": "shutdown"}) + "\n")
                process.stdin.flush()
                process.wait(timeout=2)
            except Exception:
                try:
                    process.terminate()
                    process.wait(timeout=3)
                except Exception:
                    try:
                        process.kill()
                    except Exception:
                        pass
        for stream in (process.stdin, process.stdout):
            try:
                stream.close()
            except Exception:
                pass
        if reader and reader is not threading.current_thread():
            reader.join(timeout=1)

    def _start_locked(self):
        if self._process is not None:
            if self._process.poll() is None:
                return
            self._stop_locked()
        python = qwen_environment_python()
        model_dir = qwen_model_directory()
        worker = Path(__file__).with_name("qwen_asr_worker.py")
        if not python.is_file():
            raise ASRUnavailable(
                "Qwen3-ASR environment is not installed. Run setup_asr_models.bat."
            )
        if not qwen_model_is_ready():
            raise ASRUnavailable(
                "Qwen3-ASR model is not installed. Run setup_asr_models.bat."
            )
        if not worker.is_file():
            raise ASRUnavailable("VICE's Qwen ASR worker script is missing.")

        self._responses = queue.Queue()
        environment = _qwen_worker_environment()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            process = subprocess.Popen(
                [str(python), "-u", str(worker), "--model-dir", str(model_dir)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                bufsize=1,
                env=environment,
                creationflags=flags,
            )
        except OSError as exc:
            raise ASRUnavailable(f"Could not start the Qwen ASR worker: {exc}") from exc
        self._process = process
        response_queue = self._responses
        self._reader = threading.Thread(
            target=self._read_responses, args=(process, response_queue),
            name="ViceQwenASRReader", daemon=True,
        )
        self._reader.start()
        try:
            ready = self._responses.get(timeout=QWEN_WORKER_STARTUP_TIMEOUT_SECONDS)
        except queue.Empty as exc:
            self._stop_locked()
            self._set_cooldown("worker startup timed out")
            raise ASRUnavailable(
                f"Qwen ASR worker did not finish loading within {QWEN_WORKER_STARTUP_TIMEOUT_SECONDS} seconds."
            ) from exc
        if not ready.get("ready"):
            self._stop_locked()
            reason = str(ready.get("error") or "Qwen ASR worker failed to initialize.")
            self._set_cooldown(reason)
            raise ASRUnavailable(reason)
        self.device = str(ready.get("device") or "unknown")
        cpu_reason = str(ready.get("cpu_reason") or "")
        logger.info(
            "Qwen3-ASR worker ready on %s (model load %.3fs; free VRAM %s GiB).",
            self.device,
            float(ready.get("load_seconds") or 0.0),
            ready.get("cuda_free_gib"),
        )
        if cpu_reason:
            logger.warning("Qwen3-ASR is using CPU; voice transcription may be slower: %s", cpu_reason)

    def transcribe(self, audio, *, language=None, prompt="") -> ASRResult:
        wav_path = _write_audio_wav(audio)
        try:
            with self._lock:
                if time.monotonic() < self._retry_after:
                    raise ASRUnavailable(
                        "Qwen3-ASR is temporarily bypassed after a recent failure; "
                        f"retry reason: {self._last_failure_reason}."
                    )
                self._start_locked()
                process = self._process
                if process is None or process.poll() is not None:
                    raise ASRUnavailable("Qwen ASR worker is not running.")
                request = {
                    "audio_path": str(wav_path),
                    "language": language,
                    "prompt": str(prompt or ""),
                }
                inference_timeout = _qwen_inference_timeout(_audio_sample_count(audio))
                try:
                    process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
                    process.stdin.flush()
                    response = self._responses.get(timeout=inference_timeout)
                except (OSError, queue.Empty) as exc:
                    self._stop_locked()
                    self._set_cooldown("inference timed out or worker pipe failed")
                    raise ASRUnavailable(
                        f"Qwen ASR inference failed or timed out after {inference_timeout:.1f}s: {exc}"
                    ) from exc
                if not response.get("ok"):
                    self._stop_locked()
                    reason = str(response.get("error") or "Qwen ASR inference failed.")
                    self._set_cooldown(reason)
                    raise ASRUnavailable(reason)
                self._retry_after = 0.0
                self._last_failure_reason = ""
                logger.info(
                    "Qwen3-ASR transcription completed in %.3fs on %s.",
                    float(response.get("inference_seconds") or 0.0),
                    str(response.get("device") or self.device),
                )
                return ASRResult(
                    text=str(response.get("text") or "").strip(),
                    engine="qwen3-asr",
                    language=response.get("language"),
                )
        finally:
            wav_path.unlink(missing_ok=True)

    def shutdown(self):
        with self._lock:
            self._stop_locked()


_QWEN_WORKER = _QwenASRWorker()
_PARAKEET_RECOGNIZER = None
_PARAKEET_LOCK = threading.Lock()

def _release_faster_whisper_models() -> None:
    """Drop cached Faster-Whisper weights before another ASR provider is loaded."""
    try:
        from .voice import release_faster_whisper_models
        released = release_faster_whisper_models()
        if released:
            logger.info("Released %s cached Faster-Whisper model(s) before ASR engine switch.", released)
    except Exception:
        logger.debug("Could not release cached Faster-Whisper models.", exc_info=True)




def _parakeet_transcribe(audio) -> ASRResult:
    # Share the same PCM normalization and alignment checks used by Qwen and
    # WAV transport. This handles normalized float arrays and rejects odd
    # byte buffers before the optional native recognizer is initialized.
    pcm_audio = _audio_bytes(audio)
    model_dir = parakeet_model_directory()
    if not parakeet_model_is_ready():
        raise ASRUnavailable(
            "Parakeet TDT model is not installed. Run setup_asr_models.bat."
        )
    try:
        import numpy as np
        import sherpa_onnx
    except ImportError as exc:
        raise ASRUnavailable("The sherpa-onnx runtime is not installed.") from exc

    global _PARAKEET_RECOGNIZER
    with _PARAKEET_LOCK:
        if _PARAKEET_RECOGNIZER is None:
            try:
                _PARAKEET_RECOGNIZER = sherpa_onnx.OfflineRecognizer.from_transducer(
                    encoder=str(model_dir / "encoder.int8.onnx"),
                    decoder=str(model_dir / "decoder.int8.onnx"),
                    joiner=str(model_dir / "joiner.int8.onnx"),
                    tokens=str(model_dir / "tokens.txt"),
                    num_threads=max(2, min(4, os.cpu_count() or 2)),
                    sample_rate=16000,
                    feature_dim=80,
                    decoding_method="greedy_search",
                    model_type="nemo_transducer",
                    provider="cpu",
                )
            except Exception as exc:
                raise ASRUnavailable(f"Could not initialize Parakeet TDT: {exc}") from exc

        samples = np.frombuffer(pcm_audio, dtype=np.int16).astype(np.float32) / 32768.0
        stream = _PARAKEET_RECOGNIZER.create_stream()
        stream.accept_waveform(16000, samples)
        try:
            _PARAKEET_RECOGNIZER.decode_stream(stream)
            text = str(stream.result.text or "").strip()
        except Exception as exc:
            raise ASRUnavailable(f"Parakeet transcription failed: {exc}") from exc
    return ASRResult(text=text, engine="parakeet-tdt-0.6b-v3", language=None)


def _run_faster_whisper(transcriber, audio, *, model_size, language, initial_prompt, device, compute_type):
    if not callable(transcriber):
        raise ASRUnavailable("Faster-Whisper is unavailable and no fallback recognizer was provided.")
    try:
        text = transcriber(
            audio,
            model_size=model_size,
            language=language,
            initial_prompt=initial_prompt,
            device=device,
            compute_type=compute_type,
        )
    except Exception as exc:
        raise ASRUnavailable(f"Faster-Whisper failed: {exc}") from exc
    return ASRResult(text=str(text or "").strip(), engine="faster-whisper", language=language)


def transcribe_audio(
    audio,
    *,
    engine="auto",
    language=None,
    initial_prompt="",
    model_size="small",
    device="auto",
    compute_type="int8_float16",
    faster_whisper_transcriber=None,
) -> ASRResult:
    """Transcribe one captured utterance using the selected local provider."""
    selected = str(engine or "auto").strip().casefold().replace("_", "-")
    language_code = _language_code(language)
    prompt = str(initial_prompt or "")

    if selected == "vosk":
        raise ASRUnavailable(
            "Vosk is reserved for wake-word compatibility in VICE; it is not a full-sentence ASR engine."
        )
    if selected == "faster-whisper":
        # The persistent Qwen subprocess can otherwise keep its CUDA context and
        # weights resident while CTranslate2 loads another GPU model.
        _QWEN_WORKER.shutdown()
        result = _run_faster_whisper(
            faster_whisper_transcriber, audio, model_size=model_size,
            language=language_code, initial_prompt=prompt,
            device=device, compute_type=compute_type,
        )
        if not _usable_transcript(result.text, audio):
            raise ASRUnavailable("Faster-Whisper returned an empty or unusable transcript.")
        return result
    if selected == "qwen3-asr":
        # Keep only one GPU-capable ASR model resident at a time.
        _release_faster_whisper_models()
        if language_code and language_code not in QWEN_LANGUAGES:
            raise ASRUnavailable(
                f"Qwen3-ASR does not list '{language_code}' as a supported language. Use Auto or Faster-Whisper."
            )
        result = _QWEN_WORKER.transcribe(audio, language=language_code, prompt=prompt)
        detected_language = _get_qwen_language(result)
        if detected_language and detected_language not in QWEN_LANGUAGES:
            raise ASRUnavailable(
                f"Qwen3-ASR detected unsupported language '{detected_language}'. "
                "Use Auto or Faster-Whisper for this language."
            )
        if not _usable_transcript(result.text, audio):
            raise ASRUnavailable("Qwen3-ASR returned an empty or unusable transcript.")
        return result
    if selected == "parakeet":
        _QWEN_WORKER.shutdown()
        _release_faster_whisper_models()
        if language_code is None:
            raise ASRUnavailable(
                "Parakeet requires an explicitly selected supported language, such as English. "
                "It cannot safely auto-detect Hindi or Hinglish."
            )
        if language_code and language_code not in PARAKEET_LANGUAGES:
            raise ASRUnavailable(
                f"Parakeet TDT v3 does not support '{language_code}'. It is limited to its listed European languages."
            )
        result = _parakeet_transcribe(audio)
        if not _usable_transcript(result.text, audio):
            raise ASRUnavailable("Parakeet returned an empty or unusable transcript.")
        return result
    if selected != "auto":
        raise ASRUnavailable(f"Unknown speech-recognition engine: {engine}")

    # Auto starts with Qwen when eligible. Remove any cached Faster-Whisper
    # weights first so Qwen's startup VRAM headroom check is meaningful.
    _release_faster_whisper_models()
    qwen_result = None
    qwen_error = None
    parakeet_error = None
    if language_code is None or language_code in QWEN_LANGUAGES:
        try:
            qwen_result = _QWEN_WORKER.transcribe(
                audio, language=language_code, prompt=prompt
            )
            qwen_language = _get_qwen_language(qwen_result)
            if _usable_transcript(qwen_result.text, audio):
                if qwen_language is None or qwen_language in QWEN_LANGUAGES:
                    return qwen_result
                qwen_error = (
                    f"Qwen3-ASR detected unsupported language '{qwen_language}'."
                )
            else:
                qwen_error = "Qwen3-ASR returned an empty or unusable transcript."
        except ASRUnavailable as exc:
            qwen_error = str(exc)
            logger.info("Qwen3-ASR unavailable; evaluating local fallbacks: %s", exc)

    # Qwen has either failed or produced an unusable/unsupported result.
    # Stop its persistent process before loading a fallback model.
    _QWEN_WORKER.shutdown()
    detected_language = language_code or _get_qwen_language(qwen_result)
    if detected_language in PARAKEET_LANGUAGES and PARAKEET_AUTO_ENABLED:
        try:
            result = _parakeet_transcribe(audio)
            if _usable_transcript(result.text, audio):
                return result
        except ASRUnavailable as exc:
            parakeet_error = str(exc)
            logger.info("Parakeet unavailable; using Faster-Whisper fallback: %s", exc)
    elif detected_language in PARAKEET_LANGUAGES:
        logger.warning(
            "Skipping Parakeet in Windows Auto mode until NeMo-TDT decoding is accepted; "
            "using Faster-Whisper fallback. Explicit Parakeet selection remains available for testing."
        )

    try:
        result = _run_faster_whisper(
            faster_whisper_transcriber, audio, model_size=model_size,
            language=language_code or detected_language, initial_prompt=prompt,
            device=device, compute_type=compute_type,
        )
        if _usable_transcript(result.text, audio):
            return result
        raise ASRUnavailable("Faster-Whisper returned an empty or unusable transcript.")
    except ASRUnavailable as exc:
        details = []
        if qwen_error:
            details.append(f"Qwen3-ASR: {qwen_error}")
        if parakeet_error:
            details.append(f"Parakeet: {parakeet_error}")
        details.append(f"Faster-Whisper: {exc}")
        raise ASRUnavailable("All eligible local ASR engines failed. " + " | ".join(details)) from exc
