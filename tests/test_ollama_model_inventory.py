"""Regression tests for truthful local Ollama model inventory reporting."""
import unittest
from unittest.mock import Mock

import requests

from vice.ai import OllamaClient
from vice.supplied_ui.vice_backend import OllamaManager


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class OllamaModelInventoryTests(unittest.TestCase):
    def make_client(self, response=None, error=None):
        client = OllamaClient("http://127.0.0.1:11434", "configured:latest")
        session = Mock()
        if error is not None:
            session.get.side_effect = error
        else:
            session.get.return_value = response
        client.session = session
        return client

    def test_reachable_empty_inventory_is_not_offline(self):
        client = self.make_client(FakeResponse({"models": []}))
        self.assertEqual(
            client.model_inventory(),
            {"reachable": True, "models": []},
        )

    def test_installed_inventory_contains_only_server_reported_models(self):
        client = self.make_client(FakeResponse({
            "models": [{"name": "fast:latest"}, {"name": "reason:7b"}, {}]
        }))
        self.assertEqual(
            client.model_inventory(),
            {"reachable": True, "models": ["fast:latest", "reason:7b"]},
        )
        self.assertEqual(client.available_models(), {"fast:latest", "reason:7b"})

    def test_unreachable_server_is_distinct_from_empty_inventory(self):
        client = self.make_client(error=requests.ConnectionError("offline"))
        self.assertEqual(
            client.model_inventory(),
            {"reachable": False, "models": []},
        )

    def test_invalid_inventory_payload_is_not_reported_as_reachable(self):
        client = self.make_client(FakeResponse({"models": None}))
        self.assertEqual(
            client.model_inventory(),
            {"reachable": False, "models": []},
        )

    def test_manager_never_inserts_configured_model_into_installed_list(self):
        manager = object.__new__(OllamaManager)
        manager.active_model = "configured-but-missing:latest"
        manager._client = Mock()
        manager._client.model_inventory.return_value = {
            "reachable": True,
            "models": [],
        }
        self.assertEqual(manager.discover_models(), (True, []))


    def test_manager_reports_configured_and_loaded_state_without_inference_probe(self):
        manager = object.__new__(OllamaManager)
        manager.active_model = "fast:latest"
        manager._client = Mock()
        manager._client.model_inventory.return_value = {
            "reachable": True,
            "models": ["fast:latest", "reason:7b"],
        }
        manager._client.loaded_models.return_value = ["fast:latest"]
        state = manager.discover_model_state()
        self.assertTrue(state["reachable"])
        self.assertEqual(state["installed_models"], ["fast:latest", "reason:7b"])
        self.assertEqual(state["configured_model"], "fast:latest")
        self.assertTrue(state["configured_model_installed"])
        self.assertEqual(state["loaded_models"], ["fast:latest"])
        self.assertEqual(state["inference_readiness"], "not_probed")
        manager._client.loaded_models.assert_called_once_with()

    def test_manager_reports_missing_configured_model_and_does_not_claim_readiness(self):
        manager = object.__new__(OllamaManager)
        manager.active_model = "missing:latest"
        manager._client = Mock()
        manager._client.model_inventory.return_value = {
            "reachable": True,
            "models": ["fast:latest"],
        }
        manager._client.loaded_models.return_value = []
        state = manager.discover_model_state()
        self.assertFalse(state["configured_model_installed"])
        self.assertEqual(state["inference_readiness"], "not_installed")

    def test_manager_preserves_unreachable_state_with_empty_inventory(self):
        manager = object.__new__(OllamaManager)
        manager.active_model = "configured-but-unverified:latest"
        manager._client = Mock()
        manager._client.model_inventory.return_value = {
            "reachable": False,
            "models": [],
        }
        self.assertEqual(manager.discover_models(), (False, []))


if __name__ == "__main__":
    unittest.main()
