"""Optional offline voice capture, ASR routing, and shared microphone helpers."""
import json
import logging
import threading
import queue
import time
import tempfile
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


class VoiceUnavailable(RuntimeError):
    pass


class _SileroVADUnavailable(RuntimeError):
    pass


def _read_audio_frames(
    stream, frame_samples, *, cancel_event=None, device_changed=None,
    timeout_seconds=2.0,
):
    """Read a complete audio block without waiting forever on a stalled device."""
    try:
        available = getattr(stream, "read_available")
    except AttributeError:
        return stream.read(frame_samples)
    deadline = time.monotonic() + max(0.05, float(timeout_seconds))
    while True:
        if ((cancel_event is not None and cancel_event.is_set())
                or (device_changed is not None and device_changed.is_set())):
            return b"", False
        try:
            available_frames = int(stream.read_available)
        except Exception as exc:
            raise VoiceUnavailable(
                "The microphone stopped responding while VICE checked for audio frames."
            ) from exc
        if available_frames >= int(frame_samples):
            return stream.read(frame_samples)
        if time.monotonic() >= deadline:
            raise VoiceUnavailable(
                f"The microphone delivered no complete audio block for {timeout_seconds:g} seconds. "
                "Check the selected Windows input device and try again."
            )
        time.sleep(0.01)


_WHISPER_MODELS = {}
_WHISPER_MODEL_LOCK = threading.Lock()
_CUDA_DLL_HANDLES = []

def release_faster_whisper_models():
    """Unload cached Faster-Whisper models before switching to another ASR engine.

    Clearing the cache drops VICE's references to CTranslate2 model instances;
    Python/native runtimes release their allocations when those instances are
    collected. The function never touches Ollama or the Sherpa CPU wake detector.
    """
    with _WHISPER_MODEL_LOCK:
        released = len(_WHISPER_MODELS)
        _WHISPER_MODELS.clear()
    return released




def _prepare_cuda_dll_search():
    """Expose pip-installed NVIDIA DLL folders before CTranslate2 is imported."""
    if sys.platform != "win32":
        return
    candidates = []
    for base in (Path(sys.prefix) / "Lib" / "site-packages",):
        candidates.extend(base / "nvidia" / package / "bin" for package in (
            "cublas", "cudnn", "cuda_runtime", "cuda_nvrtc"
        ))
    existing = [str(path) for path in candidates if path.is_dir()]
    if not existing:
        return
    current = os.environ.get("PATH", "")
    additions = [path for path in existing if path.lower() not in current.lower()]
    if additions:
        os.environ["PATH"] = os.pathsep.join(additions + [current])
    if hasattr(os, "add_dll_directory"):
        for path in existing:
            try:
                _CUDA_DLL_HANDLES.append(os.add_dll_directory(path))
            except OSError:
                pass


def _resolve_cached_whisper_model(model_reference):
    """Resolve a Faster-Whisper model from disk/cache without permitting network access."""
    reference = str(model_reference or "small").strip()
    if not reference:
        raise VoiceUnavailable("No Faster-Whisper model was selected.")

    candidate = Path(reference).expanduser()
    if candidate.is_dir():
        model_path = candidate.resolve()
    elif candidate.exists() or "/" in reference or chr(92) in reference:
        raise VoiceUnavailable(
            f"Faster-Whisper model path does not exist or is not a directory: {reference}"
        )
    else:
        # Only model aliases are converted to the upstream Systran repository.
        # snapshot_download(local_files_only=True) is deliberately used so even
        # a cache miss cannot initiate a network request.
        repo_id = f"Systran/faster-whisper-{reference}"
        try:
            from huggingface_hub import snapshot_download
        except ImportError as exc:
            raise VoiceUnavailable(
                "Faster-Whisper's local model cache cannot be checked because "
                "huggingface_hub is unavailable. Install the optional voice dependencies."
            ) from exc
        try:
            cached_path = snapshot_download(repo_id=repo_id, local_files_only=True)
        except Exception as exc:
            raise VoiceUnavailable(
                f"Faster-Whisper model '{reference}' is not available in the local cache. "
                "VICE will not download speech models automatically. Use the explicit "
                "ASR model setup workflow, then retry."
            ) from exc
        model_path = Path(cached_path).expanduser().resolve()

    if not model_path.is_dir() or not (model_path / "model.bin").is_file() or not (model_path / "config.json").is_file():
        raise VoiceUnavailable(
            f"Faster-Whisper model '{reference}' is incomplete in local storage; "
            "VICE will not download missing files automatically."
        )
    return str(model_path)


def _get_whisper_model(model_size="small", device="auto", compute_type="int8_float16"):
    """Load a locally cached Faster-Whisper model; automatically fall back from CUDA to CPU."""
    from faster_whisper import WhisperModel

    model_path = None
    requested_device = str(device or "auto").lower()
    attempts = []
    if requested_device in {"auto", "cuda", "gpu"}:
        _prepare_cuda_dll_search()
        attempts.append(("cuda", compute_type or "int8_float16"))
    if requested_device in {"auto", "cpu"}:
        attempts.append(("cpu", "int8"))
    elif requested_device in {"cuda", "gpu"}:
        # CPU remains a safety fallback if the CUDA runtime is unavailable.
        attempts.append(("cpu", "int8"))
    if not attempts:
        attempts = [("cpu", "int8")]

    last_error = None
    for actual_device, actual_compute in attempts:
        key = (str(model_size), actual_device, actual_compute)
        with _WHISPER_MODEL_LOCK:
            cached = _WHISPER_MODELS.get(key)
            if cached is not None:
                return cached, actual_device
            if model_path is None:
                model_path = _resolve_cached_whisper_model(model_size)
            try:
                model = WhisperModel(
                    model_path, device=actual_device,
                    compute_type=actual_compute,
                    cpu_threads=max(2, min(os.cpu_count() or 4, 8)) if actual_device == "cpu" else 0,
                )
                _WHISPER_MODELS[key] = model
                return model, actual_device
            except Exception as exc:
                last_error = exc
    raise VoiceUnavailable(
        "Faster-Whisper could not initialize on CUDA or CPU. "
        f"Check its model files and runtime. Details: {last_error}"
    )


