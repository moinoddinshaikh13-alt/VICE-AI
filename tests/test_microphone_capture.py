import threading
import unittest

from vice.microphone_capture import MicrophoneCaptureCoordinator


class MicrophoneCaptureCoordinatorTests(unittest.TestCase):
    def test_only_one_capture_owner_can_hold_the_microphone(self):
        coordinator = MicrophoneCaptureCoordinator()
        self.assertTrue(coordinator.acquire("wake-word", timeout_seconds=0.1))
        self.assertEqual(coordinator.owner, "wake-word")
        self.assertFalse(coordinator.acquire("chat-dictation", timeout_seconds=0.05))
        coordinator.release("wake-word")
        self.assertTrue(coordinator.acquire("chat-dictation", timeout_seconds=0.1))
        self.assertEqual(coordinator.owner, "chat-dictation")
        coordinator.release("chat-dictation")
        self.assertIsNone(coordinator.owner)

    def test_waiting_capture_can_be_cancelled_without_taking_the_lock(self):
        coordinator = MicrophoneCaptureCoordinator()
        self.assertTrue(coordinator.acquire("voice", timeout_seconds=0.1))
        cancelled = threading.Event()
        cancelled.set()
        self.assertFalse(
            coordinator.acquire(
                "chat-dictation", cancel_event=cancelled, timeout_seconds=0.2
            )
        )
        self.assertEqual(coordinator.owner, "voice")
        coordinator.release("voice")

    def test_only_the_current_owner_can_release_the_microphone(self):
        coordinator = MicrophoneCaptureCoordinator()
        self.assertTrue(coordinator.acquire("wake-word", timeout_seconds=0.1))
        with self.assertRaisesRegex(RuntimeError, "not 'chat-dictation'"):
            coordinator.release("chat-dictation")
        self.assertEqual(coordinator.owner, "wake-word")
        coordinator.release("wake-word")


if __name__ == "__main__":
    unittest.main()
