#!/usr/bin/env python3
"""Offline CPU/resource benchmark for a custom openWakeWord ONNX model.

This is an experiment harness, not a production VICE detector. It consumes
existing 16 kHz mono PCM16 WAV clips and never opens a microphone or saves audio.
"""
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
FRAME_SAMPLES = 1280  # 80 ms, matching openWakeWord's efficient streaming frame.


def pcm16_frames(raw: bytes, frame_samples: int = FRAME_SAMPLES):
    """Yield fixed-size PCM16 frames, zero-padding only the final partial frame."""
    if frame_samples < 1:
        raise ValueError("frame_samples must be positive")
    if len(raw) % 2:
        raise ValueError("PCM16 byte data must contain complete 16-bit samples")
    frame_bytes = frame_samples * 2
    for offset in range(0, len(raw), frame_bytes):
        frame = raw[offset:offset + frame_bytes]
        if len(frame) < frame_bytes:
            frame += b"\0" * (frame_bytes - len(frame))
        yield frame


def read_pcm16_wav(path: Path) -> tuple[bytes, float]:
    """Read and validate one mono, 16 kHz, signed PCM16 WAV file."""
    try:
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            sample_rate = wav.getframerate()
            frames = wav.getnframes()
            compression = wav.getcomptype()
            if channels != 1:
                raise ValueError(f"{path}: expected mono audio, found {channels} channels")
            if sample_width != 2:
                raise ValueError(f"{path}: expected 16-bit PCM, found {sample_width * 8}-bit")
            if sample_rate != SAMPLE_RATE:
                raise ValueError(f"{path}: expected {SAMPLE_RATE} Hz, found {sample_rate} Hz")
            if compression != "NONE":
                raise ValueError(f"{path}: compressed WAV is not supported")
            raw = wav.readframes(frames)
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"{path}: invalid WAV file: {exc}") from exc
    if not raw:
        raise ValueError(f"{path}: WAV contains no audio samples")
    return raw, len(raw) / 2 / SAMPLE_RATE


def classify_clip(path: Path) -> str:
    """Use explicit filename prefixes to classify positive/negative corpus clips."""
    name = path.stem.casefold()
    if name.startswith(("positive_", "positive-")):
        return "positive"
    if name.startswith(("negative_", "negative-")):
        return "negative"
    return "unlabelled"


def _load_model(model_path: Path):
    if not model_path.is_file() or model_path.suffix.casefold() != ".onnx":
        raise FileNotFoundError(
            "Pass an existing custom openWakeWord .onnx classifier model with --model."
        )
    try:
        import numpy as np
        from openwakeword.model import Model
    except ImportError as exc:
        raise RuntimeError(
            "Experimental dependencies are missing. Install "
            "wakeword-experiments-requirements.txt into the isolated benchmark environment."
        ) from exc

    load_started = time.perf_counter()
    model = Model(
        wakeword_models=[str(model_path)],
        inference_framework="onnx",
        enable_speex_noise_suppression=False,
        vad_threshold=0,
    )
    model_names = list(model.models.keys())
    if len(model_names) != 1:
        raise RuntimeError(f"Expected one ONNX classifier, loaded {model_names!r}.")
    return np, model, model_names[0], (time.perf_counter() - load_started) * 1000.0