def _transcribe_with_faster_whisper(audio, *, model_size="small", device="auto",
                                    compute_type="int8_float16", language="auto",
                                    initial_prompt=""):
    try:
        import numpy as np
        from faster_whisper import WhisperModel  # noqa: F401 - verify optional dependency
    except ImportError as exc:
        raise VoiceUnavailable(
            "Faster-Whisper is not installed. Install faster-whisper in VICE's Python 3.12 environment."
        ) from exc

    samples = np.asarray(audio).reshape(-1).astype(np.float32)
    if samples.size == 0:
        return ""
    if samples.dtype != np.float32 or float(np.max(np.abs(samples))) > 1.0:
        samples = samples / 32768.0

    model, actual_device = _get_whisper_model(model_size, device, compute_type)
    language_value = normalize_asr_language(language)
    prompt = str(initial_prompt or "").strip() or None
    try:
        segments, _info = model.transcribe(
            samples,
            language=language_value,
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt=prompt,
        )
        return " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
    except Exception as exc:
        # A GPU inference failure can happen after a successful model load (DLL/runtime
        # mismatch or resource pressure). Retry once on CPU without changing app settings.
        if actual_device != "cuda":
            raise
        with _WHISPER_MODEL_LOCK:
            _WHISPER_MODELS.pop((str(model_size), "cuda", compute_type or "int8_float16"), None)
        cpu_model, _ = _get_whisper_model(model_size, "cpu", "int8")
        segments, _info = cpu_model.transcribe(
            samples, language=language_value, beam_size=5, vad_filter=True,
            condition_on_previous_text=False, initial_prompt=prompt,
        )
        return " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()


def _resolve_core_audio_portaudio_index(sd, endpoint, devices):
    """Match one Core Audio IMMDevice to one WASAPI capture device.

    Prefer exact IMMDevice endpoint-ID equality through PortAudio's WASAPI
    extension. Older PortAudio builds may not export that extension; only then
    allow a unique friendly-name match, and never fall back to MME/WDM aliases.
    """
    requested_name = str(endpoint.get("name", "")).strip()
    requested_id = str(endpoint.get("endpoint_id", "")).strip()
    wasapi_indexes = []
    for index, info in enumerate(devices):
        if int(info.get("max_input_channels", 0)) < 1:
            continue
        try:
            host = str(sd.query_hostapis(info["hostapi"]).get("name", ""))
        except Exception:
            host = ""
        if "wasapi" in host.casefold():
            wasapi_indexes.append(index)
    if not wasapi_indexes:
        raise VoiceUnavailable(
            f"Core Audio microphone '{requested_name}' has no matching WASAPI capture device."
        )

    from .core_audio import get_wasapi_capture_endpoint_id
    endpoint_ids = []
    for index in wasapi_indexes:
        identity = get_wasapi_capture_endpoint_id(sd, index)
        if identity is not None:
            endpoint_ids.append((index, identity))

    if endpoint_ids:
        exact = [index for index, identity in endpoint_ids if identity == requested_id]
        if len(exact) != 1:
            raise VoiceUnavailable(
                f"Core Audio endpoint '{requested_name}' matched {len(exact)} exact "
                "WASAPI endpoint IDs. VICE will not guess between devices."
            )
        return exact[0]

    # Compatibility for older PortAudio DLLs without PaWasapi_GetIMMDevice.
    named = [
        index for index in wasapi_indexes
        if str(devices[index].get("name", "")).strip().casefold() == requested_name.casefold()
    ]
    if len(named) != 1:
        raise VoiceUnavailable(
            f"Core Audio microphone '{requested_name}' maps to {len(named)} "
            "WASAPI capture devices by name. VICE will not guess between ambiguous inputs."
        )
    return named[0]


def list_input_devices_with_diagnostics(sd):
    """Return capture endpoints plus actionable diagnostics for the Voice UI."""
    try:
        devices = sd.query_devices()
    except Exception as exc:
        raise VoiceUnavailable(
            f"PortAudio could not enumerate audio devices ({type(exc).__name__}): {exc}"
        ) from exc

    results = []
    seen = set()
    ambiguous_names = set()
    input_count = sum(
        1 for info in devices
        if int(info.get("max_input_channels", 0)) >= 1
    )
    endpoint_error = None
    endpoints = []
    try:
        from .core_audio import enumerate_capture_endpoints
        endpoints = enumerate_capture_endpoints()
    except Exception as exc:
        endpoint_error = f"{type(exc).__name__}: {exc}"

    for endpoint in endpoints:
        name = str(endpoint.get("name", "")).strip()
        try:
            index = _resolve_core_audio_portaudio_index(sd, endpoint, devices)
        except VoiceUnavailable:
            ambiguous_names.add(name.casefold())
            continue
        try:
            host = str(sd.query_hostapis(devices[index]["hostapi"]).get("name", "Windows WASAPI")).strip()
        except Exception:
            host = "Windows WASAPI"
        label = f"{name} — {host}"
        if label in seen:
            label = f"{label} · {endpoint['selector'][-8:]}"
        seen.add(label)
        results.append({
            "index": index,
            "name": name,
            "hostapi": host,
            "selector": endpoint["selector"],
            "label": label,
            "identity_kind": endpoint.get("identity_kind"),
        })

    for index, info in enumerate(devices):
        if int(info.get("max_input_channels", 0)) < 1:
            continue
        name = str(info.get("name", "")).strip()
        if not name or name.casefold() in ambiguous_names:
            continue
        try:
            host = str(sd.query_hostapis(info["hostapi"]).get("name", "Unknown audio API")).strip()
        except Exception:
            host = "Unknown audio API"
        label = f"{name} — {host}"
        if label in seen:
            continue
        seen.add(label)
        results.append({
            "index": index,
            "name": name,
            "hostapi": host,
            "selector": f"{host}::{name}",
            "label": label,
            "identity_kind": "hostapi-name",
        })

    host_apis = []
    try:
        host_apis = [
            str(item.get("name", "Unknown"))
            for item in sd.query_hostapis()
        ]
    except Exception as exc:
        host_apis = [f"Host API query failed: {type(exc).__name__}: {exc}"]

    diagnostics = {
        "portaudio_devices": len(devices),
        "input_devices": input_count,
        "core_audio_endpoints": len(endpoints),
        "listed_devices": len(results),
        "host_apis": host_apis,
        "core_audio_error": endpoint_error,
    }
    return results, diagnostics


def list_input_devices(sd):
    """Backward-compatible list-only interface for existing voice callers."""
    devices, _diagnostics = list_input_devices_with_diagnostics(sd)
    return devices


