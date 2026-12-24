#!/usr/bin/env python3
"""Evaluate an exported openWakeWord ONNX candidate on held-out generated WAVs."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from openwakeword.model import Model

def read_wav(path: Path) -> np.ndarray:
    sr, audio = wavfile.read(path)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != 16000:
        raise ValueError(f"{path}: expected 16 kHz, got {sr}")
    if audio.dtype == np.int16:
        return audio
    if np.issubdtype(audio.dtype, np.floating):
        return np.clip(audio, -1, 1).astype(np.float32)
    raise ValueError(f"{path}: unsupported dtype {audio.dtype}")

def score_clip(model: Model, path: Path) -> float:
    audio = read_wav(path)
    # Training augmentation pads short TTS clips to a minimum 2-second window.
    # openWakeWord needs 16 x 80 ms frames before its classifier has a full context.
    # Left-pad held-out clips to the same minimum duration so short phrases are scored.
    min_samples = 32000
    if len(audio) < min_samples:
        pad = min_samples - len(audio)
        audio = np.pad(audio, (pad, 0), mode="constant")
    model.reset()
    scores = []
    # openWakeWord's default frame size is 80 ms at 16 kHz.
    for start in range(0, len(audio) - 1279, 1280):
        frame = audio[start:start+1280]
        result = model.predict(frame)
        if result:
            scores.append(float(result.get("hey_vice", 0.0)))
    return max(scores, default=0.0)

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--positive-dir", required=True, type=Path)
    p.add_argument("--negative-dir", required=True, type=Path)
    p.add_argument("--report", required=True, type=Path)
    p.add_argument("--threshold", type=float, default=0.5)
    a=p.parse_args()
    if not a.model.is_file(): raise SystemExit(f"Missing ONNX model: {a.model}")
    positives=sorted(a.positive_dir.glob("*.wav"))
    negatives=sorted(a.negative_dir.glob("*.wav"))
    if not positives or not negatives: raise SystemExit("Held-out positive and negative WAV sets must both be non-empty.")
    model=Model(wakeword_model_paths=[str(a.model)], inference_framework="onnx")
    pos=[score_clip(model,x) for x in positives]
    neg=[score_clip(model,x) for x in negatives]
    report={
      "model":a.model.name,"threshold":a.threshold,
      "positive_count":len(pos),"positive_hits":sum(x>=a.threshold for x in pos),
      "positive_recall":sum(x>=a.threshold for x in pos)/len(pos),
      "negative_count":len(neg),"negative_false_activations":sum(x>=a.threshold for x in neg),
      "negative_false_activation_rate":sum(x>=a.threshold for x in neg)/len(neg),
      "positive_score_min":min(pos),"positive_score_median":float(np.median(pos)),
      "positive_score_max":max(pos),"negative_score_max":max(neg),
      "positive_scores":pos,"negative_scores":neg,
      "threshold_sweep":{str(t):{"positive_recall":sum(x>=t for x in pos)/len(pos),"negative_false_activation_rate":sum(x>=t for x in neg)/len(neg)} for t in (0.5,0.7,0.8,0.85,0.9,0.92,0.93,0.94,0.95,0.97,0.99)},
      "note":"Synthetic held-out clips only; not a live microphone or false-activations-per-hour acceptance result."
    }
    a.report.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
