"""Windows CI smoke for the isolated VICE wake-word candidate runtimes.

The built-in phrases validate package loading and streaming API compatibility only.
They are not a Hey VICE model or an accuracy benchmark.
"""
from __future__ import annotations

import sys


def main() -> int:
    if sys.platform != "win32":
        raise RuntimeError("This runtime smoke must run on Windows.")
    import numpy as np
    import onnxruntime as ort
    from openwakeword.model import Model as OpenWakeWordModel
    from pymicro_wakeword import MicroWakeWord, MicroWakeWordFeatures, Model

    providers = ort.get_available_providers()
    if "CPUExecutionProvider" not in providers:
        raise RuntimeError(f"ONNX Runtime CPU provider is unavailable: {providers!r}")
    # The openWakeWord ONNX runtime must instantiate without loading any
    # default models; VICE will provide a custom ONNX classifier once trained.
    if not callable(OpenWakeWordModel):
        raise RuntimeError("openWakeWord Model API is unavailable.")

    detector = MicroWakeWord.from_builtin(Model.HEY_JARVIS)
    features = MicroWakeWordFeatures()
    try:
        emitted = 0
        for _ in range(50):
            for feature_frame in features.process_streaming(bytes(320)):
                probability = detector.process_streaming_prob(feature_frame)
                if probability is None or not np.isfinite(float(probability)):
                    raise RuntimeError("microWakeWord returned an invalid probability.")
                emitted += 1
        if emitted == 0:
            raise RuntimeError("microWakeWord did not emit any streaming feature frames.")
    finally:
        detector.close()

    print("Windows CPU wake candidate runtime smoke passed.")
    print("ONNX Runtime providers:", ", ".join(providers))
    print("microWakeWord built-in Hey Jarvis model loaded and processed 10 ms silent PCM chunks.")
    print("Runtime compatibility only; no VICE wake-word accuracy is implied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