def resolve_input_device(sd, selector=None):
    """Resolve default, legacy name/index, or a host-API-qualified microphone selector."""
    value = str(selector or "default").strip()
    if not value or value.casefold() in {"default", "windows default"}:
        try:
            from .core_audio import get_default_capture_endpoint
            endpoint = get_default_capture_endpoint()
        except Exception as exc:
            raise VoiceUnavailable(
                f"Could not resolve Windows' default microphone through Core Audio: {exc}"
            ) from exc
        if endpoint is None:
            # Non-Windows or optional Pycaw support is unavailable.
            return None
        try:
            devices = sd.query_devices()
        except Exception as exc:
            raise VoiceUnavailable(f"Could not enumerate microphone devices: {exc}") from exc
        return _resolve_core_audio_portaudio_index(sd, endpoint, devices)
    try:
        devices = sd.query_devices()
    except Exception as exc:
        raise VoiceUnavailable(f"Could not enumerate microphone devices: {exc}") from exc
    if value.isdecimal():
        index = int(value)
        if index < 0 or index >= len(devices) or int(devices[index].get("max_input_channels", 0)) < 1:
            raise VoiceUnavailable(f"Configured microphone device index {index} is unavailable.")
        return index

    if value.startswith(("coreaudio-stable:", "coreaudio-endpoint:")):
        try:
            from .core_audio import resolve_capture_endpoint
            endpoint = resolve_capture_endpoint(value)
        except Exception as exc:
            raise VoiceUnavailable(str(exc)) from exc
        return _resolve_core_audio_portaudio_index(sd, endpoint, devices)

    requested_host = None
    requested_name = value
    if "::" in value:
        requested_host, requested_name = value.split("::", 1)
        requested_host = requested_host.strip().casefold()
        requested_name = requested_name.strip()

    matches = []
    for index, info in enumerate(devices):
        if int(info.get("max_input_channels", 0)) < 1:
            continue
        if str(info.get("name", "")).strip().casefold() != requested_name.casefold():
            continue
        host = ""
        try:
            host = str(sd.query_hostapis(info["hostapi"]).get("name", ""))
        except Exception:
            pass
        if requested_host is None or host.casefold() == requested_host:
            matches.append((index, host.casefold()))
    if not matches:
        names = list(dict.fromkeys(
            f"{info.get('name', '')} ({sd.query_hostapis(info['hostapi']).get('name', 'Unknown API')})"
            for info in devices
            if int(info.get("max_input_channels", 0)) > 0
        ))
        raise VoiceUnavailable(
            f"Configured microphone '{value}' was not found. Available inputs: "
            + (", ".join(names) or "none")
        )
    if requested_host is None:
        wasapi = [index for index, host in matches if "wasapi" in host]
        selected = wasapi if wasapi else [index for index, _host in matches]
    else:
        selected = [index for index, _host in matches]
    if len(selected) != 1:
        raise VoiceUnavailable(
            f"Configured microphone '{value}' matches {len(selected)} capture devices. "
            "VICE will not guess between ambiguous inputs; select a uniquely identified endpoint."
        )
    return selected[0]


def _silero_vad_model_path():
    """Return the persistent LocalAppData cache path for the optional Silero VAD model."""
    from .asr import _data_root
    return _data_root() / "models" / "silero-vad" / "silero_vad.onnx"


def _audio_spectrum_levels(frame):
    """Return normalized RMS plus real FFT band levels from an existing VICE PCM frame."""
    try:
        import numpy as np
    except ImportError:
        return None
    values = np.asarray(frame, dtype=np.float32)
    if values.size == 0:
        return (0.0, 0.0, 0.0, 0.0)
    window_size = 512
    samples = np.zeros(window_size, dtype=np.float32)
    count = min(window_size, int(values.size))
    samples[-count:] = values[-count:] / 32768.0
    rms = min(1.0, float(np.sqrt(np.mean(samples * samples))) * 4.0)
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(window_size)))
    spectrum /= (window_size * 0.25)
    n = len(spectrum)
    bass = float(np.mean(spectrum[1:max(2, int(n * 0.14))]) * 2.4)
    mid = float(np.mean(spectrum[max(2, int(n * 0.14)):max(4, int(n * 0.48))]) * 2.4)
    treble = float(np.mean(spectrum[max(4, int(n * 0.48)):]) * 2.4)
    return (
        rms,
        min(1.0, max(0.0, bass)),
        min(1.0, max(0.0, mid)),
        min(1.0, max(0.0, treble)),
    )


