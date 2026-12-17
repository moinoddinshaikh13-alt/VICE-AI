import unittest

from vice.ai import OllamaClient, OllamaError


class _Response:
    def __init__(self, payload=None):
        self.payload = payload or {}

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class _Session:
    def __init__(self, models, *, remove=True):
        self.models = list(models)
        self.remove = remove
        self.posts = []

    def get(self, url, **kwargs):
        if url.endswith("/api/ps"):
            return _Response({"models": [{"name": item} for item in self.models]})
        raise AssertionError(url)

    def post(self, url, *, json, **kwargs):
        self.posts.append(dict(json))
        if self.remove and json.get("keep_alive") == 0:
            self.models = [item for item in self.models if item.casefold() != json["model"].casefold()]
        return _Response({})


class _PartialFailureSession(_Session):
    def post(self, url, *, json, **kwargs):
        self.posts.append(dict(json))
        if json.get("keep_alive") == 0 and json.get("model") != "qwen3:8b":
            self.models = [
                item for item in self.models
                if item.casefold() != json["model"].casefold()
            ]
        return _Response({})


class OllamaUnloadTests(unittest.TestCase):
    def _client(self, models, *, remove=True):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        client.session = _Session(models, remove=remove)
        return client

    def test_unloads_every_loaded_model_and_verifies_empty_runtime(self):
        client = self._client(["qwen3:4b", "qwen3:8b", "llama3:8b"])
        self.assertEqual(
            client.unload_all_models(),
            ["qwen3:4b", "qwen3:8b", "llama3:8b"],
        )
        self.assertEqual(client.session.models, [])
        self.assertEqual(len(client.session.posts), 3)
        self.assertTrue(all(item["keep_alive"] == 0 for item in client.session.posts))

    def test_partial_unload_failure_restores_the_original_loaded_model_set(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        client.session = _PartialFailureSession(
            ["qwen3:4b", "qwen3:8b", "llama3:8b"]
        )
        with self.assertRaisesRegex(OllamaError, "previously loaded model set was restored"):
            client.unload_all_models()
        restored = {
            item["model"] for item in client.session.posts
            if item.get("keep_alive") == "10m"
        }
        self.assertEqual(restored, {"qwen3:4b", "qwen3:8b", "llama3:8b"})

    def test_empty_runtime_does_not_issue_unload_requests(self):
        client = self._client([])
        self.assertEqual(client.unload_all_models(), [])
        self.assertEqual(client.session.posts, [])

    def test_refuses_to_claim_unload_when_a_model_remains_resident(self):
        client = self._client(["qwen3:4b"], remove=False)
        with self.assertRaises(OllamaError):
            client.unload_all_models()


if __name__ == "__main__":
    unittest.main()
