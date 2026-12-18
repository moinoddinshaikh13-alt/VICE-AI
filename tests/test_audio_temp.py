import os
import tempfile
import time
import unittest
from pathlib import Path

from vice.audio_temp import cleanup_stale_audio_files


class StaleAudioCleanupTests(unittest.TestCase):
    def test_cleanup_removes_only_old_prefixed_regular_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now = time.time()
            stale = root / "vice-tts-stale.wav"
            fresh = root / "vice-tts-fresh.wav"
            unrelated = root / "recording.wav"
            matching_directory = root / "vice-tts-folder.wav"

            stale.write_bytes(b"stale")
            fresh.write_bytes(b"fresh")
            unrelated.write_bytes(b"unrelated")
            matching_directory.mkdir()
            os.utime(stale, (now - 48 * 60 * 60, now - 48 * 60 * 60))

            removed = cleanup_stale_audio_files(
                root, prefix="vice-tts-", max_age_seconds=24 * 60 * 60, now=now
            )

            self.assertEqual(removed, 1)
            self.assertFalse(stale.exists())
            self.assertTrue(fresh.is_file())
            self.assertTrue(unrelated.is_file())
            self.assertTrue(matching_directory.is_dir())

    def test_cleanup_rejects_unsafe_prefixes_and_missing_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "vice-tts-stale.wav").write_bytes(b"stale")
            for prefix in ("", "../vice-", "vice-*"):
                self.assertEqual(
                    cleanup_stale_audio_files(root, prefix=prefix, now=time.time()),
                    0,
                )
            self.assertEqual(
                cleanup_stale_audio_files(root / "missing", prefix="vice-tts-"),
                0,
            )
            self.assertTrue((root / "vice-tts-stale.wav").exists())


if __name__ == "__main__":
    unittest.main()
