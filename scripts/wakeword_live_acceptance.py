"""Live HP Victus wake-word recall, latency and long-session acceptance.

The script uses WakeWordListener itself, including the selected detector,
exclusive microphone ownership, Windows Core Audio endpoint mapping and stream
recovery. It records only timing/device/level metadata; no PCM is saved.
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _build_listener(args):
    from vice.config import load_config
    from vice.wakeword import WakeWordListener

    cfg = load_config()
    root = PROJECT_ROOT
    configured = cfg.get("wake_word_model_path")
    if configured and Path(str(configured)).name == (
        "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
    ):
        configured = None
    keyword_model = Path(configured or (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "ViceAI" / "models"
        / "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
    ))
    if not keyword_model.is_absolute():
        keyword_model = root / keyword_model
    candidate_model = cfg.get("wake_word_candidate_model_path") or None
    if candidate_model:
        candidate_model = Path(str(candidate_model))
        if not candidate_model.is_absolute():
            candidate_model = root / candidate_model
    mel_model = cfg.get("wake_word_openwakeword_melspec_path") or None
    if mel_model:
        mel_model = Path(str(mel_model))
        if not mel_model.is_absolute():
            mel_model = root / mel_model
    embedding_model = cfg.get("wake_word_openwakeword_embedding_path") or None
    if embedding_model:
        embedding_model = Path(str(embedding_model))
        if not embedding_model.is_absolute():
            embedding_model = root / embedding_model
    listener = WakeWordListener(
        "",
        "hey vice",
        input_device=args.device if args.device is not None else cfg.get("voice_input_device", "default"),
        keyword_model_path=str(keyword_model),
        detector_engine=args.engine or cfg.get("wake_word_engine", "sherpa"),
        candidate_model_path=str(candidate_model) if candidate_model else None,
        openwakeword_melspec_model_path=str(mel_model) if mel_model else None,
        openwakeword_embedding_model_path=str(embedding_model) if embedding_model else None,
        candidate_threshold=cfg.get("wake_word_candidate_threshold"),
        candidate_patience=cfg.get("wake_word_candidate_patience", 2),
    )
    return listener


def activation_latency_ms(first_voice_at, detected_at):
    if first_voice_at is None or detected_at is None:
        return None
    return max(0.0, (float(detected_at) - float(first_voice_at)) * 1000.0)


def _run_attempt(listener_factory, index, total, timeout, voice_threshold, phrase_kind):
    ready = threading.Event()
    detected = threading.Event()
    armed = threading.Event()
    first_voice_at = {"value": None}
    detected_at = {"value": None}
    latest = {"snapshot": {}}
    errors = []
    reconnects = []

    listener = listener_factory()
    def on_status(snapshot):
        latest["snapshot"] = dict(snapshot)
        if not armed.is_set():
            return
        level = float(snapshot.get("audio_level") or 0.0)
        if first_voice_at["value"] is None and level >= voice_threshold:
            # last_audio_at is timestamped by the actual capture worker, not
            # by this UI/test callback, so callback scheduling is excluded.
            first_voice_at["value"] = snapshot.get("last_audio_at") or time.monotonic()

    def on_wake():
        detected_at["value"] = time.monotonic()
        detected.set()

    listener.start(
        on_wake,
        on_error=errors.append,
        on_ready=ready.set,
        on_reconnecting=reconnects.append,
        on_status=on_status,
    )
    if not ready.wait(15.0):
        listener.stop(wait=True, timeout=5.0)
        detail = errors[-1] if errors else "microphone did not become ready within 15 seconds"
        raise RuntimeError(f"Wake listener failed to become ready: {detail}")

    prompt = (
        f"Attempt {index}/{total}: say 'Hey VICE' after pressing Enter"
        if phrase_kind == "positive"
        else f"Negative {index}/{total}: say ordinary speech / 'voice', 'device', 'advice' or standalone 'VICE' — do NOT say Hey VICE"
    )
    input(prompt + ": ")
    # Arm only after Enter. The listener is already live, but background audio
    # while the user is reading the prompt must not count as phrase onset or
    # create a pre-trial activation.
    armed.set()
    detected.wait(timeout)
    listener.stop(wait=True, timeout=5.0)

    snapshot = listener.status
    level = float(snapshot.get("audio_level") or 0.0)
    latency = activation_latency_ms(first_voice_at["value"], detected_at["value"])
    result = {
        "detected": detected.is_set(),
        "latency_ms": latency,
        "audio_level": level,
        "input_device": snapshot.get("input_device"),
        "input_host_api": snapshot.get("input_host_api"),
        "detector": snapshot.get("detector"),
        "audio_frames": snapshot.get("audio_frames", 0),
        "error": errors[-1] if errors else None,
        "reconnects": len(reconnects),
    }
    if result["detected"]:
        if latency is None:
            print(
                f"HIT · onset threshold not crossed (try lowering --voice-threshold; "
                f"last mic level {level * 100:.0f}%)"
            )
        else:
            print(f"HIT · approximate live activation latency {latency:.0f} ms")
    else:
        print(
            f"MISS / FALSE REJECT · no wake event within {timeout:.1f}s "
            f"· last mic level {level * 100:.0f}%"
        )
    print(
        "Listener:", result["detector"], "·", result["input_device"],
        "·", result["input_host_api"], "· frames:", result["audio_frames"],
        "· reconnects:", result["reconnects"],
    )
    if result["error"]:
        print("Listener error:", result["error"])
    return result


def _run_soak(listener_factory, duration):
    ready = threading.Event()
    errors = []
    reconnects = []
    latest = {"snapshot": {}}
    wake_count = {"value": 0}
    listener = listener_factory()

    def on_wake():
        wake_count["value"] += 1

    def on_status(snapshot):
        latest["snapshot"] = dict(snapshot)

    listener.start(
        on_wake,
        on_error=errors.append,
        on_ready=ready.set,
        on_reconnecting=reconnects.append,
        on_status=on_status,
    )
    if not ready.wait(15.0):
        listener.stop(wait=True, timeout=5.0)
        raise RuntimeError(
            errors[-1] if errors else "Microphone did not become ready within 15 seconds."
        )

    print(f"Listening soak started for {duration:.0f}s. Do not say Hey VICE.")
    stalls = 0
    last_frame_count = int(latest["snapshot"].get("audio_frames") or 0)
    last_progress = time.monotonic()
    end_at = time.monotonic() + duration
    while time.monotonic() < end_at:
        time.sleep(1.0)
        snapshot = latest["snapshot"]
        frames = int(snapshot.get("audio_frames") or 0)
        if frames > last_frame_count:
            last_frame_count = frames
            last_progress = time.monotonic()
        elif snapshot.get("state") == "LISTENING" and time.monotonic() - last_progress > 3.0:
            stalls += 1
            last_progress = time.monotonic()
            print("WARNING · no new microphone frames for more than 3 seconds")
    listener.stop(wait=True, timeout=5.0)
    snapshot = listener.status
    print(
        f"Soak complete · frames={snapshot.get('audio_frames', 0)} "
        f"· reconnects={len(reconnects)} · stalls={stalls} "
        f"· unexpected wake triggers={wake_count['value']} "
        f"· detector={snapshot.get('detector')}"
    )
    if errors:
        print("Last listener error:", errors[-1])
    return {
        "frames": snapshot.get("audio_frames", 0),
        "reconnects": len(reconnects),
        "stalls": stalls,
        "wake_triggers": wake_count["value"],
        "errors": bool(errors),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Measure live Hey VICE wake recall/latency and microphone long-session stability."
    )
    parser.add_argument("--attempts", type=int, default=10, help="positive wake-word attempts")
    parser.add_argument("--negative-attempts", type=int, default=5, help="near-word/ordinary-speech negative controls")
    parser.add_argument("--timeout", type=float, default=5.0, help="seconds to wait after each phrase")
    parser.add_argument("--voice-threshold", type=float, default=0.025,
                        help="scaled VICE mic-level threshold used to estimate phrase onset")
    parser.add_argument("--device", default=None, help="microphone index/name; default uses VICE configuration")
    parser.add_argument("--engine", choices=("sherpa", "openwakeword", "microwakeword"), default=None,
                        help="explicit detector override; defaults to wake_word_engine in config.json")
    parser.add_argument("--soak-seconds", type=float, default=0.0,
                        help="optional continuous-listener soak duration; e.g. 600 for 10 minutes")
    args = parser.parse_args(argv)

    if args.attempts < 1 or args.negative_attempts < 0:
        parser.error("--attempts must be >=1 and --negative-attempts must be >=0")
    if not 1.0 <= args.timeout <= 20.0:
        parser.error("--timeout must be between 1 and 20 seconds")
    if not 0.0 <= args.voice_threshold <= 1.0:
        parser.error("--voice-threshold must be between 0 and 1")
    if args.soak_seconds < 0 or args.soak_seconds > 7200:
        parser.error("--soak-seconds must be between 0 and 7200 seconds")

    listener_factory = lambda: _build_listener(args)

    print("VICE live wake-word acceptance")
    print("Privacy: no PCM is saved or uploaded; only timing, device and signal metadata is printed.")
    print("Latency is measured from the first captured frame above the configured energy threshold; it is approximate.")
    print("Selected engine:", args.engine or "config.json")

    if args.soak_seconds:
        result = _run_soak(listener_factory, args.soak_seconds)
        return 0 if (
            result["stalls"] == 0
            and result["wake_triggers"] == 0
            and not result["errors"]
        ) else 1

    positives = []
    negatives = []
    for index in range(1, args.attempts + 1):
        positives.append(
            _run_attempt(listener_factory, index, args.attempts, args.timeout, args.voice_threshold, "positive")
        )
    for index in range(1, args.negative_attempts + 1):
        negatives.append(
            _run_attempt(listener_factory, index, args.negative_attempts, args.timeout, args.voice_threshold, "negative")
        )

    hits = sum(1 for item in positives if item["detected"])
    false_activations = sum(1 for item in negatives if item["detected"])
    latencies = [item["latency_ms"] for item in positives if item["latency_ms"] is not None]
    print("\n=== Live acceptance summary ===")
    print(f"Positive recall: {hits}/{len(positives)}")
    print(f"Negative false activations: {false_activations}/{len(negatives)}")
    if latencies:
        print(f"Median live activation latency: {statistics.median(latencies):.0f} ms")
        print(f"Fastest / slowest measured: {min(latencies):.0f} / {max(latencies):.0f} ms")
    else:
        print("No usable voice-onset-to-detection latency measurements were captured.")
    print("Negative controls include standalone VICE; only Hey VICE is an activation phrase.")
    print("Run with --attempts 30 --negative-attempts 30 for release acceptance.")
    print("Run separately with --soak-seconds 600 to check long-session capture continuity.")
    return 0 if hits == len(positives) and false_activations == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
