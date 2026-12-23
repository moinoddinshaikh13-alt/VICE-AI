#!/usr/bin/env python3
"""Measure VICE wake-word recall and near-word false activations locally.

Audio is captured in memory only. Nothing is written to disk or uploaded.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

SAMPLE_RATE = 16000
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _model_path() -> Path:
    from vice.config import load_config

    config = load_config()
    configured = config.get("wake_word_model_path")
    if configured and Path(str(configured)).name == (
        "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
    ):
        configured = None
    path = Path(configured or (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "ViceAI" / "models"
        / "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
    ))
    return path if path.is_absolute() else PROJECT_ROOT / path


def detect_wake_phrase(spotter, audio):
    """Run one bounded clip through the production Sherpa keyword spotter."""
    import numpy as np
    from vice.wakeword import _is_vice_keyword, _normalize_keyword_result

    stream = spotter.create_stream()
    samples = np.asarray(audio, dtype=np.int16).astype(np.float32) / 32768.0
    started = time.perf_counter()
    stream.accept_waveform(SAMPLE_RATE, samples)
    stream.accept_waveform(
        SAMPLE_RATE, np.zeros(int(0.4 * SAMPLE_RATE), dtype=np.float32)
    )
    stream.input_finished()
    detected = None
    while spotter.is_ready(stream):
        spotter.decode_stream(stream)
        result = _normalize_keyword_result(spotter.get_result(stream))
        if _is_vice_keyword(result):
            detected = result
            break
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return detected, elapsed_ms


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Measure local VICE wake-word hits and near-word false activations."
    )
    parser.add_argument("--attempts", type=int, default=10, help="number of positive 'Hey VICE' attempts")
    parser.add_argument("--duration", type=float, default=2.5, help="seconds recorded for each phrase")
    parser.add_argument("--device", default=None, help="microphone index/name; default uses Windows' current microphone")
    args = parser.parse_args(argv)
    if not 3 <= args.attempts <= 30:
        parser.error("--attempts must be between 3 and 30")
    if not 1.0 <= args.duration <= 5.0:
        parser.error("--duration must be between 1 and 5 seconds")

    from scripts.voice_acceptance import _record_audio, _resolve_microphone
    from vice.wakeword import _create_sherpa_keyword_spotter

    model_path = _model_path()
    if not model_path.is_dir():
        raise RuntimeError(
            f"Wake-word model is missing at {model_path}. Run setup_voice_model.bat first."
        )
    device, info = _resolve_microphone(args.device)
    print("\nSelected microphone:", info)
    print("Wake model:", model_path)
    print("Privacy: clips remain in memory; no audio files are saved or uploaded.")

    spotter = _create_sherpa_keyword_spotter(model_path)
    positive_hits = 0
    positive_times = []
    for attempt in range(1, args.attempts + 1):
        input(f"\nPositive {attempt}/{args.attempts}: press Enter, then say 'Hey VICE'...")
        audio = _record_audio(device, args.duration)
        detected, elapsed_ms = detect_wake_phrase(spotter, audio)
        positive_hits += int(detected is not None)
        positive_times.append(elapsed_ms)
        print(
            f"{'HIT' if detected else 'MISS'} · detected={detected or 'none'} "
            f"· clip processing={elapsed_ms:.1f} ms"
        )

    negative_hits = 0
    negative_times = []
    for phrase in ("voice", "device", "advice"):
        input(f"\nNegative control: press Enter, then say only '{phrase}'...")
        audio = _record_audio(device, args.duration)
        detected, elapsed_ms = detect_wake_phrase(spotter, audio)
        negative_hits += int(detected is not None)
        negative_times.append(elapsed_ms)
        print(
            f"{'FALSE ACTIVATION' if detected else 'REJECTED'} · "
            f"detected={detected or 'none'} · clip processing={elapsed_ms:.1f} ms"
        )

    rate = positive_hits / args.attempts
    mean_processing = sum(positive_times + negative_times) / max(
        1, len(positive_times) + len(negative_times)
    )
    print("\n=== VICE wake-word acceptance ===")
    print(f"Positive recall: {positive_hits}/{args.attempts} ({rate:.0%})")
    print(f"Near-word false activations: {negative_hits}/3")
    print(f"Mean offline clip processing: {mean_processing:.1f} ms")
    print("Note: offline clip processing is not end-to-end wake latency.")
    print("Use the result to tune thresholds; repeat after changing microphones or room conditions.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nWake-word acceptance cancelled.", file=sys.stderr)
        raise SystemExit(130)
