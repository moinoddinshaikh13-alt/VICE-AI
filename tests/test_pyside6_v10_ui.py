"""Contract tests for the isolated VICE v10 PySide6 shell."""
import importlib.util
import os
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PySide6") is not None
if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from vice.pyside6_v10 import ViceV10Window


@unittest.skipUnless(HAS_QT, "PySide6 desktop extra is optional")
class ViceV10WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.config = {
            "ollama_base_url": "http://127.0.0.1:11434",
            "model": "qwen3:4b",
            "system_prompt": "Be helpful.",
            "response_mode": "auto",
        }
        self.patches = [
            patch("vice.pyside6_app.database.initialize"),
            patch("vice.pyside6_app.database.get_or_create_conversation", return_value=17),
            patch("vice.pyside6_app.database.list_conversations", return_value=[
                {"id": 17, "display_title": "New chat #17"}
            ]),
            patch("vice.pyside6_app.database.recent_messages", return_value=[]),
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
        return window

    def test_exact_navigation_and_permanent_three_column_shell(self):
        window = self.make_window()
        self.assertEqual(
            set(window.nav_buttons),
            {"Voice", "Chats", "Applications", "Connectors", "Skills", "GFG Classes", "Reminders"},
        )
        self.assertIsNotNone(window.right_sidebar)
        self.assertEqual(window.sidebar.width(), 250)
        self.assertEqual(window.right_sidebar.width(), 300)
        self.assertEqual(window.windowTitle(), "VICE — Personal AI")

    def test_voice_and_chats_are_distinct_and_orb_is_voice_only(self):
        window = self.make_window()
        self.assertIs(window.workspace_stack.currentWidget(), window._voice_page)
        self.assertTrue(window.orb.isVisible() or window.orb.parent() is not None)
        window._open_chats_panel()
        self.assertIs(window.workspace_stack.currentWidget(), window._chats_page)
        self.assertFalse(window._chats_page.isAncestorOf(window.orb))
        self.assertEqual(window._active_workspace, "chats")
        self.assertEqual(window._chat_prompt.placeholderText(), "Message VICE…")
        window._show_workspace()
        self.assertIs(window.workspace_stack.currentWidget(), window._voice_page)
        self.assertEqual(window._active_workspace, "voice")

    def test_right_rail_has_four_separate_vitals_and_network(self):
        window = self.make_window()
        self.assertEqual(set(window.metric_labels), {"ram", "cpu", "gpu", "vram", "network"})
        window._on_system_metrics({
            "cpu_percent": 21, "ram_percent": 52, "ram_used_gb": 12.4,
            "ram_total_gb": 24.0, "gpu_percent": 37, "vram_percent": 44,
            "download_mbps": 3.2, "upload_mbps": 0.8,
        })
        self.assertEqual(window.metric_labels["cpu"].text(), "21%")
        self.assertEqual(window.metric_labels["gpu"].text(), "37%")
        self.assertEqual(window.metric_labels["vram"].text(), "44%")
        self.assertIn("↓ 3.20 Mbps", window.metric_labels["network"].text())

    def test_think_toggle_changes_real_model_routing_mode(self):
        window = self.make_window()
        window.think_toggle.setChecked(True)
        self.assertEqual(window.mode_box.currentText(), "Think")
        window.think_toggle.setChecked(False)
        self.assertEqual(window.mode_box.currentText(), "Auto")

    def test_chats_submenu_survives_sidebar_collapse(self):
        window = self.make_window()
        window._open_chats_panel()
        self.assertTrue(window.conversation_list.isVisible())
        window._toggle_sidebar()
        self.assertTrue(window.sidebar_collapsed)
        self.assertFalse(window.conversation_list.isVisible())
        window._toggle_sidebar()
        self.assertTrue(window.conversation_list.isVisible())
        self.assertEqual(window.conversation_id, 17)


if __name__ == "__main__":
    unittest.main()
