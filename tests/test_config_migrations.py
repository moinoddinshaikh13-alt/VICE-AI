import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import config


class ConfigMigrationTests(unittest.TestCase):
    def test_legacy_config_is_versioned_without_losing_custom_values(self):
        original = {
            "model": "custom-conversation:7b",
            "system_prompt": "my custom prompt",
            "voice_language": "hi",
            "voice_rate": 192,
            "vice_ui_personalization": {"style": "detailed", "instructions": "Use examples"},
            "private_extension": {"keep": True},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["model"], original["model"])
        self.assertEqual(stored["config_schema_version"], config.CONFIG_SCHEMA_VERSION)
        for key, value in original.items():
            self.assertEqual(stored[key], value)

    def test_qwen35_becomes_default_and_qwen3_instruct_is_preserved_as_fallback(self):
        migrated, changed = config._migrate_config({
            "config_schema_version": 4,
            "model": "qwen3:4b-instruct-2507-q4_K_M",
            "fast_model": "qwen3:4b-instruct-2507-q4_K_M",
            "reasoning_model": "qwen3:4b-instruct-2507-q4_K_M",
        })
        self.assertTrue(changed)
        self.assertEqual(migrated["model"], "qwen3.5:4b")
        self.assertEqual(migrated["fast_model"], "qwen3.5:4b")
        self.assertEqual(migrated["reasoning_model"], "qwen3.5:4b")
        self.assertEqual(migrated["fallback_model"], "qwen3:4b-instruct-2507-q4_K_M")
        self.assertEqual(migrated["config_schema_version"], 6)

    def test_old_qwen3_default_migrates_to_qwen35_with_instruct_fallback(self):
        migrated, changed = config._migrate_config({
            "model": "qwen3:4b",
            "fast_model": "qwen3:4b",
            "reasoning_model": "qwen3:4b",
        })
        self.assertTrue(changed)
        self.assertEqual(migrated["model"], "qwen3.5:4b")
        self.assertEqual(migrated["fallback_model"], "qwen3:4b-instruct-2507-q4_K_M")

    def test_custom_model_selections_survive_model_default_migration(self):
        migrated, _ = config._migrate_config({
            "config_schema_version": 4,
            "model": "my-model:8b",
            "fast_model": "my-fast:3b",
            "reasoning_model": "my-reasoner:14b",
        })
        self.assertEqual(migrated["model"], "my-model:8b")
        self.assertEqual(migrated["fast_model"], "my-fast:3b")
        self.assertEqual(migrated["reasoning_model"], "my-reasoner:14b")
        self.assertEqual(migrated["fallback_model"], "qwen3:4b-instruct-2507-q4_K_M")

    def test_live_mode_defaults_are_added_without_overwriting_user_values(self):
        original = {
            "model": "custom-live-model:4b",
            "live_mode_enabled": True,
            "live_session_idle_seconds": 40,
            "private_extension": {"keep": True},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(loaded["live_mode_enabled"])
        self.assertEqual(loaded["live_session_idle_seconds"], 40)
        self.assertEqual(loaded["live_turn_start_timeout_seconds"], 8)
        self.assertEqual(loaded["live_turn_max_seconds"], 30)
        self.assertFalse(loaded["live_barge_in_enabled"])
        self.assertEqual(loaded["live_intent_uncertain_policy"], "ignore")
        self.assertTrue(loaded["live_show_listening_indicator"])
        self.assertEqual(stored["private_extension"], original["private_extension"])

    def test_live_mode_rejects_invalid_safety_settings(self):
        invalid_cases = (
            {"live_mode_enabled": "true"},
            {"live_barge_in_enabled": 1},
            {"live_barge_in_enabled": True},
            {"live_session_idle_seconds": 4},
            {"live_session_idle_seconds": 301},
            {"live_turn_start_timeout_seconds": True},
            {"live_turn_max_seconds": 61},
            {"live_intent_uncertain_policy": "execute"},
        )
        for override in invalid_cases:
            with self.subTest(override=override):
                values = {
                    "live_mode_enabled": False,
                    "live_session_idle_seconds": 25,
                    "live_turn_start_timeout_seconds": 8,
                    "live_turn_max_seconds": 30,
                    "live_barge_in_enabled": False,
                    "live_intent_uncertain_policy": "ignore",
                    "live_show_listening_indicator": True,
                }
                values.update(override)
                with self.assertRaises(ValueError):
                    config._migrate_config(values)

    def test_legacy_response_preferences_migrate_into_one_canonical_key(self):
        original = {
            "response_style": "detailed",
            "custom_instructions": "Use worked examples",
            "auto_speak_responses": False,
            "voice_rate": 190,
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
            stored = json.loads(path.read_text(encoding="utf-8"))
        expected = {
            "style": "detailed",
            "instructions": "Use worked examples",
            "auto_speak": False,
        }
        self.assertEqual(loaded["vice_ui_personalization"], expected)
        self.assertEqual(stored["vice_ui_personalization"], expected)
        for legacy in ("response_style", "custom_instructions", "auto_speak_responses"):
            self.assertNotIn(legacy, stored)
        self.assertEqual(stored["voice_rate"], 190)

    def test_byok_migration_defaults_cloud_off_and_installs_hard_limits(self):
        migrated, changed = config._migrate_config({"config_schema_version": 2})
        self.assertTrue(changed)
        self.assertFalse(migrated["byok_enabled"])
        self.assertEqual(migrated["byok_provider_id"], "openai")
        self.assertEqual(migrated["byok_model_id"], "gpt-6-luna")
        self.assertEqual(migrated["byok_per_request_limit_microusd"], 100000)
        self.assertEqual(migrated["byok_daily_limit_microusd"], 1000000)
        self.assertEqual(migrated["byok_monthly_limit_microusd"], 5000000)
        self.assertEqual(migrated["config_schema_version"], 6)

    def test_byok_migration_rejects_invalid_flags_providers_models_and_budgets(self):
        invalid = (
            {"byok_enabled": "true"},
            {"byok_provider_id": "https://attacker.example"},
            {"byok_model_id": "unpriced-model"},
            {"byok_per_request_limit_microusd": 0},
            {"byok_daily_limit_microusd": 6000000},
        )
        for override in invalid:
            with self.subTest(override=override):
                values = {"config_schema_version": 4, "byok_enabled": False,
                          "byok_provider_id": "openai", "byok_model_id": "gpt-6-luna",
                          "byok_per_request_limit_microusd": 100000,
                          "byok_daily_limit_microusd": 1000000,
                          "byok_monthly_limit_microusd": 5000000}
                values.update(override)
                with self.assertRaises(ValueError):
                    config._migrate_config(values)

    def test_gateway_mode_migration_defaults_local_and_private_lock_off(self):
        migrated, changed = config._migrate_config({"config_schema_version": 3})
        self.assertTrue(changed)
        self.assertEqual(migrated["ai_mode"], "local")
        self.assertFalse(migrated["private_mode_enabled"])
        self.assertFalse(migrated["freellmapi_enabled"])
        self.assertEqual(migrated["freellmapi_port"], 31415)
        self.assertEqual(migrated["config_schema_version"], 6)

    def test_private_mode_migration_forces_saved_ai_mode_to_local(self):
        migrated, changed = config._migrate_config({
            "config_schema_version": 4,
            "ai_mode": "freellmapi",
            "private_mode_enabled": True,
            "freellmapi_enabled": True,
            "freellmapi_port": 31415,
            "byok_enabled": False,
            "byok_provider_id": "openai",
            "byok_model_id": "gpt-6-luna",
            "byok_per_request_limit_microusd": 100000,
            "byok_daily_limit_microusd": 1000000,
            "byok_monthly_limit_microusd": 5000000,
        })
        self.assertTrue(changed)
        self.assertEqual(migrated["ai_mode"], "local")

    def test_gateway_mode_rejects_invalid_mode_flags_and_ports(self):
        invalid = (
            {"ai_mode": "remote"},
            {"private_mode_enabled": "yes"},
            {"freellmapi_enabled": 1},
            {"freellmapi_port": 80},
            {"freellmapi_port": 65536},
            {"freellmapi_port": True},
        )
        for override in invalid:
            with self.subTest(override=override):
                values = {
                    "config_schema_version": 4,
                    "ai_mode": "local",
                    "private_mode_enabled": False,
                    "freellmapi_enabled": False,
                    "freellmapi_port": 31415,
                    "byok_enabled": False,
                    "byok_provider_id": "openai",
                    "byok_model_id": "gpt-6-luna",
                    "byok_per_request_limit_microusd": 100000,
                    "byok_daily_limit_microusd": 1000000,
                    "byok_monthly_limit_microusd": 5000000,
                }
                values.update(override)
                with self.assertRaises(ValueError):
                    config._migrate_config(values)

    def test_future_schema_is_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            original = {"config_schema_version": config.CONFIG_SCHEMA_VERSION + 1, "custom": "keep"}
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                with self.assertRaisesRegex(ValueError, "newer than this VICE build"):
                    config.load_config()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)

    def test_settings_updates_preserve_schema_and_unknown_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({"private_extension": 42}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                saved = config.save_config_updates({"voice_rate": 188})
            self.assertEqual(saved["config_schema_version"], config.CONFIG_SCHEMA_VERSION)
            self.assertEqual(saved["private_extension"], 42)
            self.assertEqual(saved["voice_rate"], 188)

    def test_schema_version_cannot_be_overridden_by_settings(self):
        with self.assertRaisesRegex(ValueError, "managed by VICE"):
            config.save_config_updates({"config_schema_version": 0})

    def test_prompt_schema_migration_preserves_custom_prompt_and_preferences(self):
        original = {
            "system_prompt": "My exact custom prompt with special wording.",
            "vice_ui_personalization": {"instructions": "Always explain with examples"},
            "extension_data": {"preserve": [1, 2, 3]},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["system_prompt"], original["system_prompt"])
        self.assertEqual(stored["system_prompt"], original["system_prompt"])
        self.assertEqual(stored["vice_ui_personalization"], original["vice_ui_personalization"])
        self.assertEqual(stored["extension_data"], original["extension_data"])
        self.assertEqual(stored["system_prompt_schema_version"], config.PROMPT_SCHEMA_VERSION)

    def test_future_prompt_schema_is_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            original = {
                "config_schema_version": config.CONFIG_SCHEMA_VERSION,
                "system_prompt_schema_version": config.PROMPT_SCHEMA_VERSION + 1,
                "system_prompt": "keep me",
            }
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                with self.assertRaisesRegex(ValueError, "System prompt schema"):
                    config.load_config()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)



    def test_wake_detector_defaults_migrate_without_overwriting_custom_values(self):
        migrated, changed = config._migrate_config({
            "config_schema_version": 5,
            "wake_word_engine": "openwakeword",
            "wake_word_candidate_model_path": "models/custom-hey-vice.onnx",
            "voice_rate": 188,
        })
        self.assertTrue(changed)
        self.assertEqual(migrated["wake_word_engine"], "openwakeword")
        self.assertEqual(migrated["wake_word_candidate_model_path"], "models/custom-hey-vice.onnx")
        self.assertEqual(migrated["wake_word_candidate_patience"], 2)
        self.assertEqual(migrated["config_schema_version"], 6)
        self.assertEqual(migrated["voice_rate"], 188)

    def test_wake_detector_configuration_rejects_invalid_values(self):
        base = {
            "config_schema_version": 6,
            "wake_word_engine": "sherpa",
            "wake_word_candidate_model_path": "",
            "wake_word_openwakeword_melspec_path": "",
            "wake_word_openwakeword_embedding_path": "",
            "wake_word_candidate_threshold": None,
            "wake_word_candidate_patience": 2,
        }
        for override in (
            {"wake_word_engine": "auto"},
            {"wake_word_candidate_model_path": 42},
            {"wake_word_candidate_threshold": True},
            {"wake_word_candidate_threshold": 1.0},
            {"wake_word_candidate_patience": True},
            {"wake_word_candidate_patience": 31},
        ):
            with self.subTest(override=override):
                values = dict(base)
                values.update(override)
                with self.assertRaises(ValueError):
                    config._migrate_config(values)

if __name__ == "__main__":
    unittest.main()
