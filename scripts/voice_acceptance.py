#!/usr/bin/env python3
"""Record one local microphone sample and benchmark VICE ASR providers offline."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import subprocess
import sys
import threading
import time
import unicodedata
import wave
from datetime import datetime, timezone
from pathlib import Path


SAMPLE_RATE = 16000
DEFAULT_ENGINES = ("auto", "qwen3-asr", "faster-whisper")


def _normalise_text(value: str) -> str:
    value = unicodedata.normalize("NFC", str(value or "").casefold())
    # Python's \w excludes Unicode combining marks (Mn/Mc/Me). Those marks
    # carry essential spelling information in Devanagari and other scripts.
    value = "".join(
        char if (char.isalnum() or char.isspace() or char == "'"
                 or unicodedata.category(char).startswith("M")) else " "
        for char in value
    )
    return " ".join(value.split())

def _edit_distance(left, right) -> int:
    previous = list(range(len(right) + 1))
    for row, left_item in enumerate(left, 1):
        current = [row]
        for column, right_item in enumerate(right, 1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (left_item != right_item),
            ))
        previous = current
    return previous[-1]


def word_error_rate(reference: str, hypothesis: str) -> float | None:
    reference_words = _normalise_text(reference).split()
    hypothesis_words = _normalise_text(hypothesis).split()
    if not reference_words:
        return None
    return _edit_distance(reference_words, hypothesis_words) / len(reference_words)


def character_error_rate(reference: str, hypothesis: str) -> float | None:
    reference_text = _normalise_text(reference)
    hypothesis_text = _normalise_text(hypothesis)
    if not reference_text:
        return None
    return _edit_distance(reference_text, hypothesis_text) / len(reference_text)


def _data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / "ViceAI" if local else Path.home() / ".viceai"


def _command_output(command: list[str], timeout: float = 4.0) -> str | None:
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False
        )
        if completed.returncode == 0:
            return (completed.stdout or "").strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _environment_snapshot() -> dict:
    return {
        "nvidia_smi": _command_output([
            "nvidia-smi",
            "--query-gpu=name,memory.used,memory.free",
            "--format=csv,noheader,nounits",
        ]),
        "ollama_ps": _command_output(["ollama", "ps"]),
    }


def _read_gpu_sample() -> str | None:
    return _command_output([
        "nvidia-smi",
        "--query-gpu=uuid,name,memory.total,memory.used,memory.free,utilization.gpu",
        "--format=csv,noheader,nounits",
    ], timeout=2.0)


def _parse_gpu_sample(output: str | None) -> list[dict]:
    if not output:
        return []

    def number(value: str):
        value = value.strip()
        if not value or value.casefold() in {"n/a", "[not supported]"}:
            return None
        try:
            return int(value)
        except ValueError:
            return None

    parsed = []
    for index, row in enumerate(csv.reader(io.StringIO(output))):
        if len(row) < 6:
            continue
        uuid, name, total, used, free, utilization = (item.strip() for item in row[:6])
        if not name:
            continue
        parsed.append({
            "gpu_index": index,
            "uuid": uuid or None,
            "name": name,
            "memory_total_mib": number(total),
            "memory_used_mib": number(used),
            "memory_free_mib": number(free),
            "utilization_percent": number(utilization),
        })
    return parsed


class _GpuTelemetrySampler:
    """Sample observed NVIDIA GPU usage during an ASR operation."""

    def __init__(self, interval_seconds: float = 0.5, reader=None):
        self.interval_seconds = interval_seconds
        self._reader = reader or _read_gpu_sample
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        self._gpus = {}
        self._sample_count = 0
        self._failed_samples = 0

    def sample_once(self) -> None:
        try:
            rows = _parse_gpu_sample(self._reader())
        except Exception:
            rows = []
        with self._lock:
            if not rows:
                self._failed_samples += 1
                return
            self._sample_count += 1
            for row in rows:
                key = row["uuid"] or f"gpu-{row['gpu_index']}"
                stats = self._gpus.setdefault(key, {
                    "gpu_index": row["gpu_index"],
                    "uuid": row["uuid"],
                    "name": row["name"],
                    "memory_total_mib": row["memory_total_mib"],
                    "peak_memory_used_mib": None,
                    "minimum_memory_free_mib": None,
                    "peak_utilization_percent": None,
                    "sample_count": 0,
                })
                stats["sample_count"] += 1
                for source, target, reducer in (
                    ("memory_used_mib", "peak_memory_used_mib", max),
                    ("memory_free_mib", "minimum_memory_free_mib", min),
                    ("utilization_percent", "peak_utilization_percent", max),
                ):
                    value = row[source]
                    if value is not None:
                        previous = stats[target]
                        stats[target] = value if previous is None else reducer(previous, value)

    def _run(self) -> None:
        while not self._stop.wait(self.interval_seconds):
            self.sample_once()

    def start(self) -> None:
        self.sample_once()
        self._thread = threading.Thread(
            target=self._run, name="vice-gpu-telemetry", daemon=True
        )
        self._thread.start()

    def stop(self) -> dict:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(3.0, self.interval_seconds * 2))
        with self._lock:
            return {
                "available": self._sample_count > 0,
                "sample_interval_seconds": self.interval_seconds,
                "sample_count": self._sample_count,
                "failed_sample_count": self._failed_samples,
                "gpus": [dict(item) for item in self._gpus.values()],
                "measurement_note": (
                    "Peak values are maxima/minima observed by periodic nvidia-smi samples; "
                    "shorter spikes may be missed and these are not hardware peak counters."
                ),
            }


def _write_wav(path: Path, audio) -> None:
    import numpy as np

    samples = np.asarray(audio, dtype=np.int16).reshape(-1)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(samples.tobytes())


def _record_audio(device, seconds: float):
    try:
        import numpy as np
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError(
            "Voice dependencies are missing. Run setup_voice_model.bat first."
        ) from exc

    from vice.microphone_capture import (
        acquire_microphone_capture,
        release_microphone_capture,
    )
    from vice.voice import (
        VoiceUnavailable,
        _MonoInputStream,
        _ResampledInputStream,
        _read_audio_frames,
        _select_capture_channels,
        _select_capture_sample_rate,
    )

    if not acquire_microphone_capture("voice-acceptance", timeout_seconds=10.0):
        raise RuntimeError(
            "The microphone is already owned by another VICE capture session. "
            "Stop wake word or dictation before running the ASR benchmark."
        )

    monitor = None
    device_changed = threading.Event()
    try:
        try:
            from vice.core_audio import register_capture_device_notifications
            monitor = register_capture_device_notifications(device_changed.set)
        except Exception:
            monitor = None

        capture_rate = _select_capture_sample_rate(
            sd, device, target_rate=SAMPLE_RATE
        )
        capture_channels = _select_capture_channels(
            sd, device, sample_rate=capture_rate
        )
        native_blocksize = max(1, int(round(capture_rate * 0.03)))
        frames = int(round(SAMPLE_RATE * float(seconds)))
        captured = []
        captured_frames = 0

        print(
            f"\nRecording for {seconds:g} seconds. Speak naturally after the prompt..."
        )
        with sd.RawInputStream(
            samplerate=capture_rate,
            channels=capture_channels,
            dtype="int16",
            blocksize=native_blocksize,
            device=device,
        ) as native_stream:
            mono_stream = _MonoInputStream(native_stream, capture_channels)
            stream = (
                _ResampledInputStream(
                    mono_stream, input_rate=capture_rate, output_rate=SAMPLE_RATE
                )
                if capture_rate != SAMPLE_RATE
                else mono_stream
            )
            while captured_frames < frames:
                requested = min(480, frames - captured_frames)
                data, _overflowed = _read_audio_frames(
                    stream,
                    requested,
                    device_changed=device_changed,
                    timeout_seconds=2.5,
                )
                if device_changed.is_set() or data is None or len(data) == 0:
                    raise VoiceUnavailable(
                        "The Windows microphone changed during the benchmark recording. "
                        "Retry after the audio device has settled."
                    )
                # RawInputStream may return bytes or a CFFI buffer; the
                # resampler may return a NumPy array. bytes() normalizes all
                # three to the same contiguous int16 PCM representation.
                samples = np.frombuffer(bytes(data), dtype=np.int16)
                if samples.size != requested:
                    raise VoiceUnavailable(
                        "The microphone returned an incomplete audio block during "
                        "the benchmark recording."
                    )
                captured.append(samples.copy())
                captured_frames += int(samples.size)

        return np.concatenate(captured).astype(np.int16, copy=False)
    finally:
        if monitor is not None:
            try:
                monitor.close()
            except Exception:
                pass
        release_microphone_capture("voice-acceptance")


def _resolve_microphone(selector: str | None):
    import sounddevice as sd
    from vice.voice import VoiceUnavailable, list_input_devices, resolve_input_device

    devices = list_input_devices(sd)
    print("Available microphone inputs:")
    for item in devices:
        print(f"  [{item['index']}] {item['label']}  ({item.get('identity_kind') or 'PortAudio'})")

    try:
        device = resolve_input_device(sd, selector)
    except VoiceUnavailable as exc:
        raise RuntimeError(
            f"Could not resolve the selected/default Windows microphone: {exc}. "
            "Choose a listed device explicitly with --device."
        ) from exc

    try:
        from vice.core_audio import get_default_capture_endpoint
        endpoint = get_default_capture_endpoint()
    except Exception:
        endpoint = None

    try:
        info = sd.query_devices(device, kind="input") if device is not None else sd.query_devices(kind="input")
    except Exception as exc:
        raise RuntimeError(f"Could not inspect the selected microphone: {exc}") from exc

    hostapi_index = info.get("hostapi")
    try:
        hostapi_name = sd.query_hostapis(hostapi_index).get("name")
    except Exception:
        hostapi_name = None
    return device, {
        "portaudio_index": device,
        "name": info.get("name"),
        "hostapi_index": hostapi_index,
        "hostapi_name": hostapi_name,
        "max_input_channels": info.get("max_input_channels"),
        "default_samplerate": info.get("default_samplerate"),
        "core_audio_default": endpoint,
    }


def run_benchmark(args) -> dict:
    from vice.asr import PARAKEET_LANGUAGES, _language_code, get_asr_status, transcribe_audio
    from vice.voice import _transcribe_with_faster_whisper

    engines = list(dict.fromkeys(
        list(args.engines.split(",")) + (["parakeet"] if args.include_parakeet else [])
    ))
    engines = [engine.strip().casefold() for engine in engines if engine.strip()]
    if not engines:
        raise RuntimeError("Select at least one ASR engine.")
    if "parakeet" in engines:
        language_code = _language_code(args.language)
        if language_code not in PARAKEET_LANGUAGES:
            supported = ", ".join(sorted(PARAKEET_LANGUAGES))
            raise RuntimeError(
                "Parakeet benchmarking requires an explicit supported language "
                f"(for example en or de); Hindi/Hinglish are not supported. Supported codes: {supported}."
            )

    device, device_info = _resolve_microphone(args.device)
    audio = _record_audio(device, args.duration)
    audio_duration = len(audio) / SAMPLE_RATE
    peak = int(max((abs(int(sample)) for sample in audio), default=0))
    rms = (sum(int(sample) ** 2 for sample in audio) / max(1, len(audio))) ** 0.5

    if peak < 80 or rms < 20:
        raise RuntimeError(
            f"The recording is almost silent (peak={peak}, RMS={rms:.1f}). "
            "Check the selected microphone and input level before benchmarking."
        )

    root = _data_root() / "diagnostics"
    root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_path = Path(args.output).expanduser() if args.output else root / f"asr-benchmark-{timestamp}.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    audio_path = None
    if args.save_audio:
        audio_path = output_path.with_suffix(".wav")
        _write_wav(audio_path, audio)

    reference = args.reference
    results = []
    for engine in engines:
        for repeat_index in range(args.repeat):
            environment_before = _environment_snapshot()
            gpu_sampler = _GpuTelemetrySampler(
                getattr(args, "sample_interval", 0.5)
            )
            gpu_sampler.start()
            started = time.perf_counter()
            try:
                result = transcribe_audio(
                    audio,
                    language=args.language,
                    engine=engine,
                    initial_prompt=args.initial_prompt or None,
                    faster_whisper_transcriber=_transcribe_with_faster_whisper,
                )
                elapsed = time.perf_counter() - started
                text = result.text
                gpu_telemetry = gpu_sampler.stop()
                environment_after = _environment_snapshot()
                results.append({
                    "environment_before": environment_before,
                    "environment_after": environment_after,
                    "gpu_telemetry": gpu_telemetry,
                    "requested_engine": engine,
                    "repeat": repeat_index + 1,
                    "engine_used": result.engine,
                    "detected_language": result.language,
                    "text": text,
                    "latency_seconds": round(elapsed, 3),
                    "real_time_factor": round(elapsed / max(audio_duration, 0.001), 3),
                    "wer": word_error_rate(reference, text) if reference else None,
                    "cer": character_error_rate(reference, text) if reference else None,
                    "error": None,
                })
                print(
                    f"\n[{engine} #{repeat_index + 1}] {result.engine} "
                    f"{elapsed:.2f}s (RTF {elapsed / max(audio_duration, 0.001):.2f})"
                )
                print(text)
                if reference:
                    print(
                        f"WER {results[-1]['wer']:.1%} | CER {results[-1]['cer']:.1%}"
                        if results[-1]["wer"] is not None and results[-1]["cer"] is not None
                        else "Reference metrics unavailable."
                    )
            except Exception as exc:
                elapsed = time.perf_counter() - started
                gpu_telemetry = gpu_sampler.stop()
                environment_after = _environment_snapshot()
                results.append({
                    "environment_before": environment_before,
                    "environment_after": environment_after,
                    "gpu_telemetry": gpu_telemetry,
                    "requested_engine": engine,
                    "repeat": repeat_index + 1,
                    "engine_used": None,
                    "detected_language": None,
                    "text": None,
                    "latency_seconds": round(elapsed, 3),
                    "real_time_factor": round(elapsed / max(audio_duration, 0.001), 3),
                    "wer": None,
                    "cer": None,
                    "error": str(exc),
                })
                print(f"\n[{engine} #{repeat_index + 1}] FAILED after {elapsed:.2f}s: {exc}")

    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": sys.version,
        "sample_rate": SAMPLE_RATE,
        "audio_duration_seconds": round(audio_duration, 3),
        "recording_peak_int16": peak,
        "recording_rms_int16": round(rms, 1),
        "input_device": device_info,
        "asr_readiness": get_asr_status(),
        "environment_before_benchmark": _environment_snapshot(),
        "language_requested": args.language,
        "reference_text": reference,
        "audio_saved_to": str(audio_path) if audio_path else None,
        "results": results,
        "environment_after_benchmark": _environment_snapshot(),
        "gpu_sampling_interval_seconds": getattr(args, "sample_interval", 0.5),
        "resource_measurement_note": (
            "Each ASR run includes periodic nvidia-smi samples and observed per-GPU maximum used "
            "memory, minimum free memory and maximum utilization. These are sampled observations, "
            "not hardware peak counters; spikes shorter than the sampling interval may be missed. "
            "Before/after Ollama snapshots remain point-in-time observations."
        ),
    }
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nBenchmark report saved: {output_path}")
    if audio_path:
        print(f"Audio sample saved: {audio_path}")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=8.0, help="microphone recording length in seconds")
    parser.add_argument("--language", default="auto", help="language name/code (auto, en, hi, de, fr, etc.)")
    parser.add_argument("--engines", default=",".join(DEFAULT_ENGINES))
    parser.add_argument("--include-parakeet", action="store_true", help="also test Parakeet (English only)")
    parser.add_argument("--device", help="PortAudio index or host-API-qualified selector; default follows Windows Core Audio")
    parser.add_argument("--reference", help="exact words spoken; enables WER/CER scoring")
    parser.add_argument("--initial-prompt", default="", help="optional vocabulary/context prompt for supported engines")
    parser.add_argument("--repeat", type=int, default=1, help="repeat each engine to compare cold and warm latency")
    parser.add_argument("--sample-interval", type=float, default=0.5, help="GPU telemetry sampling interval in seconds (0.1-5)")
    parser.add_argument("--save-audio", action="store_true", help="save the local recording beside the JSON report")
    parser.add_argument("--output", help="optional JSON report path")
    args = parser.parse_args(argv)

    if not 1 <= args.duration <= 60:
        parser.error("--duration must be between 1 and 60 seconds")
    if not 1 <= args.repeat <= 5:
        parser.error("--repeat must be between 1 and 5")
    if not 0.1 <= args.sample_interval <= 5:
        parser.error("--sample-interval must be between 0.1 and 5 seconds")
    try:
        report = run_benchmark(args)
    except Exception as exc:
        print(f"Voice acceptance benchmark failed: {exc}", file=sys.stderr)
        return 1
    return 0 if any(item["error"] is None for item in report["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
