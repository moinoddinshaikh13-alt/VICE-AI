import unittest
from pathlib import Path

from vice.model_router import (
    is_complex_request, response_mode_for_think_toggle,
    select_model_for_request, should_use_think,
)


class FakeClient:
    def __init__(self, installed):
        self.model = "fast:1b"
        self.installed = set(installed)
        self.list_calls = 0

    def available_models(self):
        self.list_calls += 1
        return self.installed


class ModelRouterTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "model": "fast:1b",
            "fast_model": "fast:1b",
            "reasoning_model": "reason:7b",
        }

    def test_simple_request_uses_fast_model_without_model_discovery(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(select_model_for_request("Hi Vice", self.config, client), "fast:1b")
        self.assertEqual(client.list_calls, 0)
        self.assertFalse(should_use_think("Hi Vice", "auto"))

    def test_simple_question_about_a_plan_stays_fast(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(select_model_for_request("What's your plan for today?", self.config, client), "fast:1b")

    def test_auto_routes_complex_request_to_reasoning_model(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        request = "Please analyze and compare the security architecture"
        self.assertEqual(select_model_for_request(request, self.config, client, mode="auto"), "reason:7b")
        self.assertTrue(should_use_think(request, "auto"))

    def test_legacy_think_enabled_flag_remains_supported(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("What is 2 + 2?", self.config, client, think_enabled=True),
            "reason:7b",
        )

    def test_explicit_think_uses_reasoning_model_even_for_short_request(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(select_model_for_request("What is 2 + 2?", self.config, client, mode="think"), "reason:7b")
        self.assertTrue(should_use_think("What is 2 + 2?", "think"))

    def test_think_toggle_maps_off_to_quick_and_on_to_think(self):
        self.assertEqual(response_mode_for_think_toggle(False), "quick")
        self.assertEqual(response_mode_for_think_toggle(True), "think")

    def test_quick_mode_never_selects_reasoning_model_for_complex_request(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        request = "Please analyze and compare the security architecture"
        self.assertEqual(select_model_for_request(request, self.config, client, mode="quick"), "fast:1b")
        self.assertFalse(should_use_think(request, "quick"))

    def test_model_discovery_failure_falls_back_to_default(self):
        class OfflineClient(FakeClient):
            def available_models(self):
                raise RuntimeError("Ollama unavailable")
        client = OfflineClient({"fast:1b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("Please analyze this design", self.config, client),
            "fast:1b",
        )

    def test_missing_reasoning_model_falls_back_to_fast(self):
        client = FakeClient({"fast:1b"})
        self.assertEqual(select_model_for_request("Please analyze this design", self.config, client), "fast:1b")

    def test_missing_fast_model_falls_back_to_default(self):
        config = dict(self.config, model="default:4b", fast_model="missing:1b")
        client = FakeClient({"default:4b", "reason:7b"})
        self.assertEqual(select_model_for_request("Hi", config, client), "default:4b")

    def test_qwen35_default_is_selected_when_installed(self):
        config = {
            "model": "qwen3.5:4b",
            "fast_model": "qwen3.5:4b",
            "reasoning_model": "qwen3.5:4b",
            "fallback_model": "qwen3:4b-instruct-2507-q4_K_M",
        }
        client = FakeClient({"qwen3.5:4b", "qwen3:4b-instruct-2507-q4_K_M"})
        self.assertEqual(select_model_for_request("Hi", config, client), "qwen3.5:4b")
        self.assertEqual(client.list_calls, 1)

    def test_qwen3_instruct_fallback_is_selected_when_qwen35_is_missing(self):
        config = {
            "model": "qwen3.5:4b",
            "fast_model": "qwen3.5:4b",
            "reasoning_model": "qwen3.5:4b",
            "fallback_model": "qwen3:4b-instruct-2507-q4_K_M",
        }
        client = FakeClient({"qwen3:4b-instruct-2507-q4_K_M"})
        self.assertEqual(
            select_model_for_request("Please analyze this design", config, client, mode="think"),
            "qwen3:4b-instruct-2507-q4_K_M",
        )

    def test_missing_default_and_fallback_never_triggers_download(self):
        config = {
            "model": "qwen3.5:4b",
            "fast_model": "qwen3.5:4b",
            "reasoning_model": "qwen3.5:4b",
            "fallback_model": "qwen3:4b-instruct-2507-q4_K_M",
        }
        client = FakeClient({"another:1b"})
        self.assertEqual(select_model_for_request("Hi", config, client), "qwen3.5:4b")
        self.assertEqual(client.list_calls, 1)

    def test_complex_multi_step_request_routes_to_reasoning(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        request = "Create a plan to investigate, compare and optimize these three services step by step"
        self.assertEqual(select_model_for_request(request, self.config, client), "reason:7b")

    def test_voice_mode_model_display_uses_configured_aliases_not_hardcoded_qwen_names(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        self.assertIn('config.get("reasoning_model"', source)
        self.assertIn('config.get("fast_model"', source)
        self.assertNotIn('target = "qwen3:4b"', source)
        self.assertNotIn('target = "qwen3:4b-instruct-2507-q4_K_M"', source)


if __name__ == "__main__":
    unittest.main()
