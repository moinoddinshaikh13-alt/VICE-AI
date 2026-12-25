# VICE voice output technology research — 2026-12-21

**Status:** Research only. No TTS engine has been installed, downloaded, selected for production or integrated.  
**Target:** Natural, low-latency, interruptible, offline speech output on Windows while preserving the existing voice pipeline and fallback behavior.

## 1. What VICE currently does

The active UI adapter is **vice/supplied_ui/voice_engine.py** (TTSSpeaker). It delegates to **SpeechController** in **vice/voice.py**.

Current SpeechController:
- Supports auto, piper and windows engine modes.
- Prefers Piper when a configured local voice model is present.
- Loads the Piper voice once in its worker.
- Synthesizes the complete utterance into a temporary WAV, then plays that WAV with winsound.PlaySound.
- Falls back to Windows pyttsx3 if Piper is unavailable or fails.
- Has a bounded queue, Stop Speech cancellation/barrier handling and completion callbacks that must be preserved.
- The speech-text helper removes Markdown/code formatting and normalizes symbols/punctuation, but it does not summarize or shorten the answer. If the LLM produces a long response, the current TTS layer will still speak almost all of it.

This means the current Piper path is **not streaming generated audio while the model is still synthesizing**. The UI waits for the LLM response, then sends the resulting spoken text to TTS. That creates two serial waits: full LLM response, then full TTS synthesis. It also means voice naturalness depends on both the spoken-text policy and the TTS model; replacing the TTS model alone will not fix overly long or formal spoken text.

**A likely prosody defect was found:** `SpeechController.speak()` in `vice/voice.py` normalizes the text before the engine is selected (around lines 1185–1187). The shared `prepare_speech_text()` path converts every question mark and exclamation mark to a period. Its comment cites SAPI behavior, but the same normalized string is then sent to Piper. Piper's upstream issue #128 explicitly treats question/exclamation punctuation as prosody-relevant and discusses preserving it. This may flatten question intonation for Piper. It is a code-level hypothesis, not yet an acoustic confirmation. After the baseline, compare identical Piper samples with punctuation preserved for Piper and SAPI-specific normalization for Windows TTS; add regression tests before changing production behavior.

**Engine-selection caveat:** the configured voice engine defaults to auto. The controller uses Piper only when a Piper voice ID is configured and the corresponding local model is available; otherwise it falls back to Windows pyttsx3. The example config sets en_US-amy-medium, but the actual user config and model-file availability must be checked before attributing the sound to Piper. Record the active engine and voice ID in each audio test.

The project already includes sounddevice, NumPy and microphone capture support in its optional voice requirements. A PCM streaming output path may therefore be possible without adding a second audio playback library, but it needs a Windows device/latency smoke test.

The example config has live_mode_enabled=false and live_barge_in_enabled=false. The one-wake-word follow-up session is opt-in; if the Voice & Speech toggle is off, requiring Hey VICE again is expected. Even when enabled, the current live session is also **half-duplex**: microphone capture is stopped while VICE speaks, and the session returns to listening after TTS completion. A streaming TTS engine alone will not provide voice barge-in. True interruption requires a separate, carefully tested path for continuous microphone capture, acoustic echo cancellation, speech-vs-speaker-output discrimination, VAD and immediate playback cancellation. Keep this separate from the TTS model choice.

## 2. Candidate comparison

