import unittest

from vice.voice_lifecycle import VoiceLifecycle


class VoiceLifecycleTests(unittest.TestCase):
    def test_normal_wake_listen_and_speech_transitions(self):
        state = VoiceLifecycle()
        self.assertTrue(state.transition("STARTING"))
        self.assertTrue(state.transition("READY"))
        self.assertTrue(state.transition("LISTENING"))
        self.assertTrue(state.transition("READY"))
        self.assertTrue(state.transition("SPEAKING"))
        self.assertTrue(state.transition("INTERRUPTED"))
        self.assertTrue(state.transition("READY"))
        self.assertEqual(state.state, "READY")

    def test_speech_output_can_start_when_wake_listener_is_off(self):
        state = VoiceLifecycle("OFF")
        self.assertTrue(state.transition("SPEAKING"))
        self.assertTrue(state.transition("READY"))
        self.assertEqual(state.state, "READY")

    def test_starting_capture_can_become_listening_after_stream_ready(self):
        state = VoiceLifecycle("STARTING")
        self.assertTrue(state.transition("LISTENING"))
        self.assertEqual(state.state, "LISTENING")

    def test_recovery_can_transition_from_starting_or_listening_through_interrupted(self):
        state = VoiceLifecycle("STARTING")
        self.assertTrue(state.transition("INTERRUPTED"))
        self.assertTrue(state.transition("LISTENING"))
        self.assertTrue(state.transition("INTERRUPTED"))
        self.assertTrue(state.transition("READY"))

    def test_invalid_transition_is_rejected_without_mutating_state(self):
        state = VoiceLifecycle("OFF")
        self.assertFalse(state.transition("LISTENING"))
        self.assertEqual(state.state, "OFF")
        self.assertFalse(state.transition("RUNNING"))
        self.assertEqual(state.state, "OFF")

    def test_error_can_recover_only_through_supported_transition(self):
        state = VoiceLifecycle("STARTING")
        self.assertTrue(state.transition("ERROR"))
        self.assertFalse(state.transition("LISTENING"))
        self.assertTrue(state.transition("STARTING"))
        self.assertTrue(state.transition("READY"))

    def test_unknown_initial_state_is_rejected(self):
        with self.assertRaises(ValueError):
            VoiceLifecycle("RUNNING")

    def test_transition_is_thread_safe(self):
        from concurrent.futures import ThreadPoolExecutor
        state = VoiceLifecycle("READY")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                state.transition, ["LISTENING", "SPEAKING"] * 4
            ))
        self.assertTrue(any(results))
        self.assertIn(state.state, {"LISTENING", "SPEAKING"})


if __name__ == "__main__":
    unittest.main()
