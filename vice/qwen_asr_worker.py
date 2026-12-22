"""Persistent isolated Transformers worker for Qwen3-ASR.

Stdout is a JSON-lines protocol for the parent VICE process. Model/library logs
are redirected to stderr so they cannot corrupt protocol messages.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    args = parser.parse_args()
    protocol = sys.stdout
    sys.stdout = sys.stderr

    def emit(payload):
        protocol.write(json.dumps(payload, ensure_ascii=True) + "\n")
        protocol.flush()

    try:
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        model_dir = Path(args.model_dir)
        if not (model_dir / "config.json").is_file():
            raise RuntimeError("Qwen model directory has no config.json; run setup_asr_models.bat.")

        # Keep Ollama's conversational model and Windows graphics responsive.
        # Qwen3-ASR claims the GPU only when at least 2.5 GiB is currently free;
        # otherwise it runs on CPU rather than evicting or competing with Ollama.
        load_started = time.perf_counter()
        device_map = "cpu"
        dtype = torch.float32
        device_name = "cpu"
        cuda_free_gib = None
        cpu_reason = "CUDA is unavailable."
        if torch.cuda.is_available():
            try:
                free_bytes, _total_bytes = torch.cuda.mem_get_info(0)
                cuda_free_gib = round(float(free_bytes) / (1024 ** 3), 2)
                if free_bytes >= int(2.5 * 1024**3):
                    device_map = "cuda:0"
                    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
                    device_name = "cuda:0"
                    cpu_reason = ""
                else:
                    cpu_reason = (
                        f"Only {cuda_free_gib:.2f} GiB VRAM is free; "
                        "Qwen requires 2.5 GiB free VRAM and is using CPU to protect Ollama."
                    )
            except Exception as exc:
                cpu_reason = f"CUDA memory check failed ({type(exc).__name__}); using CPU."
        if device_map == "cpu":
            print(f"Qwen3-ASR CPU mode: {cpu_reason}", file=sys.stderr)

        processor = AutoProcessor.from_pretrained(
            str(model_dir), local_files_only=True
        )
        try:
            model = AutoModelForMultimodalLM.from_pretrained(
                str(model_dir),
                device_map=device_map,
                dtype=dtype,
                local_files_only=True,
                use_kernels=False,
            )
        except Exception as gpu_exc:
            if device_map == "cpu":
                raise
            print(
                f"Qwen CUDA model load failed ({type(gpu_exc).__name__}: {gpu_exc}); retrying on CPU.",
                file=sys.stderr,
            )
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
            device_map = "cpu"
            dtype = torch.float32
            device_name = "cpu"
            model = AutoModelForMultimodalLM.from_pretrained(
                str(model_dir),
                device_map="cpu",
                dtype=torch.float32,
                local_files_only=True,
                use_kernels=False,
            )
        model.eval()
        load_seconds = round(time.perf_counter() - load_started, 3)
        emit({
            "ready": True, "device": device_name, "dtype": str(model.dtype),
            "cuda_free_gib": cuda_free_gib, "cpu_reason": cpu_reason,
            "load_seconds": load_seconds,
        })
        print(
            f"Qwen3-ASR ready on {device_name}; model load took {load_seconds:.3f}s.",
            file=sys.stderr,
        )

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                if request.get("command") == "shutdown":
                    break
                audio_path = str(request.get("audio_path") or "")
                if not audio_path or not Path(audio_path).is_file():
                    raise RuntimeError("The temporary audio file is missing.")
                kwargs = {"audio": audio_path}
                if request.get("language"):
                    kwargs["language"] = request["language"]
                if request.get("prompt"):
                    kwargs["prompt"] = request["prompt"]
                inputs = processor.apply_transcription_request(**kwargs)
                inputs = inputs.to(model.device, model.dtype)
                inference_started = time.perf_counter()
                try:
                    with torch.inference_mode():
                        output_ids = model.generate(**inputs, max_new_tokens=256)
                except Exception as inference_error:
                    error_text = str(inference_error).casefold()
                    if device_map == "cpu" or not any(
                        marker in error_text
                        for marker in ("out of memory", "cuda", "cublas", "cudnn")
                    ):
                        raise
                    # Ollama may claim VRAM after the ASR model has loaded.
                    # Drop the CUDA model, retry this utterance on CPU, and
                    # keep the persistent worker alive in its lower-memory mode.
                    del model
                    try:
                        torch.cuda.empty_cache()
                    except Exception:
                        pass
                    try:
                        model = AutoModelForMultimodalLM.from_pretrained(
                            str(model_dir),
                            device_map="cpu",
                            dtype=torch.float32,
                            local_files_only=True,
                            use_kernels=False,
                        )
                    except Exception as cpu_fallback_error:
                        emit({
                            "ok": False,
                            "error": (
                                f"Qwen CUDA inference failed ({inference_error}); "
                                f"CPU fallback failed ({cpu_fallback_error})."
                            ),
                        })
                        return 2
                    model.eval()
                    device_map = "cpu"
                    device_name = "cpu"
                    dtype = torch.float32
                    inputs = inputs.to(model.device, model.dtype)
                    with torch.inference_mode():
                        output_ids = model.generate(**inputs, max_new_tokens=256)
                inference_seconds = round(time.perf_counter() - inference_started, 3)
                generated_ids = output_ids[:, inputs["input_ids"].shape[1]:]
                parsed = processor.decode(generated_ids, return_format="parsed")[0]
                emit({
                    "ok": True,
                    "text": str(parsed.get("transcription") or ""),
                    "language": parsed.get("language"),
                    "device": device_name,
                    "inference_seconds": inference_seconds,
                })
                print(
                    f"Qwen3-ASR transcription completed in {inference_seconds:.3f}s on {device_name}.",
                    file=sys.stderr,
                )
            except Exception as exc:
                emit({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
        return 0
    except Exception as exc:
        emit({
            "ready": False,
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(limit=8),
        })
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
