"""Local wake detector adapters sharing VICE's normalized 16 kHz PCM capture.

The capture owner, device resolution and recovery loop remain in WakeWordListener.
These adapters only consume complete PCM16 frames and return a strict Hey VICE hit.
Candidate runtimes are imported lazily and are never automatic fallbacks.
"""
from __future__ import annotations

from pathlib import Path
import math
import json
from typing import Callable

SAMPLE_RATE = 16000
CAPTURE_FRAME_SAMPLES = 1280  # Shared Windows capture uses 80 ms frames.
ALLOWED_ENGINES = frozenset({"sherpa", "openwakeword", "microwakeword"})


class WakeDetectorUnavailable(RuntimeError):
    """The explicitly selected wake detector or one of its local assets is missing."""


def normalize_engine_name(value: str | None) -> str:
    engine = str(value or "sherpa").strip().casefold().replace("-", "").replace("_", "")
    aliases = {
        "sherpa": "sherpa",
        "openwakeword": "openwakeword",
        "microwakeword": "microwakeword",
    }
    selected = aliases.get(engine)
    if selected is None:
        raise ValueError(
            "Unsupported wake_word_engine. Choose sherpa, openwakeword, or microwakeword."
        )
    return selected


def _validate_pcm16_frame(audio: bytes) -> None:
    if not isinstance(audio, bytes):
        raise TypeError("Wake detector input must be normalized PCM16 bytes.")
    expected = CAPTURE_FRAME_SAMPLES * 2
    if len(audio) != expected:
        raise ValueError(
            f"Wake detector expected an {CAPTURE_FRAME_SAMPLES}-sample PCM16 frame; "
            f"received {len(audio) // 2} samples."
        )


class SherpaWakeWordDetector:
    name = "Sherpa-ONNX CPU KWS"

    def __init__(self, model_path: Path, *, spotter_factory: Callable | None = None):
        from .wakeword import _create_sherpa_keyword_spotter

        factory = spotter_factory or _create_sherpa_keyword_spotter
        try:
            self._spotter = factory(Path(model_path))
            self._numpy = __import__("numpy")
        except Exception as exc:
            raise WakeDetectorUnavailable(
                f"Sherpa wake detector could not initialize: {type(exc).__name__}: {exc}"
            ) from exc
        self._stream = self._spotter.create_stream()

    def reset_stream(self) -> None:
        self._stream = self._spotter.create_stream()

    def accept_pcm16_frame(self, audio: bytes) -> bool:
        _validate_pcm16_frame(audio)
        from .wakeword import _is_vice_keyword

        samples = self._numpy.frombuffer(audio, dtype=self._numpy.int16).astype(
            self._numpy.float32
        ) / 32768.0
        self._stream.accept_waveform(SAMPLE_RATE, samples)
        while self._spotter.is_ready(self._stream):
            self._spotter.decode_stream(self._stream)
            result = self._spotter.get_result(self._stream)
            if result:
                self._spotter.reset_stream(self._stream)
                if _is_vice_keyword(result):
                    return True
        return False

    def close(self) -> None:
        close = getattr(self._spotter, "close", None)
        if callable(close):
            close()


