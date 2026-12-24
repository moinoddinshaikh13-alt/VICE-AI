import unittest
from types import SimpleNamespace

from vice.ai import conversation_system_prompt
from vice.conversation_context import build_conversation_context
from vice.task_planner import (
    looks_like_action_request,
    normalize_action_verb,
    resolve_action_reference,
)


class _SummaryClient:
    def __init__(self, summary):
        self.summary = summary
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        return {"summary": self.summary}


class ContextMemoryReferenceTests(unittest.TestCase):
    def _search_state(self):
        return {
            "last_search_results": [
                {"path": r"C:\Users\Test\Documents\first.pdf", "name": "first.pdf", "verified": True},
                {"path": r"C:\Users\Test\Documents\second.pdf", "name": "second.pdf", "verified": True},
            ],
            "last_file": None,
        }

    def test_numbered_file_reference_resolves_only_to_verified_search_results(self):
        state = self._search_state()
        self.assertEqual(
            resolve_action_reference("read the second one", action_state=state),
            (r"read C:\Users\Test\Documents\second.pdf", True),
        )
        pending = dict(state)
        pending["pending_question"] = {"kind": "action_reference", "request": "read it"}
        self.assertEqual(
            resolve_action_reference("second one", action_state=pending),
            (r"read C:\Users\Test\Documents\second.pdf", True),
        )
        state["last_search_results"][1]["verified"] = False
        self.assertEqual(
            resolve_action_reference("read the second one", action_state=state),
            ("read the second one", False),
        )

    def test_other_file_requires_a_previously_selected_result_and_two_candidates(self):
        state = self._search_state()
        self.assertEqual(
            resolve_action_reference("read the other file", action_state=state),
            ("read the other file", False),
        )
        state["last_file"] = state["last_search_results"][1]
        self.assertEqual(
            resolve_action_reference("read the other file", action_state=state),
            (r"read C:\Users\Test\Documents\first.pdf", True),
        )
        state["last_search_results"].append({
            "path": r"C:\Users\Test\Documents\third.pdf",
            "name": "third.pdf",
            "verified": True,
        })
        self.assertEqual(
            resolve_action_reference("read the other file", action_state=state),
            ("read the other file", False),
        )

    def test_duplicate_file_names_require_a_distinguishing_choice(self):
        state = {
            "pending_question": {"kind": "action_reference", "request": "read it"},
            "last_search_results": [
                {"path": r"C:\Users\Test\One\resume.pdf", "name": "resume.pdf", "verified": True},
                {"path": r"C:\Users\Test\Two\resume.pdf", "name": "resume.pdf", "verified": True},
            ],
        }
        self.assertEqual(
            resolve_action_reference("resume.pdf", action_state=state),
            ("resume.pdf", False),
        )

    def test_previous_app_reference_uses_only_verified_conversation_state(self):
        state = {
            "previous_app": {
                "name": "Notepad",
                "title": "Untitled - Notepad",
                "pid": 111,
                "hwnd": 222,
                "executable": r"C:\Windows\System32\notepad.exe",
                "verified": True,
            }
        }
        self.assertEqual(
            resolve_action_reference("switch to previous app", action_state=state),
            ("activate Untitled - Notepad", True),
        )
        normalized = normalize_action_verb("go back to previous app")
        self.assertEqual(normalized, "activate previous app")
        self.assertTrue(looks_like_action_request("go back to previous app"))
        self.assertEqual(
            resolve_action_reference(normalized, action_state=state),
            ("activate Untitled - Notepad", True),
        )
        self.assertEqual(
            resolve_action_reference("switch to previous app", action_state={}),
            ("switch to previous app", False),
        )

    def test_explicit_retry_is_a_fresh_targeted_request_not_blind_replay(self):
        self.assertEqual(normalize_action_verb("Retry closing WhatsApp"), "close WhatsApp")
        self.assertEqual(normalize_action_verb("Retry closing it"), "close it")
        self.assertTrue(looks_like_action_request("Retry closing WhatsApp"))
        self.assertFalse(looks_like_action_request("retry the last action"))
        self.assertFalse(looks_like_action_request("do the same thing there"))
        state = {
            "last_plan": [
                {"operation": "window_action", "target": "WhatsApp", "status": "completed"}
            ]
        }
        self.assertEqual(
            resolve_action_reference("do that again", action_state=state),
            ("do that again", False),
        )

    def test_verified_app_launch_shifts_previous_reference_and_activation_swaps_it(self):
        from vice.supplied_ui.vice_backend import WindowsActionBroker

        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        old_app = {
            "name": "Notepad", "title": "Untitled - Notepad",
            "pid": 111, "hwnd": 222,
            "executable": r"C:\Windows\System32\notepad.exe", "verified": True,
        }
        older_app = {
            "name": "Calculator", "title": "Calculator",
            "pid": 333, "hwnd": 444,
            "executable": r"C:\Windows\System32\calc.exe", "verified": True,
        }
        state = {"last_app": old_app, "previous_app": older_app}
        saved = {}
        broker._load_action_state = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: (saved.update(updates) or True)

        launch = SimpleNamespace(
            target="Google Chrome",
            parameters=(r"C:\Program Files\Google\Chrome\Application\chrome.exe",),
        )
        broker._persist_verified_action_result(
            "7", "open_app", launch,
            "Application window detected: Google Chrome (PID 555, HWND 666)",
        )
        self.assertEqual(saved["previous_app"], old_app)
        self.assertEqual(saved["last_app"]["name"], "Google Chrome")
        self.assertEqual(saved["last_app"]["pid"], 555)

        state = {"last_app": saved["last_app"], "previous_app": saved["previous_app"]}
        saved.clear()
        activate = SimpleNamespace(
            target="Untitled - Notepad",
            parameters=("activate", "Untitled - Notepad", 777, 888),
        )
        broker._persist_verified_action_result("7", "window_action", activate, "Window activated.")
        self.assertEqual(saved["last_app"]["name"], "Notepad")
        self.assertEqual(saved["last_app"]["hwnd"], 777)
        self.assertEqual(saved["last_app"]["pid"], 888)
        self.assertEqual(saved["previous_app"]["name"], "Google Chrome")

    def test_previous_app_activation_refreshes_executable_and_package_identity(self):
        from vice.supplied_ui.vice_backend import WindowsActionBroker

        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        previous = {
            "name": "WhatsApp", "title": "WhatsApp",
            "pid": 100, "hwnd": 200,
            "process_path": r"C:\\Old\\WhatsApp.exe",
            "app_user_model_id": "Vendor.WhatsApp!App",
            "verified": True,
        }
        current = {
            "name": "Notepad", "title": "Untitled - Notepad",
            "pid": 300, "hwnd": 400, "verified": True,
        }
        broker._load_action_state = lambda _conversation_id: {
            "last_app": current, "previous_app": previous,
        }
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = SimpleNamespace(
            target="WhatsApp",
            parameters=(
                "activate", "WhatsApp", "201", "101",
                r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
                "Vendor.WhatsApp!App",
            ),
        )
        broker._persist_verified_action_result("7", "window_action", proposal, "Window activated.")
        self.assertEqual(saved["last_app"]["hwnd"], 201)
        self.assertEqual(saved["last_app"]["pid"], 101)
        self.assertEqual(
            saved["last_app"]["process_path"],
            r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
        )
        self.assertEqual(saved["last_app"]["app_user_model_id"], "Vendor.WhatsApp!App")
        self.assertEqual(saved["previous_app"], current)

    def test_summary_prompt_requires_names_corrections_negation_and_open_questions(self):
        summary = (
            "The user corrected the target to Microsoft Edge, explicitly said not to close Chrome, "
            "chose Edge only, and left the question of which folder to search unresolved."
        )
        client = _SummaryClient(summary)
        history = [
            {"role": "user", "content": "No, I meant Microsoft Edge. Do not close Chrome. Use Edge only. Which folder should I search?"},
        ]
        for index in range(18):
            history.append({
                "role": "assistant" if index % 2 == 0 else "user",
                "content": f"Earlier discussion turn {index}.",
            })
        context = build_conversation_context(
            history, client=client, cache={}, conversation_id=88,
            max_messages=4, summary_threshold=2,
        )
        self.assertIn("Microsoft Edge", context[0]["content"])
        self.assertIn("not to close Chrome", context[0]["content"])
        self.assertIn("folder", context[0]["content"])
        prompt = client.calls[0][1]
        self.assertIn("named entities", prompt)
        self.assertIn("explicit negation and exclusions", prompt)
        self.assertIn("Never turn a negative instruction into its opposite", prompt)

    def test_saved_memory_is_historical_context_not_live_state_and_never_forced(self):
        prompt = conversation_system_prompt("Configured VICE system policy")
        self.assertIn("Saved user memory is historical user-provided context", prompt)
        self.assertIn("Current runtime facts and verified action results take precedence", prompt)
        self.assertIn("Use saved memory only when relevant", prompt)
        self.assertIn("Do not ask for details the conversation or runtime facts already provide", prompt)
        self.assertIn("If the user corrects you", prompt)


if __name__ == "__main__":
    unittest.main()
