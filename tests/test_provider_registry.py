import unittest
from vice.provider_registry import get_provider, get_model_price, DEFAULT_MODEL, PRICING_SOURCE

class ProviderRegistryTests(unittest.TestCase):
    def test_only_compiled_openai_endpoint_is_available(self):
        p = get_provider("OPENAI")
        self.assertEqual((p.host, p.path), ("api.openai.com", "/v1/responses"))
        with self.assertRaises(ValueError):
            get_provider("https://attacker.example")
        with self.assertRaises(ValueError):
            get_provider("anthropic")
    def test_only_priced_model_is_allowed_and_has_a_bounded_output(self):
        price = get_model_price("openai", DEFAULT_MODEL)
        self.assertEqual(price.max_output_tokens, 1024)
        self.assertIn("gpt-6-luna", PRICING_SOURCE)
        with self.assertRaises(ValueError):
            get_model_price("openai", "user-controlled-model")
if __name__ == "__main__": unittest.main()
