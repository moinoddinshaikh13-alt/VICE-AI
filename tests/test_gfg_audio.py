import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vice import gfg_audio


class LoopbackAudioTests(unittest.TestCase):
    def test_chunk_timestamps_follow_sample_offsets_not_processing_time(self):
        from datetime import datetime, timedelta, timezone
        origin = datetime(2026, 12, 15, 12, 30, tzinfo=timezone.utc)
        start, end = gfg_audio._chunk_time_range(origin, 160000, 160000)
        self.assertEqual(start, origin + timedelta(seconds=10))
        self.assertEqual(end, origin + timedelta(seconds=20))
    def test_capture_requires_both_provider_permission_and_user_opt_in(self):
        with patch.object(gfg_audio.os, "name", "nt"):
            with self.assertRaisesRegex(gfg_audio.LoopbackUnavailable, "both required"):
                gfg_audio.LoopbackAudioCapture(
                    class_audio_permitted=True, user_opted_in=False
                )
            with self.assertRaisesRegex(gfg_audio.LoopbackUnavailable, "both required"):
                gfg_audio.LoopbackAudioCapture(
                    class_audio_permitted=False, user_opted_in=True
                )

    def test_capture_is_windows_only(self):
        with patch.object(gfg_audio.os, "name", "posix"):
            with self.assertRaisesRegex(gfg_audio.LoopbackUnavailable, "only on Windows"):
                gfg_audio.LoopbackAudioCapture(
                    class_audio_permitted=True, user_opted_in=True
                )

    def test_stereo_conversion_produces_16khz_mono(self):
        import numpy as np
        stereo = np.column_stack((
            np.ones(48000, dtype=np.float32) * 0.25,
            np.ones(48000, dtype=np.float32) * -0.25,
        ))
        result = gfg_audio._stereo_to_mono_16khz(stereo, source_rate=48000)
        self.assertEqual(result.dtype, np.float32)
        self.assertEqual(result.shape, (16000,))
        self.assertTrue(np.allclose(result, 0.0))

    def test_loopback_resolver_uses_exact_speaker_id_and_checks_loopback_flag(self):
        speaker = SimpleNamespace(id="render-42", name="Speakers", channels=2)
        microphone = SimpleNamespace(isloopback=True)
        soundcard = SimpleNamespace(
            all_speakers=lambda: [speaker],
            get_microphone=lambda identity, include_loopback=False: (
                microphone if identity == "render-42" and include_loopback else None
            ),
        )
        selected, resolved = gfg_audio._resolve_loopback_microphone(
            soundcard, "render-42"
        )
        self.assertIs(selected, speaker)
        self.assertIs(resolved, microphone)

    def test_loopback_resolver_refuses_ambiguous_or_non_loopback_device(self):
        speaker = SimpleNamespace(id="render-42", name="Speakers", channels=2)
        soundcard = SimpleNamespace(
            all_speakers=lambda: [speaker, speaker],
            get_microphone=lambda *_args, **_kwargs: SimpleNamespace(isloopback=False),
        )
        with self.assertRaisesRegex(gfg_audio.LoopbackUnavailable, "matched 2"):
            gfg_audio._resolve_loopback_microphone(soundcard, "render-42")
        soundcard.all_speakers = lambda: [speaker]
        with self.assertRaisesRegex(gfg_audio.LoopbackUnavailable, "did not return a loopback"):
            gfg_audio._resolve_loopback_microphone(soundcard, "render-42")


if __name__ == "__main__":
    unittest.main()
