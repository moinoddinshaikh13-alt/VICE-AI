"""Permission-gated Windows WASAPI loopback capture for GFG lecture audio.

Only captures the selected/default speaker output. It never opens a microphone,
writes raw audio to disk, or starts unless both provider permission and the
user's explicit opt-in are true. Audio chunks remain in a bounded in-memory queue.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
import queue
import threading
import time


class LoopbackUnavailable(RuntimeError):
    """Raised when the selected Windows speaker cannot be loopback-captured."""


class LoopbackDeviceChanged(LoopbackUnavailable):
    """Raised when the Windows default speaker changes during capture."""


@dataclass(frozen=True)
class AudioChunk:
    samples: object
    sample_rate: int
    start_time: str
    end_time: str
    dropped_before: int = 0


def list_loopback_speakers(soundcard_module=None):
    """Return speaker IDs/names; IDs, not fuzzy names, are used for selection."""
    if soundcard_module is None:
        try:
            import soundcard as soundcard_module
        except ImportError as exc:
            raise LoopbackUnavailable(
                "System-audio capture requires SoundCard. Run setup_gfg.bat from the VICE installation."
            ) from exc
    try:
        speakers = soundcard_module.all_speakers()
    except Exception as exc:
        raise LoopbackUnavailable(f"Could not enumerate Windows output devices: {exc}") from exc
    results = []
    for speaker in speakers:
        channel_value = speaker.channels
        channel_count = len(channel_value) if isinstance(channel_value, (list, tuple)) else int(channel_value)
        results.append({
            "id": str(speaker.id), "name": str(speaker.name), "channels": channel_count,
        })
    return results


def _resolve_loopback_microphone(soundcard_module, speaker_id=None):
    """Resolve a loopback input from an exact render-device ID, never a mic."""
    try:
        speakers = soundcard_module.all_speakers()
        if speaker_id is None:
            speaker = soundcard_module.default_speaker()
        else:
            matches = [item for item in speakers if str(item.id) == str(speaker_id)]
            if len(matches) != 1:
                raise LoopbackUnavailable(
                    f"Selected speaker ID matched {len(matches)} output devices; refusing to guess."
                )
            speaker = matches[0]
        channel_value = speaker.channels
        channel_count = len(channel_value) if isinstance(channel_value, (list, tuple)) else int(channel_value)
        if channel_count < 2:
            raise LoopbackUnavailable(
                "The selected output exposes fewer than two channels; safe stereo loopback is unavailable."
            )
        loopback = soundcard_module.get_microphone(speaker.id, include_loopback=True)
        if not bool(getattr(loopback, "isloopback", False)):
            raise LoopbackUnavailable(
                "SoundCard did not return a loopback endpoint for the selected speaker."
            )
        return speaker, loopback
    except LoopbackUnavailable:
        raise
    except Exception as exc:
        raise LoopbackUnavailable(f"Could not open speaker loopback: {exc}") from exc


def _stereo_to_mono_16khz(audio, *, source_rate=48000):
    """Convert normalized frames×2-channel audio to bounded 16 kHz mono float32."""
    try:
        import numpy as np
    except ImportError as exc:
        raise LoopbackUnavailable("NumPy is required for loopback audio processing.") from exc
    data = np.asarray(audio, dtype=np.float32)
    if data.ndim != 2 or data.shape[0] == 0 or data.shape[1] < 2:
        raise LoopbackUnavailable("Loopback returned empty or non-stereo audio.")
    mono = np.mean(data[:, :2], axis=1, dtype=np.float32)
    if not np.isfinite(mono).all():
        raise LoopbackUnavailable("Loopback returned non-finite audio samples.")
    if int(source_rate) != 16000:
        target_count = max(1, int(round(len(mono) * 16000 / int(source_rate))))
        source_positions = np.arange(len(mono), dtype=np.float64)
        target_positions = np.arange(target_count, dtype=np.float64) * int(source_rate) / 16000
        mono = np.interp(target_positions, source_positions, mono).astype(np.float32)
    return np.clip(mono, -1.0, 1.0).astype(np.float32, copy=False)

def _chunk_time_range(capture_started_at, emitted_samples, sample_count):
    """Map sample offsets to stable UTC timestamps independent of processing delay."""
    start = capture_started_at + timedelta(seconds=int(emitted_samples) / 16000)
    end = start + timedelta(seconds=int(sample_count) / 16000)
    return start, end


class LoopbackAudioCapture:
    """Capture speaker output into a bounded queue; raw audio is never persisted."""

    def __init__(
        self, *, class_audio_permitted, user_opted_in, speaker_id=None,
        source_rate=48000, chunk_seconds=10, queue_chunks=6,
    ):
        if not isinstance(class_audio_permitted, bool) or not isinstance(user_opted_in, bool):
            raise ValueError("Provider permission and user opt-in must be explicit booleans.")
        if not class_audio_permitted or not user_opted_in:
            raise LoopbackUnavailable(
                "Lecture audio capture is disabled: provider permission and explicit user opt-in are both required."
            )
        if os.name != "nt":
            raise LoopbackUnavailable("GFG WASAPI loopback capture is supported only on Windows.")
        if isinstance(chunk_seconds, bool) or not 1 <= int(chunk_seconds) <= 30:
            raise ValueError("Audio chunk duration must be between 1 and 30 seconds.")
        if isinstance(queue_chunks, bool) or not 1 <= int(queue_chunks) <= 20:
            raise ValueError("Audio queue capacity must be between 1 and 20 chunks.")
        self.speaker_id = str(speaker_id) if speaker_id is not None else None
        self.source_rate = int(source_rate)
        if self.source_rate < 16000 or self.source_rate > 96000:
            raise ValueError("Loopback source rate must be between 16 and 96 kHz.")
        self.chunk_seconds = int(chunk_seconds)
        self._queue = queue.Queue(maxsize=int(queue_chunks))
        self._stop = threading.Event()
        self._thread = None
        self._error = None
        self._dropped = 0
        self._started = False
        self._ready = threading.Event()
        self._active_speaker_id = None
        self.speaker_name = ""

    @property
    def dropped_chunks(self):
        return self._dropped

    def start(self, timeout=8.0):
        """Start capture and wait until the WASAPI recorder is actually open."""
        if self._started or self._thread is not None:
            raise LoopbackUnavailable("Create a new loopback capture instance for each capture/recovery attempt.")
        self._started = True
        self._stop.clear()
        self._error = None
        self._ready.clear()
        self._thread = threading.Thread(
            target=self._capture_worker, name="VICE-GFG-Loopback", daemon=True
        )
        self._thread.start()
        if not self._ready.wait(timeout=max(0.1, float(timeout))):
            error = self._error
            try:
                self.stop()
            except Exception:
                pass
            if error is not None:
                raise error
            raise LoopbackUnavailable(
                "WASAPI loopback did not become ready before the startup timeout."
            )
        if self._error is not None:
            error = self._error
            try:
                self.stop()
            except Exception:
                pass
            raise error

    def _capture_worker(self):
        try:
            try:
                import soundcard
            except ImportError as exc:
                raise LoopbackUnavailable(
                    "System-audio capture requires SoundCard 0.4.6 in VICE's voice environment."
                ) from exc
            speaker, loopback = _resolve_loopback_microphone(soundcard, self.speaker_id)
            self.speaker_name = str(speaker.name)
            self._active_speaker_id = str(speaker.id)
            if self._stop.is_set():
                return
            frames_per_block = max(480, int(self.source_rate / 10))
            last_device_check = time.monotonic()
            target_chunk_samples = self.chunk_seconds * 16000
            capture_started_at = datetime.now(timezone.utc)
            emitted_samples = 0
            pending = []
            pending_samples = 0
            with loopback.recorder(
                samplerate=self.source_rate, channels=[0, 1],
                blocksize=frames_per_block,
            ) as recorder:
                self._ready.set()
                while not self._stop.is_set():
                    if time.monotonic() - last_device_check >= 5.0:
                        last_device_check = time.monotonic()
                        if self.speaker_id is None:
                            current_default = soundcard.default_speaker()
                            if str(current_default.id) != self._active_speaker_id:
                                raise LoopbackDeviceChanged(
                                    "Windows' default output device changed during lecture capture."
                                )
                        else:
                            available_ids = {str(item.id) for item in soundcard.all_speakers()}
                            if self._active_speaker_id not in available_ids:
                                raise LoopbackDeviceChanged(
                                    "The selected output device was disconnected during lecture capture."
                                )
                    block = recorder.record(numframes=frames_per_block)
                    converted = _stereo_to_mono_16khz(block, source_rate=self.source_rate)
                    if converted.size == 0:
                        continue
                    pending.append(converted)
                    pending_samples += int(converted.size)
                    while pending_samples >= target_chunk_samples:
                        import numpy as np
                        joined = np.concatenate(pending)
                        chunk = joined[:target_chunk_samples].copy()
                        remainder = joined[target_chunk_samples:].copy()
                        pending = [remainder] if remainder.size else []
                        pending_samples = int(remainder.size)
                        start, end = _chunk_time_range(
                            capture_started_at, emitted_samples, len(chunk)
                        )
                        emitted_samples += len(chunk)
                        self._enqueue(AudioChunk(
                            samples=chunk, sample_rate=16000,
                            start_time=start.isoformat(), end_time=end.isoformat(),
                            dropped_before=self._dropped,
                        ))
        except Exception as exc:
            if not self._stop.is_set():
                self._error = exc if isinstance(exc, LoopbackUnavailable) else LoopbackUnavailable(
                    f"Windows speaker loopback stopped: {exc}"
                )
            self._ready.set()

    def _enqueue(self, chunk):
        try:
            self._queue.put_nowait(chunk)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._dropped += 1
            self._queue.put_nowait(AudioChunk(
                samples=chunk.samples, sample_rate=chunk.sample_rate,
                start_time=chunk.start_time, end_time=chunk.end_time,
                dropped_before=self._dropped,
            ))

    def get_chunk(self, timeout=1.0):
        """Return the next ASR-ready chunk, or raise the capture error when stopped."""
        try:
            return self._queue.get(timeout=max(0.0, float(timeout)))
        except queue.Empty:
            if self._error is not None:
                raise self._error
            if self._stop.is_set():
                raise LoopbackUnavailable("Loopback capture has stopped.")
            return None

    def stop(self, timeout=3.0):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=max(0.1, float(timeout)))
        if self._thread and self._thread.is_alive():
            raise LoopbackUnavailable("Loopback capture did not stop within the timeout.")
        self._started = False
