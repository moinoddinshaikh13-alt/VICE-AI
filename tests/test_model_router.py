import unittest
from vice.model_router import select_model_for_request

class FakeClient:
    def __init__(self, installed):
        self.model = "fast:1b"
        self.installed = installed
    def available_models(self):
        return self.installed

class ModelRouterTests(unittest.TestCase):
    def test_simple_request_uses_fast_model(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        cfg = {"model":"fast:1b", "fast_model":"fast:1b", "reasoning_model":"reason:7b"}
        self.assertEqual(select_model_for_request("Hi Vice", cfg, client), "fast:1b")
    def test_complex_request_uses_installed_reasoning_model(self):
        client = FakeClient({"fast:1b", "reason:7b"})
        cfg = {"model":"fast:1b", "fast_model":"fast:1b", "reasoning_model":"reason:7b"}
        self.assertEqual(select_model_for_request("Please analyze and compare the security architecture", cfg, client), "reason:7b")
    def test_missing_reasoning_model_falls_back(self):
        client = FakeClient({"fast:1b"})
        cfg = {"model":"fast:1b", "fast_model":"fast:1b", "reasoning_model":"reason:7b"}
        self.assertEqual(select_model_for_request("Please analyze this design", cfg, client), "fast:1b")

if __name__ == "__main__":
    unittest.main()
