import unittest

from vice.capabilities import (
    build_runtime_capability_context,
    resolve_capability_query,
)


class RuntimeCapabilityTests(unittest.TestCase):
    def test_microphone_state_never_claims_no_microphone_when_capture_is_active(self):
        context = build_runtime_capability_context(
            {"search_roots": ["C:/Users/Test/Documents"]},
            wake_enabled=True,
            wake_listener_alive=True,
            wake_listener_listening=True,
        )
        self.assertIn("wake-word state is ON", context)
        self.assertIn("microphone stream is open", context)
        self.assertIn("Wake-word listener is actively capturing", context)
        self.assertNotIn("microphone is used only while the user activates push-to-talk", context)
        self.assertNotIn("Microphone input: VICE does not use a microphone", context)

    def test_stopping_wakeword_reports_microphone_release_in_progress(self):
        context = build_runtime_capability_context(
            {}, wake_enabled=False, wake_listener_alive=True,
            wake_listener_listening=True, wake_word_stopping=True,
        )
        self.assertIn("Wake-word listening is stopping", context)
        self.assertIn("releases the device", context)

    def test_enabled_but_unconfirmed_listener_is_not_reported_as_active(self):
        context = build_runtime_capability_context(
            {}, wake_enabled=True, wake_listener_alive=True,
            wake_listener_listening=False,
        )
        self.assertIn("active capture stream is not currently confirmed", context)

    def test_push_to_talk_startup_is_not_reported_as_confirmed_capture(self):
        context = build_runtime_capability_context(
            {}, push_to_talk_starting=True
        )
        self.assertIn("microphone stream is opening", context)
        self.assertIn("audio frames are not yet confirmed", context)
        self.assertNotIn("audio frames are arriving", context)

    def test_emergency_stop_reports_capture_shutdown_not_active_listening(self):
        context = build_runtime_capability_context(
            {}, push_to_talk_active=True, emergency_stopped=True
        )
        self.assertIn("requested microphone capture shutdown", context)
        self.assertIn("discard any late speech result", context)

    def test_file_access_is_described_as_bounded(self):
        context = build_runtime_capability_context(
            {"search_roots": ["C:/Users/Test/Documents"]},
        )
        self.assertIn("not unrestricted access", context)
        self.assertIn("C:/Users/Test/Documents", context)
        self.assertIn("actual Windows Desktop known-folder", context)

    def test_reminder_background_limit_is_explicit(self):
        context = build_runtime_capability_context(
            {"workflow_scheduler_background_enabled": False},
        )
        self.assertIn(
            "ordinary reminders are checked while the foreground vice application is running",
            context.casefold(),
        )
        self.assertIn("background workflow worker is disabled", context)
        self.assertNotIn("GFG", context)

    def test_capability_questions_are_answered_deterministically(self):
        context = build_runtime_capability_context({})
        for question in (
            "What can you do?",
            "Do you use the microphone?",
            "Are you using my mic?",
            "Do you have access to my files?",
            "Do you have access to any system files?",
            "Can you access system files?",
            "Are you listening?",
            "What features do you have?",
            "How can you help me?",
            "Tum kya kar sakte ho?",
            "Aap kya kar sakte ho?",
            "Mic use kar rahe ho?",
            "Mere files access kar sakte ho?",
            "Can you open apps?",
            "Can you set a reminder?",
            "Can you see my screen?",
            "Do you listen to me?",
            "Are you able to control volume?",
            "Kya tum files open kar sakte ho?",
        ):
            with self.subTest(question=question):
                answer = resolve_capability_query(question, context)
                self.assertIsNotNone(answer)
                self.assertIn("RUNTIME CAPABILITY FACTS", answer)

    def test_pyside6_capability_context_does_not_claim_full_browser_workflow(self):
        context = build_runtime_capability_context({}, desktop_ui=True)
        self.assertIn("open validated URLs", context)
        self.assertNotIn("GFG", context)
        self.assertIn("General-purpose interactive browsing", context)
        self.assertNotIn("isolated browser workflow", context)

    def test_legacy_capability_context_retains_browser_workflow_description(self):
        context = build_runtime_capability_context({})
        self.assertIn("isolated browser workflow", context)

    def test_removed_gfg_settings_do_not_reintroduce_gfg_capabilities(self):
        context = build_runtime_capability_context({
            "gfg_auto_join_enabled": True,
            "gfg_class_audio_permitted": True,
            "gfg_class_audio_opted_in": True,
            "workflow_scheduler_background_enabled": False,
        })
        self.assertNotIn("GFG", context)
        self.assertNotIn("lecture", context.casefold())

    def test_action_requests_are_not_swallowed_as_capability_questions(self):
        for request in ("Create a folder on my Desktop", "open apps", "set volume to 50"):
            with self.subTest(request=request):
                self.assertIsNone(resolve_capability_query(request, "facts"))


if __name__ == "__main__":
    unittest.main()
