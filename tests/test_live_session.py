import unittest

from vice.live_session import BalancedLiveSession, classify_live_intent


class BalancedLiveIntentTests(unittest.TestCase):
    def test_explicit_vice_address_is_direct_request(self):
        result = classify_live_intent("Hey VICE, open Notepad")
        self.assertEqual(result.kind, "DIRECT_REQUEST")
        self.assertEqual(result.text, "open Notepad")

    def test_clear_question_and_imperative_are_direct_requests(self):
        self.assertEqual(classify_live_intent("What is the weather?").kind, "DIRECT_REQUEST")
        self.assertEqual(classify_live_intent("Please open Settings").kind, "DIRECT_REQUEST")

    def test_substantive_statements_are_conversation_in_an_active_session(self):
        self.assertEqual(classify_live_intent("I think we should leave now").kind, "CONVERSATION")
        self.assertEqual(classify_live_intent("They are opening the shop").kind, "CONVERSATION")
        self.assertEqual(classify_live_intent("I'm exhausted today").kind, "CONVERSATION")

    def test_follow_up_requires_active_context(self):
        self.assertEqual(classify_live_intent("close it", has_context=False).kind, "BACKGROUND")
        self.assertEqual(classify_live_intent("close it", has_context=True).kind, "FOLLOW_UP")

    def test_short_social_turns_are_conversation_in_active_session(self):
        for phrase in ("hi", "hello", "thanks", "thank you", "okay", "wow", "sure"):
            with self.subTest(phrase=phrase):
                self.assertEqual(classify_live_intent(phrase).kind, "CONVERSATION")

    def test_yes_no_are_contextual_followups_when_context_exists(self):
        for phrase in ("yes", "no"):
            with self.subTest(phrase=phrase):
                self.assertEqual(classify_live_intent(phrase, has_context=True).kind, "FOLLOW_UP")
                self.assertEqual(classify_live_intent(phrase).kind, "CONVERSATION")

    def test_uncertain_wake_phrase_does_not_create_request(self):
        self.assertEqual(classify_live_intent("Hey VICE").kind, "UNCERTAIN")
        self.assertEqual(classify_live_intent("").kind, "UNCERTAIN")

    def test_explicit_sleep_phrases_close_session(self):
        for phrase in ("go to sleep", "stop listening", "end live mode"):
            with self.subTest(phrase=phrase):
                self.assertEqual(classify_live_intent(phrase).kind, "SLEEP")


class BalancedLiveSessionTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.session = BalancedLiveSession(
            idle_timeout_seconds=25, clock=lambda: self.now
        )

    def activate_and_listen(self):
        generation = self.session.activate()
        self.assertTrue(self.session.listening(generation))
        return generation

    def test_multi_turn_session_preserves_context(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        first = self.session.classify(generation, "open Notepad")
        self.assertEqual(first.kind, "DIRECT_REQUEST")
        self.assertTrue(self.session.begin_response(generation, first))
        self.assertTrue(self.session.speaking(generation))
        self.assertTrue(self.session.listening(generation))
        self.assertTrue(self.session.begin_transcription(generation))
        follow_up = self.session.classify(generation, "close it")
        self.assertEqual(follow_up.kind, "FOLLOW_UP")
        self.assertTrue(self.session.begin_response(generation, follow_up))

    def test_short_noise_does_not_enter_response_state(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "um")
        self.assertEqual(intent.kind, "BACKGROUND")
        self.assertEqual(self.session.state, "LISTENING")
        self.assertFalse(self.session.begin_response(generation, intent))

    def test_conversational_statement_enters_response_state(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "I'm exhausted today")
        self.assertEqual(intent.kind, "CONVERSATION")
        self.assertTrue(self.session.begin_response(generation, intent))
        self.assertEqual(self.session.state, "THINKING")

    def test_stale_generation_cannot_dispatch_or_update_state(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "open Notepad")
        self.assertTrue(self.session.begin_response(generation, intent))
        new_generation = self.session.interrupt(generation)
        self.assertIsNotNone(new_generation)
        self.assertGreater(new_generation, generation)
        self.assertFalse(self.session.is_current(generation))
        self.assertFalse(self.session.speaking(generation))
        self.assertTrue(self.session.listening(new_generation))

    def test_barge_in_invalidates_previous_turn(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "tell me a story")
        self.assertTrue(self.session.begin_response(generation, intent))
        self.assertTrue(self.session.speaking(generation))
        next_generation = self.session.interrupt(generation)
        self.assertEqual(self.session.state, "INTERRUPTED")
        self.assertFalse(self.session.is_current(generation))
        self.assertTrue(self.session.listening(next_generation))

    def test_idle_timeout_is_bounded_and_activity_resets_deadline(self):
        generation = self.activate_and_listen()
        self.now += 24
        self.assertFalse(self.session.idle_expired(generation))
        self.assertTrue(self.session.touch(generation))
        self.now += 24
        self.assertFalse(self.session.idle_expired(generation))
        self.now += 1
        self.assertTrue(self.session.idle_expired(generation))

    def test_sleep_and_standby_clear_context_and_cancel_session(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "open Notepad")
        self.assertTrue(self.session.begin_response(generation, intent))
        self.assertTrue(self.session.sleep(generation))
        self.assertEqual(self.session.state, "SLEEPING")
        self.assertFalse(self.session.is_current(generation))
        self.assertTrue(self.session.standby())
        self.assertFalse(self.session.has_context)
        self.assertEqual(self.session.state, "STANDBY")

    def test_invalid_transition_and_timeout_are_rejected(self):
        self.assertFalse(self.session.transition("SPEAKING"))
        with self.assertRaises(ValueError):
            BalancedLiveSession(idle_timeout_seconds=2)

    def test_failure_invalidates_current_turn(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.fail(generation))
        self.assertEqual(self.session.state, "ERROR")
        self.assertFalse(self.session.is_current(generation))
        self.assertTrue(self.session.standby())



    def test_five_consecutive_turns_work_without_reactivation(self):
        generation = self.activate_and_listen()
        requests = [
            "open Notepad",
            "write a short note",
            "save it",
            "what did I ask you to save?",
            "close Notepad",
        ]
        for index, request in enumerate(requests):
            with self.subTest(turn=index + 1):
                self.assertTrue(self.session.begin_transcription(generation))
                intent = self.session.classify(generation, request)
                self.assertIn(intent.kind, {"DIRECT_REQUEST", "FOLLOW_UP"})
                self.assertTrue(self.session.begin_response(generation, intent))
                self.assertTrue(self.session.speaking(generation))
                self.assertTrue(self.session.listening(generation))
        self.assertEqual(self.session.generation, generation)
        self.assertTrue(self.session.has_context)
        self.assertEqual(self.session.state, "LISTENING")


    def test_interruption_invalidates_old_callbacks_and_keeps_session_context(self):
        generation = self.activate_and_listen()
        self.assertTrue(self.session.begin_transcription(generation))
        intent = self.session.classify(generation, "tell me a story")
        self.assertTrue(self.session.begin_response(generation, intent))
        self.assertTrue(self.session.speaking(generation))

        next_generation = self.session.interrupt(generation)

        self.assertIsNotNone(next_generation)
        self.assertTrue(self.session.has_context)
        self.assertFalse(self.session.is_current(generation))
        self.assertFalse(self.session.touch(generation))
        self.assertFalse(self.session.begin_transcription(generation))
        self.assertTrue(self.session.listening(next_generation))
        self.assertTrue(self.session.begin_transcription(next_generation))


if __name__ == "__main__":
    unittest.main()
