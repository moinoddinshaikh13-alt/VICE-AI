from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RuntimeContextIntegrationContractTests(unittest.TestCase):
    def test_chat_and_voice_snapshot_facts_on_ui_thread_before_worker_start(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("def _runtime_capability_facts(self):", source)
        self.assertEqual(source.count("runtime_facts = self._runtime_capability_facts()"), 2)
        self.assertEqual(source.count("runtime_facts=runtime_facts"), 2)
        self.assertIn("self._runtime_worker_status(\"browser_worker\")", source)
        self.assertIn("self._runtime_worker_status(\"document_worker\")", source)
        self.assertIn("self._runtime_worker_status(\"gfg_worker\")", source)

    def test_runtime_facts_are_optional_for_legacy_backend_callers(self):
        source = (ROOT / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        self.assertIn("runtime_facts=None,", source)
        self.assertIn('if runtime_facts:\n                response_args["runtime_facts"] = runtime_facts', source)
        self.assertIn("self._system_prompt(runtime_facts=runtime_facts)", source)


if __name__ == "__main__":
    unittest.main()