def _capture_speech_frames_silero(
    stream, *, vad_model_path, sample_rate=16000, frame_ms=30,
    max_seconds=30, silence_seconds=0.85, start_timeout_seconds=8,
    speech_threshold=180, device_changed=None, cancel_event=None, on_first_frame=None,
    on_audio_level=None, on_audio_spectrum=None,
):
    """Capture one utterance using Sherpa-ONNX Silero VAD with an RMS safety trigger."""
    from array import array
    from collections import deque
    import math

    try:
        import numpy as np
        import sherpa_onnx

        config = sherpa_onnx.VadModelConfig()
        config.silero_vad.model = str(vad_model_path)
        config.silero_vad.threshold = 0.35
        # Let the detector signal an end quickly; the capture loop then applies
        # the user's longer silence boundary to avoid cutting natural pauses.
        config.silero_vad.min_silence_duration = 0.05
        config.silero_vad.min_speech_duration = 0.10
        config.silero_vad.max_speech_duration = float(max_seconds)
        config.silero_vad.window_size = 512
        config.sample_rate = int(sample_rate)
        config.num_threads = 1
        config.provider = "cpu"
        vad = sherpa_onnx.VoiceActivityDetector(
            config, buffer_size_in_seconds=min(65.0, float(max_seconds) + 5.0)
        )
        vad_stream = vad.create_stream()
        required_vad_methods = (
            "is_ready", "process", "is_speech_detected", "empty", "pop", "flush"
        )
        if any(not callable(getattr(vad, name, None)) for name in required_vad_methods):
            raise RuntimeError("Installed Sherpa-ONNX VAD API is incomplete.")
        if not callable(getattr(vad_stream, "accept_waveform", None)):
            raise RuntimeError("Sherpa-ONNX VAD stream cannot accept audio.")
    except Exception as exc:
        raise _SileroVADUnavailable(str(exc)) from exc

    frame_samples = max(1, int(sample_rate * frame_ms / 1000))
    silence_limit = max(1, int(float(silence_seconds) * 1000 / frame_ms))
    start_limit = max(1, int(float(start_timeout_seconds) * 1000 / frame_ms))
    speech_limit = max(1, int(float(max_seconds) * 1000 / frame_ms))
    pre_roll = deque(maxlen=max(1, int(300 / frame_ms)))
    captured = array("h")
    noise_floor = 55.0
    speech_run = 0
    silence_run = 0
    speech_started = False
    start_mode = None
    speech_samples = 0
    ready_notified = False

    try:
        for frame_index in range(start_limit + speech_limit):
            if ((device_changed is not None and device_changed.is_set())
                    or (cancel_event is not None and cancel_event.is_set())):
                break
            data, _overflowed = _read_audio_frames(
                stream, frame_samples, cancel_event=cancel_event,
                device_changed=device_changed,
            )
            if data is not None and len(data) > 0 and not ready_notified:
                ready_notified = True
                if on_first_frame is not None:
                    try:
                        on_first_frame()
                    except Exception:
                        logger.warning("Voice first-frame callback failed.")
            raw = bytes(data)
            if len(raw) % 2:
                raw = raw[:-1]
            frame = array("h")
            frame.frombytes(raw)
            if not frame:
                continue
            if len(frame) > frame_samples:
                del frame[frame_samples:]
            elif len(frame) < frame_samples:
                frame.extend([0] * (frame_samples - len(frame)))

            vad_samples = np.asarray(frame, dtype=np.float32) / 32768.0
            try:
                vad_stream.accept_waveform(int(sample_rate), vad_samples)
                while vad.is_ready(vad_stream):
                    vad.process(vad_stream)
                vad_detected = bool(vad.is_speech_detected(vad_stream))
            except Exception as exc:
                # A native VAD runtime can fail after successful initialization
                # (for example, a driver/runtime mismatch). Fall back to the
                # adaptive RMS detector rather than losing the whole voice turn.
                raise _SileroVADUnavailable(
                    f"Silero VAD failed during audio processing: {type(exc).__name__}: {exc}"
                ) from exc

            rms = math.sqrt(sum(sample * sample for sample in frame) / len(frame))
            if on_audio_level is not None:
                try:
                    on_audio_level(min(1.0, rms / 8000.0))
                except Exception:
                    logger.debug("Microphone audio-level callback failed.", exc_info=True)
            if on_audio_spectrum is not None:
                try:
                    levels = _audio_spectrum_levels(frame)
                    if levels is not None:
                        on_audio_spectrum(*levels)
                except Exception:
                    logger.debug("Microphone FFT callback failed.", exc_info=True)
            threshold = max(float(speech_threshold), min(500.0, noise_floor * 1.8))

            if not speech_started:
                pre_roll.append(frame)
                if vad_detected:
                    speech_started = True
                    start_mode = "silero"
                elif rms >= threshold:
                    speech_run += 1
                    if speech_run >= 2:
                        speech_started = True
                        start_mode = "rms"
                else:
                    speech_run = 0
                    noise_floor = (noise_floor * 0.92) + (rms * 0.08)
                if speech_started:
                    for buffered in pre_roll:
                        captured.extend(buffered)
                    pre_roll.clear()
                    speech_samples = len(captured)
                elif frame_index + 1 >= start_limit:
                    break
            else:
                captured.extend(frame)
                speech_samples += len(frame)
                if start_mode == "silero":
                    silence_run = 0 if vad_detected else silence_run + 1
                else:
                    silence_run = 0 if rms >= threshold else silence_run + 1

            # We only need the live speech state; discard completed segments
            # so the detector's bounded internal queue cannot grow.
            while not vad.empty(vad_stream):
                vad.pop(vad_stream)

            if speech_started and speech_samples >= sample_rate * 0.25 and silence_run >= silence_limit:
                break
            if speech_samples >= sample_rate * float(max_seconds):
                break
    finally:
        try:
            vad.flush(vad_stream)
            while not vad.empty(vad_stream):
                vad.pop(vad_stream)
        except Exception:
            pass

    return captured


def _capture_speech_frames(
    stream, *, sample_rate=16000, frame_ms=30, max_seconds=30,
    silence_seconds=0.85, start_timeout_seconds=8, speech_threshold=180,
    device_changed=None, vad_model_path=None, cancel_event=None, on_first_frame=None,
    on_audio_level=None, on_audio_spectrum=None,
):
    """Prefer Silero VAD when installed; preserve adaptive RMS as a safe fallback."""
    model_path = Path(vad_model_path) if vad_model_path else _silero_vad_model_path()
    if model_path.is_file():
        try:
            return _capture_speech_frames_silero(
                stream, vad_model_path=model_path, sample_rate=sample_rate,
                frame_ms=frame_ms, max_seconds=max_seconds,
                silence_seconds=silence_seconds,
                start_timeout_seconds=start_timeout_seconds,
                speech_threshold=speech_threshold,
                device_changed=device_changed,
                cancel_event=cancel_event, on_first_frame=on_first_frame,
                on_audio_level=on_audio_level,
                on_audio_spectrum=on_audio_spectrum,
            )
        except _SileroVADUnavailable as exc:
            logger.warning("Silero VAD unavailable; using adaptive RMS capture: %s", exc)
    return _capture_speech_frames_rms(
        stream, sample_rate=sample_rate, frame_ms=frame_ms,
        max_seconds=max_seconds, silence_seconds=silence_seconds,
        start_timeout_seconds=start_timeout_seconds,
        speech_threshold=speech_threshold, device_changed=device_changed,
        cancel_event=cancel_event, on_first_frame=on_first_frame,
        on_audio_level=on_audio_level,
        on_audio_spectrum=on_audio_spectrum,
    )


