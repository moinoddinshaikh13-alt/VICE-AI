# VICE local ASR architecture

Last reviewed: 2026-12-10  
Scope: Windows desktop voice assistant and local dictation.

## Selected providers

| Order | Provider | Purpose | Language scope | Runtime |
|---|---|---|---|---|
| 1 | Qwen3-ASR 0.6B-HF | Primary multilingual recognition | 30 listed languages, including English and Hindi; Hinglish/code-switching must be benchmarked | Native Transformers, isolated Python 3.12 worker |
| 2 | NVIDIA Parakeet TDT 0.6B v3 (int8 ONNX) | Secondary recognizer for supported languages | 25 European languages; does not support Hindi | sherpa-onnx, CPU |
| 3 | Faster-Whisper small | Multilingual fallback, especially for unsupported Indian languages | Broad multilingual coverage | Existing VICE Python environment; CUDA then CPU fallback |
| Wake-word only | Sherpa-ONNX KWS, then Vosk compatibility fallback | Detect “VICE” / “HEY VICE” | Configured wake phrases | Existing VICE environment |

**Vosk is not a full-sentence transcription fallback.** The bundled Vosk small English model is retained only as a compatibility wake-word detector when Sherpa KWS is unavailable. It must not be selected by the ASR router.

## Language-aware routing

- Auto mode: try Qwen when installed. If Qwen returns an unusable transcript and its language result is supported by Parakeet, try Parakeet. Otherwise use Faster-Whisper. If Qwen is not installed and the language is unknown, do not guess Parakeet; use Faster-Whisper.
- Explicit English or a supported Parakeet language: Qwen first, then Parakeet, then Faster-Whisper.
- Hindi: Qwen first, Faster-Whisper fallback. Parakeet is always skipped.
- Hinglish: Qwen first, Faster-Whisper fallback when needed. Do not force an English-only model onto mixed Hindi/English speech.
- Marathi, Urdu, Bengali, Tamil, Telugu, Malayalam, Gujarati, Kannada, Punjabi and other languages not listed for Qwen/Parakeet: use Faster-Whisper.
- Explicit provider selection fails with an actionable message when its model is absent or the selected language is unsupported.

The current quality guard rejects empty, implausibly long and highly repetitive output. It cannot identify every plausible-but-wrong transcript; model selection must be validated with recorded utterances and WER/CER measurements rather than assuming confidence is available.

## Qwen3-ASR implementation

- Model: Qwen/Qwen3-ASR-0.6B-hf.
- Model revision: 7f1569a (pinned in the installer).
- Runtime: Transformers native AutoProcessor / AutoModelForMultimodalLM.
- Environment: separate Python 3.12 venv at %LOCALAPPDATA%\ViceAI\asr-environments\qwen3-asr-py312.
- Model cache: %LOCALAPPDATA%\ViceAI\models\Qwen3-ASR-0.6B-hf.
- The worker is a persistent local subprocess using a JSON-lines protocol. Audio is written to a temporary mono 16 kHz PCM WAV in %LOCALAPPDATA%\ViceAI\temp, passed by local path, and deleted after the request.
- The worker uses CUDA only when at least 4 GiB is free, leaving headroom for Ollama and Windows graphics allocations. Otherwise it uses CPU. This is a conservative starting policy, not a benchmark result.
- The worker loads the model once and reuses it. It does not download models or access the network during transcription.
- Initial Windows implementation is end-of-utterance/offline inference. The vLLM streaming backend is not a dependency of this Windows application.

## Parakeet implementation

- Model: NVIDIA NeMo Parakeet TDT 0.6B v3, converted to int8 ONNX for sherpa-onnx.
- Runtime: sherpa-onnx OfflineRecognizer.from_transducer, model_type="nemo_transducer", CPU provider.
- Model files: encoder.int8.onnx, decoder.int8.onnx, joiner.int8.onnx, tokens.txt.
- Model cache: %LOCALAPPDATA%\ViceAI\models\sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.
- Installer verifies the pinned archive size and SHA-256, rejects unsafe tar entries, extracts to a staging directory, validates all required files and only then replaces the model directory.
- The model is used only for languages in the explicit supported-language set. Hindi and Hinglish are not sent to Parakeet.

## Microphone and capture foundation

- Windows default capture is read through IMMDeviceEnumerator.GetDefaultAudioEndpoint(eCapture, eConsole), with eCommunications as the fallback role. eMultimedia is not used.
- The default IMMDevice endpoint ID is mapped to a PortAudio WASAPI device using PaWasapi_GetIMMDevice and exact endpoint-ID equality when the installed PortAudio DLL exports that API.
- PortAudio returns a borrowed COM pointer. VICE takes a temporary AddRef, reads IMMDevice.GetId, releases that temporary reference, and balances COM initialization.
- If the PortAudio build does not export PaWasapi_GetIMMDevice, VICE permits only one unique WASAPI friendly-name match. It never substitutes MME/WDM aliases for a Core Audio endpoint and rejects ambiguous matches.
- Wake-word and push-to-talk use the same resolver. IMMNotificationClient endpoint changes cause active capture streams to close and reopen. Default mode follows Windows default changes; an explicit user-selected device remains explicit.
- Temporary device loss is retried without silently choosing a different microphone.

## Setup and persistence

Run setup_voice_model.bat for the shared audio runtime and wake-word model. Run setup_asr_models.bat to install Qwen and Parakeet. The latter uses an isolated Qwen environment and persistent model caches under LocalAppData, so updating or moving the VICE source folder does not reinstall or redownload the large models. Model weights are not committed to the repository.

## Required acceptance benchmarks

Run on the target HP Victus (i5-14450HX, RTX 4050 6 GB VRAM, 24 GB RAM):

1. Record the same clean English, noisy English, Hindi, Hinglish and mixed-language utterances for all applicable engines.
2. Measure WER/CER against manually checked transcripts, not just whether a non-empty string is returned.
3. Measure end-of-utterance-to-transcript latency, cold start, warm inference, CPU/RAM/VRAM and GPU allocation with Ollama loaded and unloaded.
4. Test Qwen GPU selection at different free-VRAM levels and verify it does not destabilize Ollama or VICE.
5. Verify Parakeet is skipped for Hindi/Hinglish and other unsupported languages.
6. Verify Faster-Whisper fallback when either new model is missing, fails to load or returns an unusable transcript.
7. Verify the temporary WAV is removed after success, provider failure, timeout and worker shutdown.
8. Repeat with laptop microphone, USB/Bluetooth headset, endpoint changes, sleep/resume and long listening sessions.

No model is considered the default winner until these target-device benchmarks are recorded. The current code provides the provider architecture and installer; physical accuracy and latency acceptance remain pending.

## Model sources and licenses

- Qwen3-ASR model: https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf — Apache-2.0.
- Parakeet TDT v3 source model: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 — CC-BY-4.0.
- sherpa-onnx conversion/runtime: https://github.com/k2-fsa/sherpa-onnx — Apache-2.0.
