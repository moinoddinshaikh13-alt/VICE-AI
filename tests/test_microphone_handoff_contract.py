from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MicrophoneHandoffContractTests(unittest.TestCase):
    def test_all_capture_entry_points_use_one_exclusive_coordinator(self):
        voice = (ROOT / "vice/voice.py").read_text(encoding="utf-8")
        wake = (ROOT / "vice/wakeword.py").read_text(encoding="utf-8")
        window = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        coordinator = (ROOT / "vice/microphone_capture.py").read_text(encoding="utf-8")

        self.assertIn('acquire_microphone_capture(\n            "speech-capture"', voice)
        self.assertIn('acquire_microphone_capture(\n                    "wake-word"', wake)
        self.assertIn('self._request_microphone_handoff("voice")', window)
        self.assertIn('self._request_microphone_handoff("chat")', window)
        self.assertIn('self._request_microphone_handoff("wake")', window)
        self.assertIn("self._cancel_microphone_handoff()", window)
        self.assertIn("threading.Lock()", coordinator)
        self.assertIn("cancel_event", coordinator)
        self.assertIn("release_microphone_capture", voice)
        self.assertIn("release_microphone_capture", wake)


if __name__ == "__main__":
    unittest.main()