def _capture_speech_frames_rms(stream, *, sample_rate=16000, frame_ms=30,
                            max_seconds=30, silence_seconds=0.85,
                            start_timeout_seconds=8, speech_threshold=180,
                            device_changed=None, cancel_event=None, on_first_frame=None,
                            on_audio_level=None, on_audio_spectrum=None):
    """Collect microphone frames until speech ends, with pre-roll and bounded limits.

    This lightweight local VAD uses adaptive RMS energy so capture length follows
    the user's speech instead of a fixed recording timer. Faster-Whisper applies
    its own VAD again during transcription.
    """
    from array import array
    from collections import deque
    import math

    frame_samples = max(1, int(sample_rate * frame_ms / 1000))
    silence_limit = max(1, int(float(silence_seconds) * 1000 / frame_ms))
    start_limit = max(1, int(float(start_timeout_seconds) * 1000 / frame_ms))
    speech_limit = max(1, int(float(max_seconds) * 1000 / frame_ms))
    pre_roll = deque(maxlen=max(1, int(300 / frame_ms)))
    captured = array("h")
    noise_floor = 55.0
    speech_run = 0
    silence_run = 0
    speech_started = False
    speech_samples = 0
    ready_notified = False

    for frame_index in range(start_limit + speech_limit):
        if ((device_changed is not None and device_changed.is_set())
                or (cancel_event is not None and cancel_event.is_set())):
            break
        data, _overflowed = _read_audio_frames(
            stream, frame_samples, cancel_event=cancel_event,
            device_changed=device_changed,
        )
        if data is not None and len(data) > 0 and not ready_notified:
            ready_notified = True
            if on_first_frame is not None:
                try:
                    on_first_frame()
                except Exception:
                    logger.warning("Voice first-frame callback failed.")
        raw = bytes(data)
        if len(raw) % 2:
            raw = raw[:-1]
        frame = array("h")
        frame.frombytes(raw)
        if not frame:
            continue
        if len(frame) > frame_samples:
            del frame[frame_samples:]
        elif len(frame) < frame_samples:
            frame.extend([0] * (frame_samples - len(frame)))

        rms = math.sqrt(sum(sample * sample for sample in frame) / len(frame))
        if on_audio_level is not None:
            try:
                on_audio_level(min(1.0, rms / 8000.0))
            except Exception:
                logger.debug("Microphone audio-level callback failed.", exc_info=True)
        if on_audio_spectrum is not None:
            try:
                levels = _audio_spectrum_levels(frame)
                if levels is not None:
                    on_audio_spectrum(*levels)
            except Exception:
                logger.debug("Microphone FFT callback failed.", exc_info=True)
        threshold = max(float(speech_threshold), min(500.0, noise_floor * 1.8))

        if not speech_started:
            pre_roll.append(frame)
            if rms >= threshold:
                speech_run += 1
            else:
                speech_run = 0
                noise_floor = (noise_floor * 0.92) + (rms * 0.08)
            if speech_run >= 2:
                speech_started = True
                for buffered in pre_roll:
                    captured.extend(buffered)
                pre_roll.clear()
                speech_samples = len(captured)
            elif frame_index + 1 >= start_limit:
                break
            continue

        captured.extend(frame)
        speech_samples += len(frame)
        if rms >= threshold:
            silence_run = 0
        else:
            silence_run += 1

        if speech_samples >= sample_rate * 0.25 and silence_run >= silence_limit:
            break
        if speech_samples >= sample_rate * float(max_seconds):
            break

    return captured


_ASR_LANGUAGE_ALIASES = {
    "english": "en",
    "hindi": "hi",
    "marathi": "mr",
    "urdu": "ur",
    "gujarati": "gu",
    "bengali": "bn",
    "tamil": "ta",
    "telugu": "te",
    "kannada": "kn",
    "punjabi": "pa",
    "malayalam": "ml",
}


def normalize_asr_language(language):
    """Normalize common language labels to Whisper/Qwen language codes."""
    value = str(language or "auto").strip().lower().replace("_", "-")
    if value in {"", "auto", "none"}:
        return None
    if value in _ASR_LANGUAGE_ALIASES:
        return _ASR_LANGUAGE_ALIASES[value]
    if value in {"en-us", "en-gb"}:
        return "en"
    return value



def _select_capture_channels(sd, device, *, sample_rate=None):
    """Prefer stereo only when it is supported at the rate selected for capture.

    Device drivers can expose stereo at their native rate but only mono at
    16 kHz. Testing stereo against the default rate and then opening a 16 kHz
    stream with two channels produces an invalid PortAudio configuration.
    """
    query = getattr(sd, "query_devices", None)
    check = getattr(sd, "check_input_settings", None)
    if not callable(query) or not callable(check):
        return 1
    try:
        info = query(device, "input") if device is not None else query(kind="input")
        maximum = max(1, min(2, int(info.get("max_input_channels", 1))))
        rate = (
            int(sample_rate) if sample_rate is not None
            else int(round(float(info.get("default_samplerate") or 16000)))
        )
    except (TypeError, ValueError, OSError):
        return 1
    if maximum >= 2:
        try:
            check(device=device, channels=2, dtype="int16", samplerate=rate)
            return 2
        except Exception:
            pass
    return 1


class _MonoInputStream:
    """Convert interleaved int16 input to the strongest mono channel per frame."""
    def __init__(self, stream, channels):
        self._stream = stream
        self._channels = max(1, int(channels))

    @property
    def read_available(self):
        return self._stream.read_available

    def read(self, frame_samples):
        from array import array
        data, overflowed = self._stream.read(frame_samples)
        if self._channels == 1:
            return data, overflowed
        raw = bytes(data)
        samples = array("h")
        samples.frombytes(raw[:len(raw) - (len(raw) % 2)])
        usable = len(samples) - (len(samples) % self._channels)
        if usable <= 0:
            return b"", overflowed
        frames = usable // self._channels
        energy = [0] * self._channels
        for frame_index in range(frames):
            offset = frame_index * self._channels
            for channel in range(self._channels):
                value = samples[offset + channel]
                energy[channel] += value * value
        strongest = max(range(self._channels), key=lambda channel: energy[channel])
        mono = array("h", (samples[index * self._channels + strongest] for index in range(frames)))
        return mono.tobytes(), overflowed

def _select_capture_sample_rate(sd, device, *, target_rate=16000):
    """Use 16 kHz directly when supported; otherwise use the device's native rate."""
    check_input_settings = getattr(sd, "check_input_settings", None)
    query_devices = getattr(sd, "query_devices", None)
    # Lightweight test doubles and older sounddevice wrappers may not expose
    # capability-query methods. Preserve their historical 16 kHz contract.
    if not callable(check_input_settings) or not callable(query_devices):
        return int(target_rate)
    try:
        check_input_settings(
            device=device, channels=1, dtype="int16", samplerate=target_rate
        )
        return int(target_rate)
    except Exception:
        info = query_devices(device, "input") if device is not None else query_devices(kind="input")
        native_rate = int(round(float(info.get("default_samplerate") or 0)))
        if native_rate <= 0:
            raise VoiceUnavailable(
                "The selected microphone does not report a usable native sample rate."
            )
        try:
            sd.check_input_settings(
                device=device, channels=1, dtype="int16", samplerate=native_rate
            )
        except Exception as exc:
            raise VoiceUnavailable(
                f"The selected microphone does not support its reported native rate "
                f"of {native_rate} Hz: {exc}"
            ) from exc
        return native_rate


