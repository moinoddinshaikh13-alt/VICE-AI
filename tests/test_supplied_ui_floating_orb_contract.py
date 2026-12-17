from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vice" / "supplied_ui" / "main_window.py"


class SuppliedUIFloatingOrbContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_overlay_is_a_single_lightweight_topmost_tool_window(self):
        overlay = self.source.split("class FloatingViceOrb(QWidget):", 1)[1].split(
            "class ViceMainWindow(QMainWindow):", 1
        )[0]
        self.assertIn("Qt.WindowType.Tool", overlay)
        self.assertIn("Qt.WindowType.FramelessWindowHint", overlay)
        self.assertIn("Qt.WindowType.WindowStaysOnTopHint", overlay)
        self.assertNotIn("QThread(", overlay)
        self.assertIn("def _restore(self)", overlay)

    def test_overlay_supports_drag_and_click_to_restore(self):
        overlay = self.source.split("class FloatingViceOrb(QWidget):", 1)[1].split(
            "class ViceMainWindow(QMainWindow):", 1
        )[0]
        self.assertIn("eventFilter", overlay)
        self.assertIn("event.globalPosition().toPoint()", overlay)
        self.assertIn("self._on_position_changed(self.pos())", overlay)
        self.assertIn("self._on_restore()", overlay)

    def test_settings_persist_toggle_size_and_position(self):
        self.assertIn('"floating_orb_enabled": bool(self.floating_orb_enabled)', self.source)
        self.assertIn('"floating_orb_size": int(self.floating_orb_size)', self.source)
        self.assertIn('"floating_orb_position": {"x": int(self.floating_orb_position.x()), "y": int(self.floating_orb_position.y())}', self.source)
        self.assertIn("self.floating_orb_size_slider.setRange(44, 104)", self.source)
        self.assertIn("self.floating_orb_size_slider.valueChanged.connect(self._on_floating_orb_size_changed)", self.source)

    def test_size_slider_previews_visible_overlay_and_is_disabled_with_toggle(self):
        method = self.source.split("    def _on_floating_orb_enabled_changed", 1)[1].split(
            "    def _available_orb_geometry", 1
        )[0]
        self.assertIn("self.floating_orb_size_slider.setEnabled(self.floating_orb_enabled)", method)
        self.assertIn("self._floating_orb.set_orb_size(self.floating_orb_size)", method)

    def test_position_is_clamped_to_available_screen_geometry(self):
        self.assertIn("def _clamp_orb_position(self, point: QPoint)", self.source)
        self.assertIn("geometry.right() - size + 1", self.source)
        self.assertIn("geometry.bottom() - size + 1", self.source)
        self.assertIn("screenAdded.connect", self.source)
        self.assertIn("screenRemoved.connect", self.source)

    def test_only_successful_verified_app_launch_triggers_transition(self):
        launch = self.source.split("    def _confirm_app_launch", 1)[1].split(
            "    def _record_request_action_result", 1
        )[0]
        self.assertIn('note == "Launch request accepted"', launch)
        self.assertIn("self._begin_app_launch_transition()", launch)
        self.assertIn("self.broker.launch_app(", launch)

    def test_transition_animates_then_minimizes_and_restore_reopens_voice(self):
        transition = self.source.split("    def _begin_app_launch_transition", 1)[1].split(
            "    def changeEvent", 1
        )[0]
        restore = self.source.split("    def _restore_from_floating_orb", 1)[1].split(
            "    def _begin_app_launch_transition", 1
        )[0]
        self.assertIn("orb.animate_to(", transition)
        self.assertIn("QTimer.singleShot(500, self, self._finish_app_launch_transition)", transition)
        self.assertIn("self.showMinimized()", transition)
        self.assertIn("self.showNormal()", restore)
        self.assertIn("self.raise_()", restore)
        self.assertIn("self.activateWindow()", restore)
        self.assertIn('self._navigate("voice")', restore)

    def test_shutdown_closes_overlay(self):
        close = self.source.split("    def closeEvent(self, event):", 1)[1]
        self.assertIn("self._close_floating_orb()", close)


if __name__ == "__main__":
    unittest.main()
