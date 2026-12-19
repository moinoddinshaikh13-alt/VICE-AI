import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch


class StudyTimerTests(unittest.TestCase):
    def make_window_stub(self, seconds=600, running=False):
        class Timer:
            def __init__(self):
                self.active = False
            def start(self, _interval):
                self.active = True
            def stop(self):
                self.active = False
        class Label:
            def __init__(self):
                self.text = ""
            def setText(self, value):
                self.text = value
        from vice.supplied_ui.main_window import ViceMainWindow
        window = SimpleNamespace(
            study_seconds=seconds,
            study_running=running,
            study_deadline=None,
            study_qtimer=Timer(),
            study_timer_lbl=Label(),
            study_toggle_btn=Label(),
        )
        window._persist_study_timer_state = lambda: ViceMainWindow._persist_study_timer_state(window)
        window._refresh_study_timer_display = lambda: ViceMainWindow._refresh_study_timer_display(window)
        return window

    def test_start_timer_uses_remaining_time_and_sets_deadline(self):
        from vice.supplied_ui.main_window import ViceMainWindow
        window = self.make_window_stub(600)
        with patch("vice.supplied_ui.main_window.save_config_updates") as save:
            ViceMainWindow._start_study_timer(window)
        self.assertTrue(window.study_running)
        self.assertTrue(window.study_qtimer.active)
        self.assertGreater(window.study_deadline, datetime.now(timezone.utc))
        save.assert_called_once()
        self.assertIn("Pause Timer", window.study_toggle_btn.text)

    def test_pause_timer_preserves_remaining_time(self):
        from vice.supplied_ui.main_window import ViceMainWindow
        window = self.make_window_stub(600, True)
        window.study_deadline = datetime.now(timezone.utc).replace(microsecond=0)
        with patch("vice.supplied_ui.main_window.save_config_updates"):
            ViceMainWindow._pause_study_timer(window)
        self.assertFalse(window.study_running)
        self.assertFalse(window.study_qtimer.active)
        self.assertEqual(window.study_seconds, 0)
        self.assertIsNone(window.study_deadline)

    def test_reset_timer_returns_to_twenty_five_minutes(self):
        from vice.supplied_ui.main_window import ViceMainWindow
        window = self.make_window_stub(12, True)
        window.study_deadline = datetime.now(timezone.utc)
        with patch("vice.supplied_ui.main_window.save_config_updates"):
            ViceMainWindow._reset_study_timer(window)
        self.assertEqual(window.study_seconds, 25 * 60)
        self.assertFalse(window.study_running)
        self.assertIsNone(window.study_deadline)

    def test_mode_render_does_not_reset_or_restart_study_timer(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        render = source.split("    def _sync_mode_ui", 1)[1].split("    def _game_icon", 1)[0]
        self.assertNotIn("study_seconds = 25 * 60", render)
        self.assertNotIn("study_qtimer.start", render)
        self.assertIn("notifications are not muted", render.casefold())


class ModeRecoveryTests(unittest.TestCase):
    def test_startup_restores_saved_power_scheme_and_resets_mode_to_standard(self):
        from vice.supplied_ui.vice_backend import recover_mode_power_checkpoint
        config = {
            "vice_ui_mode": "relax",
            "vice_mode_power_checkpoint": {
                "previous_scheme": "381b4222-f694-41f0-9685-ff5bb260df2e"
            },
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config), patch(
            "vice.power_profiles.restore_power_scheme", return_value=True
        ) as restore, patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertTrue(recover_mode_power_checkpoint())
        restore.assert_called_once_with("381b4222-f694-41f0-9685-ff5bb260df2e")
        save.assert_called_once_with({
            "vice_ui_mode": "standard", "vice_mode_power_checkpoint": None
        })

    def test_startup_keeps_checkpoint_when_power_plan_restore_is_not_verified(self):
        from vice.supplied_ui.vice_backend import recover_mode_power_checkpoint
        config = {
            "vice_ui_mode": "relax",
            "vice_mode_power_checkpoint": {"previous_scheme": "381b4222-f694-41f0-9685-ff5bb260df2e"},
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config), patch(
            "vice.power_profiles.restore_power_scheme", return_value=False
        ), patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            with self.assertRaisesRegex(RuntimeError, "did not confirm"):
                recover_mode_power_checkpoint()
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
