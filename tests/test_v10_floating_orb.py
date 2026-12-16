"""Regression tests for the v10 floating orb lifecycle and settings."""
import importlib.util
import os
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PySide6") is not None and importlib.util.find_spec("OpenGL") is not None
if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from vice.floating_orb import FloatingViceOrb
    from vice.pyside6_v10 import ViceV10Window


@unittest.skipUnless(HAS_QT, "PySide6/OpenGL desktop extras are optional")
class FloatingOrbWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_orb_size_is_bounded_and_restore_click_emits(self):
        orb = FloatingViceOrb(64)
        self.addCleanup(orb.close)
        restored = []
        orb.restoreRequested.connect(lambda: restored.append(True))
        orb.set_orb_size(2)
        self.assertEqual(orb.width(), 44)
        orb.set_orb_size(500)
        self.assertEqual(orb.width(), 104)
        orb.set_orb_size(64)
        orb.show()
        QTest.mouseClick(orb, Qt.MouseButton.LeftButton)
        self.assertEqual(restored, [True])

    def test_drag_emits_persistable_position_without_restore(self):
        orb = FloatingViceOrb(64)
        self.addCleanup(orb.close)
        moved, restored = [], []
        orb.positionChanged.connect(lambda x, y: moved.append((x, y)))
        orb.restoreRequested.connect(lambda: restored.append(True))
        orb.show()
        start = orb.rect().center()
        QTest.mousePress(orb, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(orb, start + __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(35, 20), 20)
        QTest.mouseRelease(orb, Qt.MouseButton.LeftButton,
                           pos=start + __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(35, 20))
        self.assertEqual(len(moved), 1)
        self.assertEqual(restored, [])


@unittest.skipUnless(HAS_QT, "PySide6/OpenGL desktop extras are optional")
class FloatingOrbWindowIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.config = {
            "ollama_base_url": "http://127.0.0.1:11434",
            "model": "qwen3:4b",
            "system_prompt": "Be helpful.",
            "response_mode": "auto",
            "floating_orb_enabled": True,
            "floating_orb_size": 64,
        }
        self.patches = [
            patch("vice.pyside6_app.database.initialize"),
            patch("vice.pyside6_app.database.get_or_create_conversation", return_value=17),
            patch("vice.pyside6_app.database.list_conversations", return_value=[
                {"id": 17, "display_title": "New chat #17"}
            ]),
            patch("vice.pyside6_app.database.recent_messages", return_value=[]),
            patch("vice.pyside6_v10.save_config_updates", side_effect=lambda updates: updates),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def make_window(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceV10Window(config=self.config, client=client)
        self.addCleanup(window.close)
        window.show()
        self.app.processEvents()
        return window

    def test_settings_toggle_controls_slider_and_disables_persistent_orb(self):
        window = self.make_window()
        self.assertTrue(window.floating_orb_toggle.isChecked())
        self.assertTrue(window.floating_orb_size.isEnabled())
        window.floating_orb_size.setValue(82)
        self.assertEqual(window.config["floating_orb_size"], 82)
        self.assertEqual(window.floating_orb_size_label.text(), "82 px")
        window._floating_orb = FloatingViceOrb(64)
        # Exercise the same Qt signal path as a real user toggling the control.
        window.floating_orb_toggle.setChecked(False)
        self.assertFalse(window.config["floating_orb_enabled"])
        self.assertFalse(window.floating_orb_size.isEnabled())
        self.assertIsNone(window._floating_orb)

    def test_saved_position_is_clamped_to_available_screen(self):
        window = self.make_window()
        screen = window.screen()
        if screen is None:
            self.skipTest("No Qt screen is available")
        area = screen.availableGeometry()
        window.config["floating_orb_position"] = [area.right() + 500, area.bottom() + 500]
        target = window._floating_orb_target_rect()
        self.assertLessEqual(target.right(), area.right())
        self.assertLessEqual(target.bottom(), area.bottom())
        self.assertGreaterEqual(target.left(), area.left())
        self.assertGreaterEqual(target.top(), area.top())

    def test_launch_transition_creates_one_overlay_and_restore_hides_it(self):
        window = self.make_window()
        window._begin_app_launch_transition()
        self.assertIsNotNone(window._floating_orb)
        self.assertTrue(window._floating_orb.isVisible())
        self.assertIsNotNone(window._floating_orb_animation)
        self.assertEqual(window._floating_orb_animation.duration(), 480)
        window._floating_orb_animation.stop()
        window._restore_from_floating_orb()
        self.assertFalse(window._floating_orb.isVisible())
        self.assertFalse(window.isMinimized())

    def test_disabled_mode_uses_only_a_transient_transition_orb(self):
        window = self.make_window()
        window.config["floating_orb_enabled"] = False
        window._begin_app_launch_transition()
        self.assertIsNotNone(window._floating_orb)
        self.assertTrue(window._floating_orb.isVisible())
        animation = window._floating_orb_animation
        animation.stop()
        animation.finished.emit()
        self.assertIsNone(window._floating_orb)
        self.assertTrue(window.isMinimized())
