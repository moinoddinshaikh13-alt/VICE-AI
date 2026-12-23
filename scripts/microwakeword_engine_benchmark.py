#!/usr/bin/env python3
"""Offline CPU/resource benchmark for a microWakeWord TFLite model."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import statistics
import time
import wave


SAMPLE_RATE = 16000
CHUNK_SAMPLES = 160  # microWakeWord consumes 10 ms PCM16 chunks.


def pcm10ms_chunks(raw: bytes):
    """Yield exact 10 ms chunks, zero-padding only the final partial chunk."""
    if len(raw) % 2:
        raise ValueError("PCM16 byte data must contain complete 16-bit samples")
    chunk_bytes = CHUNK_SAMPLES * 2
    for offset in range(0, len(raw), chunk_bytes):
        chunk = raw[offset:offset + chunk_bytes]
        if len(chunk) < chunk_bytes:
            chunk += b"\0" * (chunk_bytes - len(chunk))
        yield chunk


def read_pcm16_wav(path: Path) -> tuple[bytes, float]:
    try:
        with wave.open(str(path), "rb") as wav:
            if wav.getnchannels() != 1:
                raise ValueError(f"{path}: expected mono audio, found {wav.getnchannels()} channels")
            if wav.getsampwidth() != 2:
                raise ValueError(f"{path}: expected 16-bit PCM")
            if wav.getframerate() != SAMPLE_RATE:
                raise ValueError(f"{path}: expected {SAMPLE_RATE} Hz")
            if wav.getcomptype() != "NONE":
                raise ValueError(f"{path}: compressed WAV is not supported")
            raw = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"{path}: invalid WAV file: {exc}") from exc
    if not raw:
        raise ValueError(f"{path}: WAV contains no audio samples")
    return raw, len(raw) / 2 / SAMPLE_RATE


def classify_clip(path: Path) -> str:
    name = path.stem.casefold()
    if name.startswith(("positive_", "positive-")):
        return "positive"
    if name.startswith(("negative_", "negative-")):
        return "negative"
    return "unlabelled"


def _load_runtime(config_path: Path):
    if not config_path.is_file() or config_path.suffix.casefold() != ".json":
        raise FileNotFoundError("Pass a microWakeWord model configuration .json file with --config.")
    try:
        from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures
    except ImportError as exc:
        raise RuntimeError(
            "Experimental microWakeWord dependencies are missing. Install "
            "wakeword-experiments-requirements.txt into the isolated benchmark environment."
        ) from exc

    started = time.perf_counter()
    detector = MicroWakeWord.from_config(config_path)
    features = MicroWakeWordFeatures()
    load_ms = (time.perf_counter() - started) * 1000.0
    return detector, features, load_ms


def benchmark(config_path: Path, audio_dir: Path, threshold: float | None) -> dict:
    clips = sorted(path for path in audio_dir.rglob("*.wav") if path.is_file())
    if not clips:
        raise FileNotFoundError(f"No WAV files found under {audio_dir}")

    detector, features, load_ms = _load_runtime(config_path)
    effective_threshold = (
        float(detector.probability_cutoff) if threshold is None else float(threshold)
    )
    if not 0.0 < effective_threshold < 1.0:
        detector.close()
        raise ValueError("threshold must be between 0 and 1")

    try:
        import psutil
        process = psutil.Process(os.getpid())
    except ImportError:
        process = None

    model_name = str(detector.wake_word)
    results = []
    chunk_times_ms = []
    total_audio_seconds = 0.0
    total_wall_seconds = 0.0
    total_cpu_seconds = 0.0

    try:
        for clip in clips:
            raw, audio_seconds = read_pcm16_wav(clip)
            if results:
                detector.reset()
                features.reset()

            peak_score = 0.0
            detected_after_ms = None
            inference_frames = 0
            per_chunk_ms = []
            wall_start = time.perf_counter()
            cpu_start = time.process_time()

            for chunk_number, chunk in enumerate(pcm10ms_chunks(raw), start=1):
                chunk_start = time.perf_counter()
                for feature_frame in features.process_streaming(chunk):
                    score = detector.process_streaming_prob(feature_frame)
                    if score is None:
                        continue
                    score = float(score)
                    if not math.isfinite(score):
                        raise RuntimeError(f"Non-finite probability from microWakeWord: {score}")
                    inference_frames += 1
                    peak_score = max(peak_score, score)
                    if detected_after_ms is None and score >= effective_threshold:
                        detected_after_ms = chunk_number * 10.0
                per_chunk_ms.append((time.perf_counter() - chunk_start) * 1000.0)

            wall_seconds = time.perf_counter() - wall_start
            cpu_seconds = time.process_time() - cpu_start
            total_audio_seconds += audio_seconds
            total_wall_seconds += wall_seconds
            total_cpu_seconds += cpu_seconds
            chunk_times_ms.extend(per_chunk_ms)
            results.append({
                "file": str(clip),
                "class": classify_clip(clip),
                "audio_seconds": round(audio_seconds, 3),
                "audio_chunks_10ms": len(per_chunk_ms),
                "model_inference_frames": inference_frames,
                "peak_probability": round(peak_score, 6),
                "detected": detected_after_ms is not None,
                "first_detection_ms_from_clip_start": (
                    round(detected_after_ms, 1) if detected_after_ms is not None else None
                ),
                "wall_seconds": round(wall_seconds, 4),
                "cpu_seconds": round(cpu_seconds, 4),
                "real_time_factor": round(wall_seconds / audio_seconds, 4),
                "mean_chunk_processing_ms": round(statistics.mean(per_chunk_ms), 4),
            })
    finally:
        detector.close()

    positives = [row for row in results if row["class"] == "positive"]
    negatives = [row for row in results if row["class"] == "negative"]
    memory_mb = process.memory_info().rss / (1024 * 1024) if process else None
    return {
        "engine": "microWakeWord",
        "runtime": "bundled TensorFlow Lite C CPU",
        "model": model_name,
        "config": str(config_path),
        "sample_rate": SAMPLE_RATE,
        "input_chunk_ms": 10,
        "threshold": effective_threshold,
        "model_load_ms": round(load_ms, 3),
        "clip_count": len(results),
        "total_audio_seconds": round(total_audio_seconds, 3),
        "total_wall_seconds": round(total_wall_seconds, 4),
        "real_time_factor": round(total_wall_seconds / total_audio_seconds, 4),
        "process_cpu_percent_of_one_core": round(
            total_cpu_seconds / total_wall_seconds * 100.0, 2
        ) if total_wall_seconds else 0.0,
        "mean_chunk_processing_ms": round(statistics.mean(chunk_times_ms), 4),
        "p50_chunk_processing_ms": round(statistics.median(chunk_times_ms), 4),
        "p95_chunk_processing_ms": round(
            sorted(chunk_times_ms)[min(
                len(chunk_times_ms) - 1,
                math.ceil(len(chunk_times_ms) * 0.95) - 1,
            )],
            4,
        ),
        "process_rss_mb_after_run": round(memory_mb, 2) if memory_mb is not None else None,
        "positive_recall": (
            f"{sum(row['detected'] for row in positives)}/{len(positives)}"
            if positives else "not measured (no positive_*.wav clips)"
        ),
        "negative_false_activations": (
            f"{sum(row['detected'] for row in negatives)}/{len(negatives)}"
            if negatives else "not measured (no negative_*.wav clips)"
        ),
        "clips": results,
        "limitations": [
            "Offline prerecorded audio benchmark only; it does not measure microphone or end-to-end wake latency.",
            "Use a custom Hey VICE .tflite model and matching config. Built-in phrases only validate runtime compatibility.",
            "CPU percentage is expressed as a percentage of one logical CPU core, not total system CPU.",
            "Unlabelled clips are excluded from recall and false-activation counts.",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="microWakeWord model JSON config")
    parser.add_argument("--audio-dir", type=Path, required=True, help="folder of 16 kHz mono PCM16 WAV clips")
    parser.add_argument("--threshold", type=float, help="optional override; defaults to model config")
    parser.add_argument("--json-out", type=Path, help="optional path for benchmark JSON output")
    args = parser.parse_args(argv)

    report = benchmark(args.config.expanduser().resolve(), args.audio_dir.expanduser().resolve(),
                       args.threshold)
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.json_out:
        output = args.json_out.expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