class _ResampledInputStream:
    """Adapt a native-rate mono int16 stream to fixed-size 16 kHz reads for VAD."""

    def __init__(self, stream, *, input_rate, output_rate=16000):
        if int(input_rate) == int(output_rate):
            raise ValueError("A resampling adapter is unnecessary when rates match.")
        try:
            import av
            import numpy as np
        except ImportError as exc:
            raise VoiceUnavailable(
                "This microphone requires sample-rate conversion, but PyAV is unavailable. "
                "Install the Faster-Whisper voice dependencies and retry."
            ) from exc

        self._stream = stream
        self._av = av
        self._np = np
        self._input_rate = int(input_rate)
        self._output_rate = int(output_rate)
        self._resampler = av.AudioResampler(
            format="s16", layout="mono", rate=self._output_rate
        )
        self._pending = bytearray()

    @property
    def read_available(self):
        """Expose target-rate availability for the bounded audio-read watchdog."""
        available = int(self._stream.read_available)
        return max(0, int(available * self._output_rate / self._input_rate))

    def read(self, frame_samples):
        """Return exactly frame_samples mono int16 samples at the target rate."""
        frame_samples = int(frame_samples)
        required_bytes = frame_samples * 2
        overflowed = False
        while len(self._pending) < required_bytes:
            input_samples = max(
                1, int(round(frame_samples * self._input_rate / self._output_rate))
            )
            data, input_overflow = self._stream.read(input_samples)
            overflowed = overflowed or bool(input_overflow)
            if isinstance(data, (bytes, bytearray, memoryview)):
                samples = self._np.frombuffer(data, dtype=self._np.int16)
            else:
                samples = self._np.asarray(data, dtype=self._np.int16)
            if samples.ndim == 2:
                samples = samples[:, 0]
            samples = samples.reshape(-1)
            if samples.size == 0:
                continue

            frame = self._av.AudioFrame.from_ndarray(
                samples.reshape(1, -1).copy(), format="s16", layout="mono"
            )
            frame.sample_rate = self._input_rate
            for converted in self._resampler.resample(frame):
                output = self._np.asarray(
                    converted.to_ndarray(), dtype=self._np.int16
                ).reshape(-1)
                self._pending.extend(output.tobytes())

        chunk = bytes(self._pending[:required_bytes])
        del self._pending[:required_bytes]
        result = self._np.frombuffer(chunk, dtype=self._np.int16).reshape(-1, 1)
        return result, overflowed


