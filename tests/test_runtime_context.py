import unittest
from datetime import datetime, timedelta, timezone

from vice.runtime_context import build_runtime_capability_facts


class RuntimeCapabilityFactsTests(unittest.TestCase):
    def test_includes_timezone_clock_model_and_live_service_states(self):
        now = datetime(2026, 12, 15, 10, 30, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        facts = build_runtime_capability_facts(
            model="qwen3:4b",
            actions_paused=False,
            browser_status="running",
            document_status="stopped",
            gfg_status="running",
            reminders_status="available (local SQLite)",
            notifications_enabled=True,
            gfg_auto_join_enabled=False,
            gfg_audio_enabled=False,
            now=now,
        )
        self.assertIn("2026-12-15T10:30:00+05:30", facts)
        self.assertIn("UTC+05:30", facts)
        self.assertIn("qwen3:4b", facts)
        self.assertIn("Browser workspace worker: running", facts)
        self.assertIn("Document workspace worker: stopped", facts)
        self.assertIn("Windows action broker: active", facts)
        self.assertIn("Windows notifications enabled", facts)
        self.assertIn("Connectors and Android companion: deferred", facts)
        self.assertIn("never authorization", facts)

    def test_emergency_stop_and_privacy_flags_are_explicit(self):
        facts = build_runtime_capability_facts(
            model="local-model",
            actions_paused=True,
            browser_status="stopped",
            document_status="stopped",
            gfg_status="stopped",
            reminders_status="unavailable",
            notifications_enabled=False,
            gfg_auto_join_enabled=True,
            gfg_audio_enabled=True,
            now=datetime.now().astimezone(),
        )
        self.assertIn("paused by Emergency Stop", facts)
        self.assertIn("GFG unattended attendance consent: enabled", facts)
        self.assertIn("enabled only under both provider permission and user opt-in", facts)
        self.assertIn("camera, microphone and screen capture remain blocked", facts)

    def test_rejects_naive_clock_values(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            build_runtime_capability_facts(
                model="m", actions_paused=False, browser_status="unknown",
                document_status="unknown", gfg_status="unknown",
                reminders_status="unknown", notifications_enabled=False,
                gfg_auto_join_enabled=False, gfg_audio_enabled=False,
                now=datetime(2026, 12, 15, 10, 30),
            )


    def test_legacy_chat_gets_conservative_runtime_snapshot_when_ui_facts_missing(self):
        from vice.runtime_context import build_fallback_chat_runtime_facts
        facts = build_fallback_chat_runtime_facts(
            {"model": "qwen3:4b", "search_roots": ["C:/Users/Test/Documents"]},
            model="qwen3:4b",
        )
        self.assertIn("qwen3:4b", facts)
        self.assertIn("C:/Users/Test/Documents", facts)
        self.assertIn("Emergency Stop state were not supplied", facts)
        self.assertIn("treat them as unknown", facts)
        self.assertIn("must not be claimed as available", facts)
        self.assertIn("\\n- Operating system:", facts)
        self.assertNotIn("\\\\n", facts)

    def test_fallback_runtime_snapshot_uses_offset_aware_local_clock_and_real_lines(self):
        from vice.runtime_context import build_fallback_chat_runtime_facts
        fixed = datetime(2026, 12, 15, 11, 45, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        facts = build_fallback_chat_runtime_facts({}, model="qwen3:4b", now=fixed)
        self.assertIn("2026-12-15T11:45:00+05:30", facts)
        self.assertIn("\\n- Operating system:", facts)
        self.assertNotIn("\\\\n", facts)

    def test_fallback_runtime_snapshot_rejects_naive_test_clock(self):
        from datetime import datetime
        from vice.runtime_context import build_fallback_chat_runtime_facts
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            build_fallback_chat_runtime_facts({}, model="model", now=datetime(2026, 12, 15))


if __name__ == "__main__":
    unittest.main()