class OpenWakeWordDetector:
    name = "openWakeWord ONNX CPU"

    def __init__(
        self,
        model_path: Path,
        *,
        melspec_model_path: Path | None = None,
        embedding_model_path: Path | None = None,
        threshold: float = 0.5,
        patience: int = 2,
        model_factory: Callable | None = None,
    ):
        model_path = Path(model_path)
        if not model_path.is_file() or model_path.suffix.casefold() != ".onnx":
            raise WakeDetectorUnavailable(
                "openWakeWord requires a local custom Hey VICE .onnx classifier model."
            )
        if not math.isfinite(float(threshold)) or not 0.0 < float(threshold) < 1.0:
            raise ValueError("openWakeWord threshold must be between 0 and 1.")
        if isinstance(patience, bool) or not 1 <= int(patience) <= 30:
            raise ValueError("openWakeWord patience must be between 1 and 30 frames.")
        if melspec_model_path is None or embedding_model_path is None:
            raise WakeDetectorUnavailable(
                "openWakeWord needs local ONNX melspectrogram and embedding feature models. "
                "Configure wake_word_openwakeword_melspec_path and "
                "wake_word_openwakeword_embedding_path."
            )
        feature_paths = (Path(melspec_model_path), Path(embedding_model_path))
        if any(not item.is_file() or item.suffix.casefold() != ".onnx" for item in feature_paths):
            raise WakeDetectorUnavailable(
                "openWakeWord feature-model paths must point to existing ONNX files."
            )
        try:
            if model_factory is None:
                from openwakeword.model import Model
                model_factory = Model
            self._model = model_factory(
                wakeword_models=[str(model_path)],
                inference_framework="onnx",
                enable_speex_noise_suppression=False,
                vad_threshold=0,
                melspec_model_path=str(feature_paths[0]),
                embedding_model_path=str(feature_paths[1]),
                ncpu=1,
                device="cpu",
            )
        except Exception as exc:
            raise WakeDetectorUnavailable(
                f"openWakeWord could not initialize its local ONNX models: {type(exc).__name__}: {exc}"
            ) from exc
        model_names = list(getattr(self._model, "models", {}).keys())
        if len(model_names) != 1:
            raise WakeDetectorUnavailable(
                "openWakeWord requires exactly one custom Hey VICE classifier model."
            )
        self._model_key = model_names[0]
        normalized_key = self._model_key.casefold().replace('-', '_').replace(' ', '_')
        if normalized_key not in {'hey_vice', 'heyvice'}:
            raise WakeDetectorUnavailable('The openWakeWord classifier must expose the exact Hey VICE model key.')
        self._threshold = float(threshold)
        self._patience = int(patience)
        self._above_threshold = 0

    def reset_stream(self) -> None:
        self._model.reset()
        self._above_threshold = 0

    def accept_pcm16_frame(self, audio: bytes) -> bool:
        _validate_pcm16_frame(audio)
        import numpy as np

        samples = np.frombuffer(audio, dtype=np.int16)
        predictions = self._model.predict(samples)
        score = float(predictions.get(self._model_key, 0.0))
        if not 0.0 <= score <= 1.0:
            raise WakeDetectorUnavailable(
                f"openWakeWord returned an invalid probability: {score!r}"
            )
        self._above_threshold = (
            self._above_threshold + 1 if score >= self._threshold else 0
        )
        if self._above_threshold >= self._patience:
            self._above_threshold = 0
            return True
        return False

    def close(self) -> None:
        self._model = None


