from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RuntimeContextIntegrationContractTests(unittest.TestCase):
    def test_chat_and_voice_snapshot_facts_on_ui_thread_before_worker_start(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn('def _runtime_capability_facts(self, output_surface="chat"):', source)
        self.assertIn('runtime_facts = self._runtime_capability_facts("voice")', source)
        self.assertIn('runtime_facts = self._runtime_capability_facts("chat")', source)
        self.assertEqual(source.count("runtime_facts=runtime_facts"), 2)
        self.assertIn("self._runtime_worker_status(\"browser_worker\")", source)
        self.assertIn("self._runtime_worker_status(\"document_worker\")", source)
        self.assertIn('self.live_mode_chk = QCheckBox("Continue conversation after one wake word")', source)
        self.assertIn("self.live_mode_chk.toggled.connect(self._on_live_mode_toggled)", source)
        self.assertIn('save_config_updates({"live_mode_enabled": enabled})', source)
        self.assertIn("Live conversation setting:", source)

    def test_supplied_ui_runtime_facts_include_live_wake_listener_health(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        voice_source = (ROOT / "vice/supplied_ui/voice_engine.py").read_text(encoding="utf-8")
        self.assertIn("build_runtime_capability_context(", source)
        self.assertIn('getattr(wake_worker, "listener_status", {})', source)
        self.assertIn('wake_listener_listening=bool(wake_status.get("listening"))', source)
        self.assertIn("push_to_talk_starting=push_to_talk_starting", source)
        self.assertIn("supplied_ui=True", source)
        self.assertIn("def listener_status(self):", voice_source)
        self.assertIn("status = listener.status", voice_source)

    def test_runtime_facts_are_optional_for_legacy_backend_callers(self):
        source = (ROOT / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        self.assertIn("runtime_facts=None,", source)
        self.assertIn('if runtime_facts:\n                response_args["runtime_facts"] = runtime_facts', source)
        self.assertIn("self._system_prompt(runtime_facts=runtime_facts)", source)


if __name__ == "__main__":
    unittest.main()