def benchmark(model_path: Path, audio_dir: Path, threshold: float, patience: int) -> dict:
    if not 0.0 < threshold < 1.0:
        raise ValueError("threshold must be between 0 and 1")
    if patience < 1 or patience > 30:
        raise ValueError("patience must be between 1 and 30")
    clips = sorted(path for path in audio_dir.rglob("*.wav") if path.is_file())
    if not clips:
        raise FileNotFoundError(f"No WAV files found under {audio_dir}")

    np, model, model_key, model_load_ms = _load_model(model_path)
    try:
        import psutil
        process = psutil.Process(os.getpid())
    except ImportError:
        process = None

    results = []
    all_frame_times_ms = []
    total_audio_seconds = 0.0
    total_wall_seconds = 0.0
    total_cpu_seconds = 0.0

    for clip in clips:
        raw, audio_seconds = read_pcm16_wav(clip)
        model.reset()
        consecutive = 0
        detected_after_ms = None
        peak_score = 0.0
        frame_count = 0
        frame_times_ms = []
        wall_start = time.perf_counter()
        cpu_start = time.process_time()

        for frame_number, frame_bytes in enumerate(pcm16_frames(raw), start=1):
            frame = np.frombuffer(frame_bytes, dtype=np.int16)
            frame_start = time.perf_counter()
            predictions = model.predict(frame)
            frame_elapsed_ms = (time.perf_counter() - frame_start) * 1000.0
            frame_times_ms.append(frame_elapsed_ms)
            score = float(predictions.get(model_key, max(predictions.values(), default=0.0)))
            if not math.isfinite(score):
                raise RuntimeError(f"Non-finite prediction score from {model_key}: {score}")
            peak_score = max(peak_score, score)
            consecutive = consecutive + 1 if score >= threshold else 0
            if detected_after_ms is None and consecutive >= patience:
                detected_after_ms = frame_number * 80.0
            frame_count += 1

        wall_seconds = time.perf_counter() - wall_start
        cpu_seconds = time.process_time() - cpu_start
        total_audio_seconds += audio_seconds
        total_wall_seconds += wall_seconds
        total_cpu_seconds += cpu_seconds
        all_frame_times_ms.extend(frame_times_ms)
        results.append({
            "file": str(clip),
            "class": classify_clip(clip),
            "audio_seconds": round(audio_seconds, 3),
            "frames": frame_count,
            "peak_score": round(peak_score, 6),
            "detected": detected_after_ms is not None,
            "first_detection_ms_from_clip_start": (
                round(detected_after_ms, 1) if detected_after_ms is not None else None
            ),
            "wall_seconds": round(wall_seconds, 4),
            "cpu_seconds": round(cpu_seconds, 4),
            "real_time_factor": round(wall_seconds / audio_seconds, 4),
            "mean_frame_inference_ms": round(statistics.mean(frame_times_ms), 4),
            "p50_frame_inference_ms": round(statistics.median(frame_times_ms), 4),
            "p95_frame_inference_ms": round(
                sorted(frame_times_ms)[min(len(frame_times_ms) - 1, math.ceil(len(frame_times_ms) * 0.95) - 1)],
                4,
            ),
        })

    positives = [row for row in results if row["class"] == "positive"]
    negatives = [row for row in results if row["class"] == "negative"]
    memory_mb = process.memory_info().rss / (1024 * 1024) if process else None
    return {
        "engine": "openWakeWord",
        "runtime": "ONNX Runtime CPU",
        "model": str(model_path),
        "model_key": model_key,
        "sample_rate": SAMPLE_RATE,
        "frame_ms": 80,
        "threshold": threshold,
        "consecutive_frames": patience,
        "model_load_ms": round(model_load_ms, 3),
        "clip_count": len(results),
        "total_audio_seconds": round(total_audio_seconds, 3),
        "total_wall_seconds": round(total_wall_seconds, 4),
        "real_time_factor": round(total_wall_seconds / total_audio_seconds, 4),
        "process_cpu_percent_of_one_core": round(
            total_cpu_seconds / total_wall_seconds * 100.0, 2
        ) if total_wall_seconds else 0.0,
        "mean_frame_inference_ms": round(statistics.mean(all_frame_times_ms), 4),
        "p50_frame_inference_ms": round(statistics.median(all_frame_times_ms), 4),
        "p95_frame_inference_ms": round(
            sorted(all_frame_times_ms)[min(
                len(all_frame_times_ms) - 1,
                math.ceil(len(all_frame_times_ms) * 0.95) - 1,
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
            "Use a custom Hey VICE ONNX classifier. A different pretrained phrase only checks runtime compatibility and is not an accuracy comparison.",
            "CPU percentage is expressed as a percentage of one logical CPU core, not total system CPU.",
            "Unlabelled clips are excluded from recall and false-activation counts.",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="custom openWakeWord ONNX classifier")
    parser.add_argument("--audio-dir", type=Path, required=True, help="folder of 16 kHz mono PCM16 WAV clips")
    parser.add_argument("--threshold", type=float, default=0.5, help="wake score threshold")
    parser.add_argument("--patience", type=int, default=2, help="consecutive 80 ms frames above threshold")
    parser.add_argument("--json-out", type=Path, help="optional path for benchmark JSON output")
    args = parser.parse_args(argv)

    report = benchmark(args.model.expanduser().resolve(), args.audio_dir.expanduser().resolve(),
                       args.threshold, args.patience)
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.json_out:
        output = args.json_out.expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