class MicroWakeWordDetector:
    name = "microWakeWord TFLite CPU"

    def __init__(
        self,
        config_path: Path,
        *,
        threshold: float | None = None,
        detector_factory: Callable | None = None,
        features_factory: Callable | None = None,
    ):
        self._config_path = Path(config_path)
        if not self._config_path.is_file() or self._config_path.suffix.casefold() != ".json":
            raise WakeDetectorUnavailable(
                "microWakeWord requires a local Hey VICE model configuration .json file."
            )
        if threshold is not None and (not math.isfinite(float(threshold)) or not 0.0 < float(threshold) < 1.0):
            raise ValueError("microWakeWord threshold must be finite and between 0 and 1.")
        normalized_stem = self._config_path.stem.casefold().replace('-', '_').replace(' ', '_')
        if normalized_stem not in {'hey_vice', 'heyvice'}:
            raise WakeDetectorUnavailable('The microWakeWord config filename must identify the custom Hey VICE model.')
        try:
            manifest = json.loads(self._config_path.read_text(encoding='utf-8'))
            if manifest.get('type') != 'micro' or ' '.join(str(manifest.get('wake_word', '')).casefold().split()) != 'hey vice':
                raise ValueError('manifest must identify the exact Hey VICE phrase')
            model_name = manifest.get('model')
            if not isinstance(model_name, str) or not model_name.strip():
                raise ValueError('model must be a local TFLite filename')
            model_file = (self._config_path.parent / model_name).resolve(strict=True)
            model_root = self._config_path.parent.resolve(strict=True)
            if model_file.suffix.casefold() != '.tflite' or model_root not in model_file.parents or not model_file.is_file():
                raise ValueError('model must resolve to an adjacent local TFLite file')
            micro = manifest.get('micro')
            if not isinstance(micro, dict):
                raise ValueError('micro settings are missing')
            cutoff = float(micro['probability_cutoff'])
            if not math.isfinite(cutoff) or not 0.0 < cutoff < 1.0:
                raise ValueError('probability_cutoff must be finite and between 0 and 1')
            window = micro['sliding_window_size']
            if isinstance(window, bool) or int(window) < 1:
                raise ValueError('sliding_window_size must be a positive integer')
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise WakeDetectorUnavailable(f'Invalid local Hey VICE microWakeWord manifest: {exc}') from exc
        self._detector_factory = detector_factory
        self._features_factory = features_factory
        self._threshold_override = float(threshold) if threshold is not None else None
        self._load_runtime()

    def _load_runtime(self) -> None:
        try:
            if self._detector_factory is None or self._features_factory is None:
                from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures
                detector_factory = MicroWakeWord.from_config
                features_factory = MicroWakeWordFeatures
            else:
                detector_factory = self._detector_factory
                features_factory = self._features_factory
            self._detector = detector_factory(self._config_path)
            self._features = features_factory()
        except Exception as exc:
            raise WakeDetectorUnavailable(
                f"microWakeWord could not initialize its local TFLite model: {type(exc).__name__}: {exc}"
            ) from exc
        configured_threshold = getattr(self._detector, "probability_cutoff", None)
        try:
            resolved_threshold = self._threshold_override if self._threshold_override is not None else float(configured_threshold)
        except (TypeError, ValueError) as exc:
            raise WakeDetectorUnavailable('microWakeWord model config is missing a numeric probability_cutoff.') from exc
        if not math.isfinite(resolved_threshold) or not 0.0 < resolved_threshold < 1.0:
            raise WakeDetectorUnavailable('microWakeWord probability_cutoff must be finite and between 0 and 1.')
        self._threshold = resolved_threshold

    def reset_stream(self) -> None:
        # pymicro-wakeword has no detector reset API; rebuild state on reopen.
        old_detector = getattr(self, "_detector", None)
        close = getattr(old_detector, "close", None)
        if callable(close):
            close()
        self._load_runtime()

    def accept_pcm16_frame(self, audio: bytes) -> bool:
        _validate_pcm16_frame(audio)
        for offset in range(0, len(audio), 320):
            chunk = audio[offset:offset + 320]
            for feature_frame in self._features.process_streaming(chunk):
                probability = self._detector.process_streaming_prob(feature_frame)
                if probability is not None:
                    score = float(probability)
                    if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                        raise WakeDetectorUnavailable(f'microWakeWord returned an invalid probability: {score!r}')
                    if score >= self._threshold:
                        return True
        return False

    def close(self) -> None:
        detector = getattr(self, "_detector", None)
        close = getattr(detector, "close", None)
        if callable(close):
            close()


def create_wakeword_detector(
    engine: str,
    *,
    sherpa_model_path: Path,
    candidate_model_path: Path | None = None,
    openwakeword_melspec_model_path: Path | None = None,
    openwakeword_embedding_model_path: Path | None = None,
    candidate_threshold: float | None = None,
    candidate_patience: int = 2,
):
    selected = normalize_engine_name(engine)
    if selected == "sherpa":
        return SherpaWakeWordDetector(Path(sherpa_model_path))
    if candidate_model_path is None:
        raise WakeDetectorUnavailable(
            f"The {selected} detector is selected but wake_word_candidate_model_path is empty."
        )
    if selected == "openwakeword":
        return OpenWakeWordDetector(
            Path(candidate_model_path),
            melspec_model_path=openwakeword_melspec_model_path,
            embedding_model_path=openwakeword_embedding_model_path,
            threshold=0.5 if candidate_threshold is None else candidate_threshold,
            patience=candidate_patience,
        )
    return MicroWakeWordDetector(Path(candidate_model_path), threshold=candidate_threshold)
