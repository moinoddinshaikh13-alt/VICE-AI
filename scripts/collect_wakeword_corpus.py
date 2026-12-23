"""Collect a consent-based, local Hey VICE evaluation corpus.

Audio is written only to the chosen local directory. Nothing is uploaded.
Positive clips must be spoken by consenting speakers; negative clips include
near-words and ordinary speech. The script never trains a model.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import wave
from datetime import datetime, timezone
from pathlib import Path

RATE = 16000
PHRASES = {
    "positive": ("Hey VICE",),
    "negative": ("VICE", "voice", "device", "advice", "Hey device", "Hey voice", "Hey vice versa"),
    "background": ("Read a short natural sentence without saying Hey VICE",),
}


def record_clip(device, seconds):
    try:
        import sounddevice as sd
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("Install sounddevice and numpy in VICE's existing environment first.") from exc
    audio = sd.rec(int(seconds * RATE), samplerate=RATE, channels=1, dtype="int16", device=device)
    sd.wait()
    samples = np.asarray(audio, dtype=np.int16).reshape(-1)
    if samples.size != int(seconds * RATE):
        raise RuntimeError("Microphone returned an incomplete recording.")
    return samples.tobytes()


def safe_id(value):
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip()).strip("_")
    if not cleaned:
        raise ValueError("Speaker ID must contain letters or numbers.")
    return cleaned[:32]


def write_wav(path, pcm):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm)


def collect(output, speaker, takes, seconds, device, categories):
    if not 1.0 <= seconds <= 5.0:
        raise ValueError("Clip duration must be between 1 and 5 seconds.")
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.jsonl"
    rows = []
    for category in categories:
        for phrase in PHRASES[category]:
            for take in range(1, takes + 1):
                print(f"\n[{category}] {speaker} take {take}/{takes}")
                print(f"Say: {phrase}")
                input("Press Enter when ready; recording starts immediately...")
                input("Press Enter to record now...")
                pcm = record_clip(device, seconds)
                timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
                filename = f"{category}_{speaker}_{timestamp}_{take:02d}.wav"
                path = output / filename
                write_wav(path, pcm)
                row = {
                    "file": filename,
                    "label": category,
                    "expected_phrase": phrase,
                    "speaker_id": speaker,
                    "sample_rate": RATE,
                    "channels": 1,
                    "sample_format": "PCM_S16LE",
                    "duration_seconds": seconds,
                    "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                rows.append(row)
                with manifest_path.open("a", encoding="utf-8") as manifest:
                    manifest.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(f"Saved locally: {path}")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--speaker-id", required=True, help="pseudonymous ID; do not use a real name")
    parser.add_argument("--takes", type=int, default=10)
    parser.add_argument("--seconds", type=float, default=2.5)
    parser.add_argument("--device", default=None)
    parser.add_argument("--categories", nargs="+", choices=tuple(PHRASES), default=["positive", "negative", "background"])
    args = parser.parse_args(argv)
    if not 1 <= args.takes <= 100:
        parser.error("--takes must be between 1 and 100")
    speaker = safe_id(args.speaker_id)
    print("Privacy: recording is local-only. Obtain consent from every speaker.")
    print("Do not record bystanders or private conversations. Delete clips whenever no longer needed.")
    print("A balanced first pass is 10 positive, 10 near-word-negative and 10 background clips per speaker.")
    rows = collect(args.output.expanduser().resolve(), speaker, args.takes, args.seconds, args.device, args.categories)
    print(f"Collected {len(rows)} labelled clips. Manifest: {args.output.expanduser().resolve() / 'manifest.jsonl'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCollection cancelled.", file=sys.stderr)
        raise SystemExit(130)
