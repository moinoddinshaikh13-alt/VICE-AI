from pathlib import Path
from pathlib import Path
import unittest

from vice.capabilities import (
    CAPABILITY_REGISTRY,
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
            "Can you control my PC?",
            "Can you manage my files?",
            "Can you take a screenshot?",
            "Can you read PDF documents?",
            "Can you browse the internet?",
            "Kya tum files open kar sakte ho?",
            "Kya aap mera computer control kar sakte ho?",
        ):
            with self.subTest(question=question):
                answer = resolve_capability_query(question, context)
                self.assertIsNotNone(answer)
                self.assertNotIn("RUNTIME CAPABILITY FACTS", answer)
                self.assertLess(len(answer), 1800)

    def test_pyside6_capability_context_describes_real_voice_and_browser_workspaces(self):
        context = build_runtime_capability_context({}, desktop_ui=True, supplied_ui=True)
        self.assertIn("opt-in wake-word enable/disable", context)
        self.assertIn("push-to-talk controls", context)
        self.assertIn("dedicated isolated Browser Automation workspace", context)
        self.assertIn("approval-gated interactions", context)
        self.assertNotIn("controls are not yet migrated", context)
        self.assertNotIn("General-purpose interactive browsing", context)

    def test_legacy_capability_context_retains_browser_workflow_description(self):
        context = build_runtime_capability_context({})
        self.assertIn("isolated browser workflow", context)


    def test_unsupplied_microphone_state_is_reported_as_unknown(self):
        context = build_runtime_capability_context({}, desktop_ui=True)
        self.assertIn("wake-word state is UNKNOWN", context)
        self.assertIn("Microphone capture state was not supplied", context)
        self.assertNotIn("wake-word state is OFF", context)
        self.assertNotIn("microphone is used only while the user activates push-to-talk", context)

    def test_explicitly_disabled_wake_word_does_not_claim_microphone_is_never_used(self):
        context = build_runtime_capability_context({}, wake_enabled=False)
        self.assertIn("wake-word state is OFF", context)
        self.assertIn("may still occur when the user activates push-to-talk", context)

    def test_action_requests_are_not_swallowed_as_capability_questions(self):
        for request in ("Create a folder on my Desktop", "open apps", "set volume to 50"):
            with self.subTest(request=request):
                self.assertIsNone(resolve_capability_query(request, "facts"))


    def test_capability_question_phrasing_covers_common_english_and_hinglish_variants(self):
        context = build_runtime_capability_context({})
        for question in (
            "Can you manage my folders?",
            "Can you read my documents?",
            "Can you search the web?",
            "Can you open websites?",
            "Can you adjust brightness?",
            "Could you launch Windows applications?",
            "Kya tum mere apps open kar sakte ho?",
            "Kya aap meri files manage kar sakte ho?",
            "What can VICE help me with?",
            "Does VICE support offline voice commands?",
            "Is VICE capable of reading PDF files?",
            "What features are available in VICE?",
            "Kya VICE mere laptop ko control kar sakta hai?",
            "Kya VICE reminders set kar sakta hai?",
        ):
            with self.subTest(question=question):
                answer = resolve_capability_query(question, context)
                self.assertIsNotNone(answer)
                self.assertNotIn("RUNTIME CAPABILITY FACTS", answer)
                self.assertLess(len(answer), 1800)

    def test_chat_surface_does_not_deny_workspace_capabilities(self):
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        self.assertIn("A capability available in a named VICE workspace remains supported", source)
        self.assertIn("direct the user to that workspace instead of denying the capability", source)

    def test_chat_surface_does_not_deny_workspace_capabilities(self):
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        self.assertIn("A capability available in a named VICE workspace remains supported", source)
        self.assertIn("direct the user to that workspace instead of denying the capability", source)

    def test_general_questions_are_not_misclassified_as_capability_questions(self):
        for question in (
            "Can you tell me a story?",
            "Could you explain recursion?",
            "Can you help me with my homework?",
            "Can you recommend a good movie?",
            "Can you solve this equation?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(resolve_capability_query(question, "facts"))


    def test_specific_capability_question_returns_only_relevant_runtime_facts(self):
        context = build_runtime_capability_context(
            {"search_roots": ["C:/Users/Test/Documents"]},
            wake_enabled=True, wake_listener_alive=True, wake_listener_listening=True,
            desktop_ui=True, supplied_ui=True,
        )
        answer = resolve_capability_query("Can you access my files?", context)
        self.assertIn("configured roots", answer)
        self.assertIn("C:/Users/Test/Documents", answer)
        self.assertNotIn("Microphone input:", answer)
        self.assertNotIn("Browser:", answer)

    def test_microphone_question_is_scoped_to_live_capture_state(self):
        context = build_runtime_capability_context(
            {}, wake_enabled=True, wake_listener_alive=True, wake_listener_listening=True,
            supplied_ui=True,
        )
        answer = resolve_capability_query("Are you listening?", context)
        self.assertIn("Microphone input:", answer)
        self.assertIn("actively capturing", answer)
        self.assertNotIn("File access:", answer)
        self.assertNotIn("Applications:", answer)

    def test_external_phone_and_account_access_is_not_invented(self):
        context = build_runtime_capability_context({})
        answer = resolve_capability_query("Can you access my phone notifications and contacts?", context)
        self.assertIn("connected phone or external-account integration", answer)
        self.assertIn("do not claim access", answer.casefold())

    def test_model_identity_question_reports_configured_routing_not_loaded_state(self):
        context = build_runtime_capability_context({
            "model": "base-local", "fast_model": "fast-local", "reasoning_model": "reason-local"
        })
        answer = resolve_capability_query("Which model are you using?", context)
        self.assertIn("configured model base-local", answer)
        self.assertIn("Quick uses configured fast model fast-local", answer)
        self.assertIn("Think uses configured reasoning model reason-local", answer)
        self.assertIn("does not load or download models", answer)

    def test_capability_context_separates_support_readiness_permission_and_completion(self):
        context = build_runtime_capability_context({})
        self.assertIn("product support, current-interface exposure", context)
        self.assertIn("service connectivity/readiness, policy permission", context)
        self.assertIn("verified completion are separate states", context)
        self.assertNotIn("file-modifying actions require explicit approval", context)
        self.assertIn("routine bounded local changes do not receive redundant confirmation", context)

    def test_general_capability_answer_is_concise_and_does_not_dump_runtime_diagnostics(self):
        context = build_runtime_capability_context({})
        answer = resolve_capability_query("What can you do?", context)
        self.assertIn("installed Windows apps", answer)
        self.assertIn("bounded file work", answer)
        self.assertIn("Sensitive, destructive", answer)
        self.assertNotIn("RUNTIME CAPABILITY FACTS", answer)
        self.assertLess(len(answer), 1600)


    def test_runtime_context_includes_structured_requirements_without_claiming_readiness(self):
        context = build_runtime_capability_context({"search_roots": []}, supplied_ui=True)
        self.assertIn("STRUCTURED CAPABILITY REQUIREMENTS", context)
        self.assertIn("implementation=implemented", context)
        self.assertIn("permission=risk_based_action_policy", context)
        self.assertIn("verification=new_or_matching_window_identity", context)
        self.assertIn("requirements are not live health or authorization", context)

    def test_registry_summaries_are_shared_with_the_runtime_capability_context(self):
        context = build_runtime_capability_context({})
        self.assertTrue(CAPABILITY_REGISTRY)
        for item in CAPABILITY_REGISTRY.values():
            self.assertIn(item["summary"], context)

    def test_registry_task_operations_match_the_validated_task_planner_allowlist(self):
        from vice.task_planner import SUPPORTED
        for capability, item in CAPABILITY_REGISTRY.items():
            with self.subTest(capability=capability):
                self.assertTrue(isinstance(item["interfaces"], tuple))
                self.assertTrue(isinstance(item["task_operations"], tuple))
                for operation in item["task_operations"]:
                    self.assertIn(operation, SUPPORTED)


    def test_wireless_capability_summary_distinguishes_read_and_mutation_scope(self):
        context = build_runtime_capability_context({})
        self.assertIn("read-only Wi-Fi/Bluetooth inventory", context)
        self.assertIn("Wireless state changes require approval", context)
        self.assertIn("Bluetooth", context)
        self.assertIn("pairing/radio toggles are unsupported", context)
        answer = resolve_capability_query("Can you control Wi-Fi and Bluetooth devices?", context)
        self.assertIsNotNone(answer)
        self.assertIn("Wi-Fi", answer)
        self.assertIn("Bluetooth", answer)


if __name__ == "__main__":
    unittest.main()
