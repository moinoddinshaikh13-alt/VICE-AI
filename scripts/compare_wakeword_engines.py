"""Compare selected wake detectors on one labelled local WAV corpus."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
RATE = 16000
FRAME = 1280


def load_clip(path):
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, RATE, "NONE"):
            raise ValueError(f"{path}: expected mono 16 kHz PCM16 WAV")
        data = wav.readframes(wav.getnframes())
    if not data or len(data) % 2:
        raise ValueError(f"{path}: empty or malformed PCM")
    return data


def label(path):
    name = path.stem.casefold()
    for key in ("positive", "negative", "background"):
        if name.startswith((key + "_", key + "-")):
            return key
    return "unlabelled"


def run_engine(engine, model, audio, threshold, patience, mel, embedding):
    import numpy as np
    if engine == "sherpa":
        from vice.wakeword import _create_sherpa_keyword_spotter, _is_vice_keyword
        spotter = _create_sherpa_keyword_spotter(model)
        stream = spotter.create_stream()
        def feed(frame):
            samples = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
            stream.accept_waveform(RATE, samples)
            while spotter.is_ready(stream):
                spotter.decode_stream(stream)
                result = spotter.get_result(stream)
                if result:
                    spotter.reset_stream(stream)
                    if _is_vice_keyword(result):
                        return True
            return False
        close = getattr(spotter, "close", None)
    elif engine == "openwakeword":
        from vice.wakeword_engines import OpenWakeWordDetector
        detector = OpenWakeWordDetector(model, melspec_model_path=mel, embedding_model_path=embedding, threshold=0.5 if threshold is None else threshold, patience=patience)
        feed, close = detector.accept_pcm16_frame, detector.close
    else:
        from vice.wakeword_engines import MicroWakeWordDetector
        detector = MicroWakeWordDetector(model, threshold=threshold)
        feed, close = detector.accept_pcm16_frame, detector.close
    frame_ms = 80.0
    first_hit = None
    elapsed = []
    started = time.perf_counter()
    try:
        for offset in range(0, len(audio), FRAME * 2):
            chunk = audio[offset:offset + FRAME * 2]
            if len(chunk) < FRAME * 2:
                chunk += bytes(FRAME * 2 - len(chunk))
            before = time.perf_counter()
            hit = feed(chunk)
            elapsed.append((time.perf_counter() - before) * 1000.0)
            if hit and first_hit is None:
                first_hit = (offset // (FRAME * 2) + 1) * frame_ms
    finally:
        if callable(close):
            close()
    return first_hit, elapsed, (time.perf_counter() - started) * 1000.0


def compare(engine, model, corpus, threshold, patience, mel, embedding):
    clips = sorted(corpus.rglob("*.wav"))
    if not clips:
        raise FileNotFoundError(f"No WAV files found under {corpus}")
    rows = []
    times = []
    for path in clips:
        kind = label(path)
        audio = load_clip(path)
        hit_ms, frame_times, wall_ms = run_engine(engine, model, audio, threshold, patience, mel, embedding)
        times.extend(frame_times)
        rows.append({"file": path.name, "label": kind, "detected": hit_ms is not None, "first_detection_ms_from_clip_start": hit_ms, "wall_ms": round(wall_ms, 3)})
    groups = {key: [row for row in rows if row["label"] == key] for key in ("positive", "negative", "background")}
    summary = {}
    for key, items in groups.items():
        summary[key] = {
            "clips": len(items),
            "hits": sum(row["detected"] for row in items),
            "rate": (sum(row["detected"] for row in items) / len(items)) if items else None,
        }
    ordered = sorted(times)
    return {
        "engine": engine, "model": str(model), "threshold": ("model_config" if engine == "microwakeword" and threshold is None else (0.5 if engine == "openwakeword" and threshold is None else threshold)), "patience_80ms_frames": patience,
        "sample_rate": RATE, "frame_ms": 80, "clip_count": len(rows), "summary": summary,
        "frame_inference_ms": {
            "mean": statistics.mean(times) if times else None,
            "p50": statistics.median(times) if times else None,
            "p95": ordered[min(len(ordered)-1, math.ceil(len(ordered)*0.95)-1)] if ordered else None,
        },
        "clips": rows,
        "limitations": ["Offline prerecorded corpus only; not end-to-end microphone wake latency.", "Results are comparable only when the same held-out clips and equivalent threshold calibration are used.", "A small corpus cannot substantiate a 10-hour false-activation target."]
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=("sherpa", "openwakeword", "microwakeword"), required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--threshold", type=float, default=None, help="optional threshold override; microWakeWord uses its manifest cutoff by default, openWakeWord uses 0.5")
    p.add_argument("--patience", type=int, default=2)
    p.add_argument("--melspec", type=Path)
    p.add_argument("--embedding", type=Path)
    p.add_argument("--json-out", type=Path)
    a = p.parse_args(argv)
    report = compare(a.engine, a.model, a.corpus, a.threshold, a.patience, a.melspec, a.embedding)
    output = json.dumps(report, indent=2)
    print(output)
    if a.json_out:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(output + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
