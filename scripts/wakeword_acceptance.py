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


def _read_porcupine_access_key():
    """Read the optional service key from Windows Credential Manager only."""
    try:
        from vice.credential_vault import ServiceCredentialVault
        return ServiceCredentialVault().read("picovoice")
    except Exception:
        return None


def audio_quality_metrics(audio):
    """Summarize captured signal level without retaining or exporting PCM."""
    import numpy as np

    samples = np.asarray(audio, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size == 0:
        return {"rms_dbfs": -120.0, "peak_dbfs": -120.0, "clipped_percent": 0.0}
    rms = float(np.sqrt(np.mean(np.square(samples))))
    peak = float(np.max(np.abs(samples)))
    clipped = float(np.mean(np.abs(samples) >= 0.999) * 100.0)
    return {
        "rms_dbfs": 20.0 * np.log10(max(rms, 1e-6)),
        "peak_dbfs": 20.0 * np.log10(max(peak, 1e-6)),
        "clipped_percent": clipped,
    }


def detect_wake_phrase(spotter, audio):
    """Replay a captured clip through the same streaming detector interface."""
    import numpy as np
    from vice.wakeword import _is_vice_keyword, _normalize_keyword_result

    stream = spotter.create_stream()
    samples = np.asarray(audio, dtype=np.int16).astype(np.float32) / 32768.0
    samples = np.concatenate(
        (samples, np.zeros(int(0.4 * SAMPLE_RATE), dtype=np.float32))
    )
    chunk_samples = int(getattr(spotter, "frame_length", 1280))
    started = time.perf_counter()
    detected = None
    for offset in range(0, len(samples), chunk_samples):
        chunk = samples[offset:offset + chunk_samples]
        if chunk.size < chunk_samples:
            chunk = np.pad(chunk, (0, chunk_samples - chunk.size))
        stream.accept_waveform(SAMPLE_RATE, chunk)
        while spotter.is_ready(stream):
            spotter.decode_stream(stream)
            result = _normalize_keyword_result(spotter.get_result(stream))
            if result:
                spotter.reset_stream(stream)
                if _is_vice_keyword(result):
                    detected = result
                    break
        if detected:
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
    parser.add_argument("--engine", choices=("auto", "sherpa", "porcupine"), default="auto",
                        help="detector to test; auto selects Porcupine only when configured")
    args = parser.parse_args(argv)
    if not 3 <= args.attempts <= 30:
        parser.error("--attempts must be between 3 and 30")
    if not 1.0 <= args.duration <= 5.0:
        parser.error("--duration must be between 1 and 5 seconds")

    from scripts.voice_acceptance import _record_audio, _resolve_microphone
    from vice.wakeword import (
        _create_porcupine_keyword_spotter,
        _create_sherpa_keyword_spotter,
        _default_porcupine_keyword_path,
    )
    import importlib.util

    engine = args.engine
    access_key = _read_porcupine_access_key()
    porcupine_path = Path(
        os.environ.get("VICE_PORCUPINE_KEYWORD_PATH") or _default_porcupine_keyword_path()
    )
    if engine == "auto":
        engine = (
            "porcupine"
            if access_key and porcupine_path.is_file()
            and importlib.util.find_spec("pvporcupine") is not None
            else "sherpa"
        )

    model_path = _model_path()
    if engine == "sherpa" and not model_path.is_dir():
        raise RuntimeError(
            f"Wake-word model is missing at {model_path}. Run setup_voice_model.bat first."
        )
    device, info = _resolve_microphone(args.device)
    print("\nSelected microphone:", info)
    print("Detector:", engine)
    print("Privacy: clips remain in memory; no audio files are saved or uploaded.")

    if engine == "porcupine":
        spotter = _create_porcupine_keyword_spotter(
            access_key, porcupine_path, sensitivity=0.55
        )
    else:
        spotter = _create_sherpa_keyword_spotter(model_path)
    positive_hits = 0
    positive_times = []
    for attempt in range(1, args.attempts + 1):
        input(f"\nPositive {attempt}/{args.attempts}: press Enter, then say 'Hey VICE'...")
        audio = _record_audio(device, args.duration)
        detected, elapsed_ms = detect_wake_phrase(spotter, audio)
        positive_hits += int(detected is not None)
        positive_times.append(elapsed_ms)
        quality = audio_quality_metrics(audio)
        print(
            f"{'HIT' if detected else 'MISS'} · detected={detected or 'none'} "
            f"· processing={elapsed_ms:.1f} ms · RMS={quality['rms_dbfs']:.1f} dBFS "
            f"· peak={quality['peak_dbfs']:.1f} dBFS · clipped={quality['clipped_percent']:.2f}%"
        )

    negative_hits = 0
    negative_times = []
    for phrase in ("voice", "device", "advice"):
        input(f"\nNegative control: press Enter, then say only '{phrase}'...")
        audio = _record_audio(device, args.duration)
        detected, elapsed_ms = detect_wake_phrase(spotter, audio)
        negative_hits += int(detected is not None)
        negative_times.append(elapsed_ms)
        quality = audio_quality_metrics(audio)
        print(
            f"{'FALSE ACTIVATION' if detected else 'REJECTED'} · "
            f"detected={detected or 'none'} · processing={elapsed_ms:.1f} ms "
            f"· RMS={quality['rms_dbfs']:.1f} dBFS · peak={quality['peak_dbfs']:.1f} dBFS"
        )

    rate = positive_hits / args.attempts
    mean_processing = sum(positive_times + negative_times) / max(
        1, len(positive_times) + len(negative_times)
    )
    print("\n=== VICE wake-word acceptance ===")
    print(f"Positive recall: {positive_hits}/{args.attempts} ({rate:.0%})")
    print(f"Near-word false activations: {negative_hits}/3")
    print(f"Mean offline clip processing: {mean_processing:.1f} ms")
    print("Signal RMS/peak helps distinguish a weak microphone signal from a detector/model miss.")
    print("Note: offline clip processing is not end-to-end wake latency.")
    close_detector = getattr(spotter, "close", None)
    if callable(close_detector):
        close_detector()
    print("Repeat with --attempts 30 and on each microphone/headset used in practice.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nWake-word acceptance cancelled.", file=sys.stderr)
        raise SystemExit(130)
