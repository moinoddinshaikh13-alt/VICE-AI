# VICE local-model evaluation and VRAM scheduling

**Status:** Design and evidence record only. No production model default, Ollama settings, ASR device policy or user runtime configuration is changed by this document.

## 1. Decision under evaluation

The previous target-PC conversation benchmark already established that `qwen3:4b-instruct-2507-q4_K_M` was fast but did not meet VICE's conversational-quality bar. The existing report is:

`%LOCALAPPDATA%\ViceAI\diagnostics\conversation-benchmark-20261221T215815Z.json`

It covered 41 turns and both Chat/Voice surfaces. The report had zero automatic heuristic flags, but manual review identified poor Hinglish, awkward/garbled language, repeated correction handling, verbosity, stale current-product information and one severe Voice continuation that repeated content and ended incomplete. Human rubric fields were not filled. Do not treat zero heuristic flags as a quality pass.

The user has now downloaded the Ollama candidate `qwen3.5:4b` (reported download size approximately 3.3–3.5 GB). This is an evaluation candidate, **not yet the approved VICE default**. Keep the existing selected model setting unchanged until the new candidate passes quality, latency and coexistence tests. Do not pull or download any model automatically.

## 2. Candidate model facts and memory implications

The Ollama library lists `qwen3.5:4b` at approximately 3.3–4.0 GB, with a Q4_K_M 4.21B-parameter language model and a 334M-parameter BF16 vision projector in the published model details. The family is multimodal and advertises a 262,144-token native context, but that context is not an appropriate default on a 6 GB laptop GPU.

A third-party VRAM estimate for Q4_K_M at 8K context is approximately 4.5 GB total (weights, KV cache and runtime buffers). Treat this only as a planning estimate; actual usage depends on the installed Ollama build, GPU display reservation, context, prompt cache and runtime. The downloaded blob size is **not** the same as peak VRAM usage.

VICE's current Ollama client config uses `num_ctx=8192` by default unless the user's local config overrides it. Keep context bounded; do not increase it toward the model's advertised 262K context on the 6 GB GPU without measured evidence.

## 3. Existing VICE GPU and model lifecycle

### Conversational model

- The supplied UI backend routes Chat and Voice through `OllamaManager.respond()`.
- The local Ollama chat/stream requests currently send `keep_alive: "10m"`; a model can therefore remain resident after a turn.
- The runtime passes configured `num_ctx` and output limits; the current source does not centrally reserve GPU memory for ASR before an Ollama request.
- VICE has explicit model-unload methods and tests for unloading every loaded Ollama model using `keep_alive=0`. Do not unload the conversational model on every voice turn unless target-device measurements show that CPU ASR is unacceptable and the reload penalty is justified.

### Qwen3-ASR

- Runs in a separate Python 3.12 Transformers/PyTorch worker, not inside the main VICE environment.
- The current worker source checks live free CUDA memory and selects CUDA only when at least **2.5 GiB** is free; otherwise it selects CPU. If CUDA model loading fails, it retries on CPU.
- The worker is persistent while active. VICE shuts it down before switching to Faster-Whisper or Parakeet.
- The source-level threshold is 2.5 GiB. Older documentation saying 4 GiB is stale and has been corrected in the ASR architecture record.
- The threshold is a conservative gate, not proof that every ASR model/context will fit or run quickly.

### Faster-Whisper, Parakeet, wake word and VAD

- Faster-Whisper caches model objects and can try CUDA when configured as `auto`; it falls back to CPU after CUDA initialization/inference failure. The ASR router clears its cached model before switching to Qwen3-ASR, and stops Qwen before loading Faster-Whisper. However, there is no demonstrated global reservation preventing Faster-Whisper CUDA from competing with an Ollama model that remains loaded.
- Parakeet TDT is configured to run on CPU.
- Sherpa wake-word detection runs on CPU.
- Silero VAD uses the Sherpa-ONNX CPU path when available; RMS remains the fallback.
- Piper/Windows TTS is a separate output lane; measure its actual runtime footprint rather than assuming it uses no GPU.

## 4. Recommended coexistence policy to validate

The initial target should be **one GPU-heavy inference owner at a time**, with the conversational model retaining priority during an interactive session:

1. Keep Qwen3.5 (if accepted) resident for conversational response. Keep its context bounded to the existing configured value until measured.
2. Prefer CPU execution for Qwen3-ASR while the conversational model occupies the GPU. Permit Qwen ASR CUDA only when a live memory check shows safe headroom after reserving memory for Windows graphics, Ollama and runtime buffers. The current 2.5 GiB threshold must be validated against actual peak ASR allocation, not assumed sufficient.
3. Make Faster-Whisper's device decision aware of Ollama residency/free VRAM. Do not let its current `auto` CUDA attempt blindly compete with the conversational model. CPU is the safe fallback when the LLM owns the GPU.
4. Keep Parakeet, wake-word and VAD on their existing CPU paths unless separate measurements justify changing them.
5. Do not force-unload/reload the LLM for every utterance as the default. That could add model-load latency to every spoken turn. Evaluate an optional GPU-exclusive ASR mode only if CPU ASR latency proves unacceptable.
6. Retain explicit user-triggered VICE/Ollama unload controls. An explicit unload may release all model allocations; it must verify the model list is empty before reporting success.
7. Do not change `keep_alive`, `num_ctx`, quantization, ASR engine defaults or CUDA thresholds until the coexistence benchmark identifies the actual bottleneck.