| Candidate | Quality/voice capability | Streaming | Resource and Windows fit | License / main risk |
|---|---|---|---|---|
| Existing Piper | Current local neural voice; current baseline sounds too robotic in user testing | Current VICE adapter synthesizes a full utterance to WAV before playback | Lightweight, CPU-friendly, already integrated | Piper engine is GPL-3.0; each voice model has its own license |
| Kokoro-ONNX 82M | Small model with multiple preset voices; wrapper examples include English and Hindi phonemization | Python wrapper exposes an async create_stream() generator that yields audio chunks; optional continuous=True joins long-form prosody at about 1.4x compute | Python 3.10–3.13, CPU and optional GPU ONNX Runtime; repository CI includes Windows 2022. Quantized ONNX model is about 92 MB | Wrapper MIT, model Apache-2.0. Async streaming and PyInstaller packaging need a real Windows test |
| Qwen3-TTS Python package | 0.6B/1.7B family, expressive style controls, 10 listed languages | **Not currently suitable for true local Python streaming:** non_streaming_mode=False simulates streaming text arrangement, not streaming audio generation | Fresh Python 3.12 environment recommended; PyTorch stack and FlashAttention 2 add installation/resource complexity | Apache-2.0 model/repo. Do not choose it for streaming until the local Python API exposes real audio chunks |
| Qwen3-TTS through NVIDIA NVIGI | 0.6B Base model, Q4_K_M default; voice cloning/reference audio supported | Native plugin emits 24 kHz mono PCM through streaming callbacks | Windows 10/11 x64; CUDA, Vulkan and D3D12 plugins. NVIDIA's example sets a 2048 MB VRAM budget; this is a configuration example, not a measured peak-memory guarantee | Upstream model assets Apache-2.0. NVIGI runtime terms and packaging must be reviewed. C++ API/sidecar integration is more work; consistent voice conditioning requires a reference |
| F5-TTS / larger PyTorch TTS stacks | Potentially strong quality and style control | Streaming and Windows behavior vary by implementation | Heavier runtime and more dependency/VRAM pressure | Model-weight licenses can be more restrictive; not a first candidate for this private, no-paid-dependency project |

## 3. Research findings that change the decision

### Kokoro-ONNX is the best first candidate to evaluate

The project repository documents:
- Python 3.10, 3.11, 3.12 and 3.13 support.
- CPU support plus an optional GPU extra for Windows/Linux x64.
- ONNX Runtime, espeak-ng loader, phonemizer and NumPy dependencies.
- An async streaming API that yields synthesized audio chunks while later chunks are produced in a worker thread.
- A continuous=True path for long text that uses overlapping windows to carry prosody across joins, at approximately 1.4x compute.
- A Windows 2022 workflow exists, but its current job runs the synchronous save example rather than the async create_stream path. A separate CUDA example is documented as tested on an RTX 4060 Ti with CUDA 12.1 / cuDNN 9.1.0.
- The official wrapper is MIT and the Kokoro model is Apache-2.0.

The ONNX model is 82M parameters. The published quantized ONNX file is about 92.4 MB. The upstream model card is English-tagged, while the wrapper repository includes additional language examples such as Hindi using a phonemizer/G2P path. Treat Hindi/Hinglish pronunciation as a test requirement, not a guaranteed quality claim.

**Windows caveat:** A third-party Windows application reported a hang in its packaged create_stream() path and switched its preview path to synchronous create(). This is not proof that the library is generally broken on Windows, but it makes a packaged-Windows streaming smoke test mandatory before selecting it.

### Qwen3-TTS is promising, but there are two different integration paths

The official Qwen3-TTS repository advertises low-latency streaming architecture and lists 0.6B/1.7B variants with ten languages; the listed language set does not include Hindi, so it is not an obvious Hinglish solution. However, the current official Python inference methods document that non_streaming_mode=False does not enable true streaming input or streaming generation. The maintainer discussion confirms true streaming was planned for a later serving path.

NVIDIA's NVIGI Qwen3-TTS pack is a separate Windows-native option:
- Qwen 0.6B Base Talker in Q4_K_M by default, with optional Q8_0.
- CUDA, Vulkan and D3D12 plugin backends.
- Streaming PCM callbacks at 24 kHz mono.
- Public C++ API and a CLI sample.
- NVIDIA's published performance baseline was measured on an RTX 4090, not the target RTX 4050; do not extrapolate those numbers.
- The sample config sets a 2048 MB VRAM budget, but target-device peak memory and coexistence with Ollama must still be measured.
- The packaged Base model uses reference audio/voice-conditioning for a consistent speaker; the unconditioned sample can vary its voice.
- The pack's standalone scope is TTS only; ASR/GPT are separate optional SDK overlays.

This is the stronger Qwen path for genuine Windows PCM streaming, but it requires a small native C++ adapter or sidecar, runtime/license review, model/runtime packaging and an explicit target-GPU test. It is not the first integration to attempt.

