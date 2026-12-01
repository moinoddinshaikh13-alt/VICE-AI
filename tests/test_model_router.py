import unittest

from vice.model_router import select_model_for_request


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

    def test_simple_question_about_a_plan_stays_fast(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("What's your plan for today?", self.config, client),
            "fast:1b",
        )

    def test_complex_request_uses_installed_reasoning_model(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("Please analyze and compare the security architecture", self.config, client),
            "reason:7b",
        )

    def test_explicit_think_uses_reasoning_model_even_for_short_request(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("What is 2 + 2?", self.config, client, think_enabled=True),
            "reason:7b",
        )

    def test_missing_reasoning_model_falls_back_to_fast(self):
        client = FakeClient({"fast:1b"})
        self.assertEqual(
            select_model_for_request("Please analyze this design", self.config, client),
            "fast:1b",
        )

    def test_missing_fast_model_falls_back_to_default(self):
        config = dict(self.config, model="default:4b", fast_model="missing:1b")
        client = FakeClient({"default:4b", "reason:7b"})
        self.assertEqual(
            select_model_for_request("Hi", config, client),
            "default:4b",
        )

    def test_complex_multi_step_request_routes_to_reasoning(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        request = "Create a plan to investigate, compare and optimize these three services step by step"
        self.assertEqual(select_model_for_request(request, self.config, client), "reason:7b")


if __name__ == "__main__":
    unittest.main()