def listen_once(model_path: str, seconds: int = 30, *, engine: str = "auto",
                model_size: str = "small", device: str = "auto",
                compute_type: str = "int8_float16", language: str = "auto",
                initial_prompt: str = "", silence_seconds: float = 0.85,
                start_timeout_seconds: float = 8, input_device=None, cancel_event=None,
                on_stream_ready=None, on_stream_open=None, on_audio_level=None,
                on_audio_spectrum=None, on_stream_reconnecting=None) -> str:
    """Capture until speech ends (or a safety limit), then route to local ASR providers."""
    selected_engine = str(engine or "auto").strip().lower().replace("_", "-")
    if selected_engine == "vosk":
        raise VoiceUnavailable(
            "Vosk ASR is not supported. Choose auto, Qwen3-ASR, Parakeet, or Faster-Whisper."
        )
    if selected_engine not in {"auto", "qwen3-asr", "parakeet", "faster-whisper"}:
        raise VoiceUnavailable(f"Unsupported speech recognition engine: {selected_engine}")
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise VoiceUnavailable(
            "Offline speech input is optional. Install sounddevice in VICE's Python environment."
        ) from exc

    capture_acquired = False
    try:
        from .microphone_capture import acquire_microphone_capture, release_microphone_capture
        capture_acquired = acquire_microphone_capture(
            "speech-capture", cancel_event=cancel_event,
            timeout_seconds=max(2.0, min(float(start_timeout_seconds), 15.0)),
        )
        if not capture_acquired:
            if cancel_event is not None and cancel_event.is_set():
                return ""
            raise VoiceUnavailable(
                "The VICE microphone is already owned by another capture session. "
                "Stop the other listener and try again."
            )
        max_seconds = max(3, min(float(seconds), 60))
        frame_samples = int(16000 * 30 / 1000)
        device_changed = threading.Event()
        monitor = None
        try:
            from .core_audio import register_capture_device_notifications
            monitor = register_capture_device_notifications(device_changed.set)
        except Exception:
            monitor = None

        def notify_stream_reconnecting(message):
            if not callable(on_stream_reconnecting):
                return
            try:
                on_stream_reconnecting(str(message))
            except Exception:
                logger.debug("Voice stream-reconnecting callback failed.", exc_info=True)

        reconnect_message = (
            "Windows default microphone changed; reopening the capture stream."
        )

        try:
            audio = None
            for attempt in range(4):
                if cancel_event is not None and cancel_event.is_set():
                    return ""
                device_changed.clear()
                try:
                    selected_input = resolve_input_device(sd, input_device)
                except VoiceUnavailable:
                    # Windows may report the endpoint-change notification just
                    # before the new default endpoint becomes enumerable.
                    if monitor is not None and attempt < 3:
                        device_changed.wait(0.25)
                        if device_changed.is_set():
                            notify_stream_reconnecting(reconnect_message)
                            continue
                    raise
                try:
                    capture_rate = _select_capture_sample_rate(sd, selected_input)
                    capture_channels = _select_capture_channels(sd, selected_input, sample_rate=capture_rate)
                    capture_frame_samples = int(capture_rate * 30 / 1000)
                    with sd.InputStream(
                        samplerate=capture_rate, channels=capture_channels, dtype="int16",
                        blocksize=capture_frame_samples, device=selected_input,
                    ) as native_stream:
                        if callable(on_stream_open):
                            try:
                                on_stream_open()
                            except Exception:
                                logger.debug("Voice stream-open callback failed.", exc_info=True)
                        if cancel_event is not None and cancel_event.is_set():
                            return ""
                        mono_stream = _MonoInputStream(native_stream, capture_channels)
                        if capture_rate == 16000:
                            stream = mono_stream
                            audio = _capture_speech_frames(
                                stream, sample_rate=16000, frame_ms=30,
                                max_seconds=max_seconds, silence_seconds=silence_seconds,
                                start_timeout_seconds=start_timeout_seconds,
                                device_changed=device_changed,
                                vad_model_path=_silero_vad_model_path(),
                                cancel_event=cancel_event,
                                on_first_frame=on_stream_ready,
                                on_audio_level=on_audio_level,
                                on_audio_spectrum=on_audio_spectrum,
                            )
                        else:
                            stream = _ResampledInputStream(
                                mono_stream, input_rate=capture_rate, output_rate=16000
                            )
                            audio = _capture_speech_frames(
                                stream, sample_rate=16000, frame_ms=30,
                                max_seconds=max_seconds, silence_seconds=silence_seconds,
                                start_timeout_seconds=start_timeout_seconds,
                                device_changed=device_changed,
                                vad_model_path=_silero_vad_model_path(),
                                cancel_event=cancel_event,
                                on_first_frame=on_stream_ready,
                                on_audio_level=on_audio_level,
                                on_audio_spectrum=on_audio_spectrum,
                            )
                except Exception:
                    # Some drivers terminate read() before the Core Audio
                    # notification arrives. Give the callback a brief chance
                    # to signal a real endpoint transition before failing.
                    if monitor is not None and attempt < 3:
                        device_changed.wait(0.25)
                        if device_changed.is_set():
                            notify_stream_reconnecting(reconnect_message)
                            continue
                    raise
                if cancel_event is not None and cancel_event.is_set():
                    return ""
                if device_changed.is_set():
                    if attempt < 3:
                        notify_stream_reconnecting(reconnect_message)
                        continue
                    raise VoiceUnavailable(
                        "The default microphone kept changing during capture. "
                        "Try again after Windows finishes switching audio devices."
                    )
                break
        finally:
            if monitor is not None:
                try:
                    monitor.close()
                except Exception:
                    pass
            if capture_acquired:
                release_microphone_capture("speech-capture")
                capture_acquired = False

        if not audio:
            return ""

        from .asr import ASRUnavailable, transcribe_audio
        try:
            result = transcribe_audio(
                audio,
                engine=selected_engine,
                language=normalize_asr_language(language),
                initial_prompt=initial_prompt,
                model_size=model_size,
                device=device,
                compute_type=compute_type,
                faster_whisper_transcriber=_transcribe_with_faster_whisper,
            )
        except ASRUnavailable as exc:
            raise VoiceUnavailable(str(exc)) from exc
        return result.text
    except VoiceUnavailable:
        raise
    except Exception as exc:
        raise VoiceUnavailable(f"Microphone or speech recognition error: {exc}") from exc
    finally:
        if capture_acquired:
            release_microphone_capture("speech-capture")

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
        # Serialize producer enqueue with Stop Speech queue flushing/barrier
        # insertion. A response submitted after stop() returns must never be
        # swept away by a stop operation that was already in progress.
        self._queue_lock = threading.Lock()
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
        # Do not silently truncate a valid assistant reply. The UI may show a
        # long answer in full, and voice output must preserve the same content.
        self._ensure_worker()
        with self._queue_lock:
            queued_item = (value, self._on_finished)
            while True:
                try:
                    self._queue.put_nowait(queued_item)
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
        try:
            if self.engine_mode in {"auto", "piper"} and self.piper_voice_id:
                if self._run_piper() or self._shutdown.is_set():
                    return
            self._run_windows()
        finally:
            # If both speech engines fail before their normal completion path,
            # release the UI's speaking state instead of leaving VICE stuck.
            if self._error and self._on_finished:
                try:
                    self._on_finished()
                except Exception:
                    pass

    def _run_piper(self):
        from .audio_temp import cleanup_stale_audio_files
        cleanup_stale_audio_files(
            tempfile.gettempdir(), prefix="vice-tts-", max_age_seconds=24 * 60 * 60
        )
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
                # Stop Speech inserts a queue barrier after flushing pending
                # utterances. Consume it before the next fresh utterance so an
                # idle stop cannot leave a stale cancellation flag that drops
                # the next response.
                if item is None:
                    self._stop_requested.clear()
                    continue
                if isinstance(item, tuple) and len(item) == 2:
                    utterance, finished_callback = item
                else:
                    # Keep compatibility with callers/tests that enqueue a raw
                    # utterance directly rather than going through speak().
                    utterance, finished_callback = item, self._on_finished
                pending_item = item
                if self._stop_requested.is_set():
                    self._stop_requested.clear()
                    pending_item = None
                    continue
                temp_path = None
                completed = False
                self._speaking.set()
                try:
                    with tempfile.NamedTemporaryFile(
                        prefix="vice-tts-", suffix=".wav", delete=False
                    ) as temp:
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
                        voice.synthesize_wav(utterance, wav_file, syn_config=synthesis)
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
                    completed = True
                finally:
                    self._speaking.clear()
                    if temp_path:
                        try:
                            temp_path.unlink(missing_ok=True)
                        except OSError:
                            pass
                    # A failed Piper utterance is retried through Windows TTS;
                    # do not report it finished before the fallback has spoken.
                    if completed and finished_callback:
                        try:
                            finished_callback()
                        except Exception:
                            pass
                if self._stop_requested.is_set():
                    self._stop_requested.clear()
                pending_item = None
            return True
        except Exception:
            # Preserve the in-flight utterance so the Windows fallback can speak it.
            if pending_item:
                # Serialize fallback requeue with stop(). If Stop Speech wins
                # the lock, its cancellation flag/barrier prevents an old Piper
                # item from being resurrected behind the barrier.
                with self._queue_lock:
                    if not self._shutdown.is_set() and not self._stop_requested.is_set():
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
            finished_callbacks = []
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
                        if isinstance(item, tuple) and len(item) == 2:
                            utterance, finished_callback = item
                        else:
                            utterance, finished_callback = item, self._on_finished
                        engine.say(utterance)
                        if finished_callback:
                            finished_callbacks.append(finished_callback)
                    engine.iterate()
                    busy_now = bool(engine.isBusy())
                    if busy_now:
                        self._speaking.set()
                    elif finished_callbacks or self._speaking.is_set():
                        self._speaking.clear()
                        callbacks, finished_callbacks = finished_callbacks, []
                        for callback in callbacks:
                            try:
                                callback()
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
        # Make queue flushing and the barrier atomic relative to speak(). A
        # concurrent response either enters before this stop and is cancelled,
        # or enters after the barrier and remains eligible for playback.
        with self._queue_lock:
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
            # Wake a Piper worker blocked on an empty queue and make cancellation
            # ordering explicit: new utterances are queued after this barrier.
            # The Windows TTS loop safely ignores the same None marker.
            self._queue.put_nowait(None)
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