## 4. Recommendation — evaluate, do not integrate yet

1. Keep Piper and Windows TTS as production fallbacks. Do not remove or rewrite SpeechController.
2. First run an isolated Kokoro-ONNX evaluation on Windows with Python 3.12, initially on CPU so Ollama keeps the GPU. Use a dedicated environment; do not add its packages to VICE's core dependency set yet.
3. Test its streaming generator on the actual packaged Windows build, not just a developer script. If the async generator is unreliable, test sentence-batched synchronous generation and measure the join quality.
4. If CPU latency is too high, test the optional ONNX GPU provider only after checking CUDA/cuDNN compatibility and VRAM while the selected Ollama model is resident.
5. If Kokoro quality or voice expressiveness is insufficient, evaluate NVIDIA NVIGI Qwen3-TTS Q4_K_M as a second candidate. Do not start a C++ wrapper until license/runtime terms and target-GPU memory are verified.
6. Keep the engine behind the existing SpeechController interface. A future adapter must preserve queue ordering, Stop Speech cancellation, completion callbacks, output-device recovery and fallback behavior.
7. Do not send the entire Markdown response directly to TTS. Keep a concise spoken-response rendering layer.
8. The eventual low-latency voice bridge should consume Ollama's streamed text, buffer until safe sentence boundaries, normalize that sentence for speech, and enqueue it while the model continues generating. Do not speak raw token fragments, Markdown/code blocks, hidden planning, tool arguments or unverified action claims.
9. Stop Speech must cancel the active audio stream and clear queued sentences; it must not leave stale chunks that play after the user has interrupted. Preserve the existing ordered queue, completion callbacks and output-device recovery.

## 5. Required A/B test before choosing

Use the same fixed text samples with the current Piper voice and each candidate:
- Short conversational acknowledgement.
- Natural follow-up question.
- Technical explanation with punctuation and code terms.
- Long explanation with several paragraphs.
- English/Hinglish mixed sentence and Hindi pronunciation sample.
- A response that is stopped during playback.

Record:
- Time to first audible chunk.
- Real-time factor and total synthesis time.
- CPU, RAM, GPU and VRAM before/after and while Ollama is loaded.
- Naturalness, pronunciation, pacing, voice consistency and audible chunk joins.
- Stop Speech response time and whether stale chunks resume.
- Behavior after device removal and output-device switching.
- Windows packaged-build behavior.
- Question/exclamation intonation with the current shared normalizer versus engine-specific punctuation handling.

No numeric pass threshold is set yet. Establish the current Piper baseline first, then set thresholds from measured results.

## 6. Sources reviewed

- Kokoro ONNX implementation and streaming API: https://github.com/thewh1teagle/kokoro-onnx
- Kokoro ONNX model card and quantized model sizes: https://huggingface.co/onnx-community/Kokoro-82M-ONNX
- Qwen3-TTS official repository: https://github.com/QwenLM/Qwen3-TTS
- Qwen3-TTS Python inference API: https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/inference/qwen3_tts_model.py
- Qwen maintainer discussion on true streaming: https://github.com/QwenLM/Qwen3-TTS/discussions/64
- NVIDIA Qwen3-TTS Windows getting started: https://docs.nvidia.com/ace-for-games/qwen-tts/1.0/getting-started.html
- NVIDIA Qwen3-TTS programming guide and PCM callbacks: https://docs.nvidia.com/ace-for-games/qwen-tts/1.0/programming-guide-tts-qwen3.html
- NVIDIA NVIGI pack performance, model and license details: https://docs.nvidia.com/ace-for-games/qwen-tts/1.0/nvigi-developer-pack.html and https://docs.nvidia.com/ace-for-games/qwen-tts/1.0/nvigi-qwen3-model-card.html
- Community Windows packaging caveat for Kokoro async streaming: https://github.com/dagaza/Qube/blob/main/CHANGELOG.md
- Piper punctuation/prosody issue #128: https://github.com/OHF-Voice/piper1-gpl/issues/128

**No model was downloaded, no new dependency was installed and no production TTS code was changed during this research.**