This is a proposed policy, not an implemented GPU scheduler. A future central resource coordinator should report GPU ownership, current model residency, selected ASR device, free/used VRAM, CPU fallback reason and measured peak. It must fail safely when telemetry is unavailable.

## 5. Required target-PC measurements

Record the same measurements before and after choosing the conversational model:

- GPU name, total/used/free VRAM and desktop baseline.
- `ollama ps` output, including model, processor split and context.
- Ollama model digest, model load duration, cold/warm time-to-first-token, generation tokens/sec and peak VRAM.
- Qwen3-ASR startup/inference time, selected device, peak VRAM/RAM and real-time factor.
- Faster-Whisper Auto and CPU fallback latency/peak memory.
- Ten consecutive voice turns with the LLM kept resident; note any CUDA OOM, ASR CPU fallback, transcript quality regression, model reload or UI stall.
- Chat and Voice response quality on the same benchmark scenarios, with human rubric scores. Review Hinglish code-switching, naturalness, correction handling, verbosity, context retention and factual honesty.

Use local diagnostics only. Do not upload private transcripts or audio to external services.

## 6. Evaluation sequence

1. Confirm the installed tag/digest and current GPU baseline; do not alter the active VICE model config.
2. Run one targeted paired conversational acceptance harness with `--model qwen3.5:4b --surface both --think both --scenario casual_emotional_boundary --scenario natural_follow_up --scenario correction_handling --scenario honest_ai_identity`. This compares the same four high-value scenarios in Chat/Voice and Think OFF/ON (36 user turns total), sends Ollama's top-level `think` flag, uses VICE's 512-token OFF / 4096-token ON budgets by default, and does not change VICE's default model. It checks the casual-conversation boundary, context/follow-up, correction handling and honest identity without repeating the entire benchmark.
3. Compare the candidate report with the already-existing 21 December Qwen3 Instruct report. Human-review the same scenarios; automatic flags alone are insufficient.
4. Run the voice acceptance harness against the same microphone/sample conditions while recording `ollama ps` and GPU memory. Test Qwen ASR with the LLM resident and then Faster-Whisper fallback.
5. Only after measurements, decide whether to retain the candidate, adjust its Ollama sampling parameters, implement a GPU resource coordinator, or use CPU ASR while the LLM is resident.
6. If Qwen3.5 passes quality and coexistence, make a separately reviewed config-default change with rollback and regression tests. Until then, it remains an installed candidate only.

## 7. Useful PowerShell diagnostics

Run from a PowerShell window with Ollama running:

```powershell
ollama list
ollama ps
nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free --format=csv
ollama show qwen3.5:4b --parameters
```

Candidate text benchmark (no model download; it fails if the exact tag is not already installed):

```powershell
python scripts/conversation_acceptance.py --model qwen3.5:4b --surface both --think both
```

Voice/coexistence benchmark after the existing voice setup is ready. Each engine result now includes before/after GPU and Ollama snapshots:

```powershell
python scripts/voice_acceptance.py
```

The voice acceptance report records GPU/`ollama ps` snapshots globally and immediately before/after each ASR engine run. These are point-in-time snapshots, not peak VRAM telemetry; use a separate continuous `nvidia-smi` sampler if peak usage is required. Capture diagnostics with the conversational model loaded and again after VICE's explicit unload control. Do not share private audio or transcripts unless they have been reviewed and sanitized.

## 8. Acceptance gates

- **Quality:** candidate improves the failed Hinglish/naturalness/correction/verbosity cases without introducing critical honesty or context regressions; human rubric completed.
- **Performance:** cold/warm response latency and generation speed are acceptable on the actual HP Victus.
- **Coexistence:** no GPU OOM, no uncontrolled CUDA contention, stable ten-turn voice session, and clear CPU/GPU fallback reporting.
- **Resource policy:** only one GPU-heavy model is scheduled at a time unless measured headroom and repeatable tests prove concurrent execution safe.
- **Release safety:** no user config/default, model install, ASR environment, database or user data changed without explicit approval and a tested rollback.

## References

- Ollama Qwen3.5:4b model library: https://ollama.com/library/qwen3.5:4b
- Qwen3.5-4B model card and recommended sampling parameters: https://huggingface.co/Qwen/Qwen3.5-4B
- Ollama memory placement and `ollama ps` guidance: https://docs.ollama.com/faq
- Ollama context-length memory guidance: https://docs.ollama.com/context-length
- Ollama API `keep_alive`: https://docs.ollama.com/api/generate