def inspect_voice_setup(model_path: str, input_device="default", keyword_model_path=None):
    """Return readiness checks for the configured microphone and local voice engines."""
    import importlib.util

    checks = []

    def add(name, ok, detail, required=True):
        checks.append({
            "check": name, "ready": bool(ok), "required": bool(required),
            "detail": str(detail)[:400],
        })

    modules = {}
    for label, module in (
        ("Faster-Whisper speech recognition", "faster_whisper"),
        ("Microphone audio input", "sounddevice"),
        ("NumPy audio processing", "numpy"),
        ("Local speech output", "pyttsx3"),
        ("Piper neural speech output", "piper"),
        ("Sherpa ONNX keyword spotting", "sherpa_onnx"),
        ("Windows Core Audio endpoint support", "pycaw"),
    ):
        try:
            present = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            present = False
        modules[module] = present
        if present and module == "faster_whisper":
            detail = "Available multilingual fallback recognizer; Qwen and Parakeet are preferred when installed and language-compatible."
        elif present:
            detail = "Installed."
        elif module == "piper":
            detail = "Optional: install piper-tts and a local voice model to enable neural voices."
        elif module == "sherpa_onnx":
            detail = "Sherpa-ONNX runtime for streaming CPU wake-word detection and optional Parakeet ASR."
        elif module == "pycaw":
            detail = "Direct Core Audio default endpoint lookup and device-change notifications; PortAudio WASAPI endpoint IDs are preferred for mapping."
        elif module == "faster_whisper":
            detail = "Missing package: faster-whisper. Install the ASR models or restore Faster-Whisper for full-sentence speech input."
        else:
            detail = f"Missing package: {module}. Run setup_voice_model.bat."
        add(label, present, detail, required=module not in {"piper", "sherpa_onnx"})

    try:
        from .asr import get_asr_status
        asr_status = get_asr_status()
    except Exception as exc:
        asr_status = {
            "qwen_ready": False,
            "parakeet_ready": False,
            "faster_whisper_ready": modules["faster_whisper"],
        }
        add("ASR model diagnostics", False, f"Could not inspect ASR model status: {exc}")

    add(
        "Qwen3-ASR 0.6B",
        asr_status.get("qwen_ready", False),
        "Isolated Python 3.12 worker and local model are ready."
        if asr_status.get("qwen_ready") else
        "Optional primary multilingual model is not installed; run setup_asr_models.bat. Auto mode can use available fallbacks.",
        required=False,
    )
    add(
        "Parakeet TDT 0.6B v3",
        asr_status.get("parakeet_ready", False),
        "Local int8 ONNX model and sherpa-onnx runtime are ready."
        if asr_status.get("parakeet_ready") else
        "Optional English/European-language fallback is not installed; run setup_asr_models.bat.",
        required=False,
    )

    vad_model = _silero_vad_model_path()
    try:
        vad_model_ok = vad_model.is_file() and vad_model.stat().st_size == 643854
    except OSError:
        vad_model_ok = False
    vad_ready = bool(vad_model_ok and modules["sherpa_onnx"])
    if vad_ready:
        vad_detail = f"Silero VAD ONNX model and Sherpa-ONNX runtime are ready at {vad_model}."
    elif not modules["sherpa_onnx"]:
        vad_detail = "Sherpa-ONNX runtime is unavailable; VICE will use adaptive RMS capture."
    else:
        vad_detail = f"Optional Silero VAD model is missing at {vad_model}; run setup_voice_model.bat. Adaptive RMS remains available."
    add("Silero VAD", vad_ready, vad_detail, required=False)

    keyword_model = Path(keyword_model_path).expanduser() if keyword_model_path else None
    keyword_model_ok = False
    if keyword_model is not None:
        try:
            from .wakeword import _model_is_ready
            keyword_model_ok = _model_is_ready(keyword_model)
        except Exception:
            keyword_model_ok = False
    sherpa_wake_ready = modules["sherpa_onnx"] and modules["numpy"] and keyword_model_ok
    if sherpa_wake_ready:
        wake_detail = f"Sherpa-ONNX CPU keyword model with the Hey VICE phrase is ready at {keyword_model}."
    elif not modules["sherpa_onnx"]:
        wake_detail = "Sherpa-ONNX is missing. Run setup_voice_model.bat to install the offline detector."
    elif not keyword_model_ok:
        wake_detail = f"The VICE keyword model is missing, incomplete, or missing a configured phrase at {keyword_model or '(not configured)'}. Run setup_voice_model.bat."
    else:
        wake_detail = "NumPy audio processing is missing."
    add("Wake-word detector", sherpa_wake_ready, wake_detail, required=False)

    if modules["sounddevice"]:
        try:
            import sounddevice as sd
            selected_input = resolve_input_device(sd, input_device)
            input_info = (
                sd.query_devices(kind="input") if selected_input is None
                else sd.query_devices(selected_input)
            )
            input_name = input_info.get("name", "Default input device")
            host_name = ""
            if selected_input is not None:
                try:
                    host_name = str(sd.query_hostapis(input_info["hostapi"]).get("name", ""))
                except Exception:
                    pass
            label = f"{input_name} ({host_name})" if host_name else input_name
            add("Microphone device", True, f"Configured input: {label}.")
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

    microphone_ok = next((item["ready"] for item in checks if item["check"] == "Microphone device"), False)
    ready = {
        "listen": microphone_ok and modules["numpy"] and (
            asr_status.get("faster_whisper_ready", modules["faster_whisper"])
            or asr_status.get("qwen_ready", False)
            or asr_status.get("parakeet_ready", False)
        ),
        "speak": modules["pyttsx3"] or modules["piper"],
        "wake_word": microphone_ok and sherpa_wake_ready,
    }
    all_ready = all(item["ready"] for item in checks if item.get("required", True))
    return {"checks": checks, **ready, "all_ready": all_ready}
