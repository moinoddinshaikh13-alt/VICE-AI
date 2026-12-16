"""Contract tests for the isolated VICE v10 PySide6 shell."""
import importlib.util
import os
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PySide6") is not None and importlib.util.find_spec("OpenGL") is not None
if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QPushButton
    from vice.pyside6_v10 import ViceV10Window
    from vice.neural_orb_widget import NeuralOrbWidget as SuppliedNeuralOrbWidget, OrbState


@unittest.skipUnless(HAS_QT, "PySide6/OpenGL desktop extras are optional")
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

    def test_both_composers_use_vector_microphone_icons(self):
        window = self.make_window()
        self.assertEqual(window._voice_mic.text(), "")
        self.assertEqual(window._chat_mic.text(), "")
        self.assertEqual(window._voice_prompt.placeholderText(), "Ask VICE anything…")
        self.assertEqual(window._chat_prompt.placeholderText(), "Message VICE…")
        self.assertFalse(window._voice_mic.icon().isNull())
        self.assertFalse(window._chat_mic.icon().isNull())
        self.assertIs(window.think_toggle.parentWidget(), window._voice_composer)
        self.assertEqual(window._chats_page.findChildren(type(window.think_toggle)), [])
        self.assertFalse(any("+" in button.text() for button in window._voice_composer.findChildren(QPushButton)))
        self.assertFalse(any("+" in button.text() for button in window._chats_page.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)))

    def test_right_rail_has_four_separate_vitals_and_network(self):
        window = self.make_window()
        self.assertEqual(set(window.metric_labels), {"ram", "cpu", "gpu", "vram", "network"})
        self.assertEqual(set(window.metric_bars), {"ram", "cpu", "gpu", "vram"})
        window._on_system_metrics({
            "cpu_percent": 21, "ram_percent": 52, "ram_used_gb": 12.4,
            "ram_total_gb": 24.0, "gpu_percent": 37, "vram_percent": 44,
            "download_mbps": 3.2, "upload_mbps": 0.8,
        })
        self.assertEqual(window.metric_labels["cpu"].text(), "21%")
        self.assertEqual(window.metric_labels["gpu"].text(), "37%")
        self.assertEqual(window.metric_labels["vram"].text(), "44%")
        self.assertEqual(window.metric_bars["cpu"].value(), 21)
        self.assertEqual(window.metric_bars["gpu"].value(), 37)
        self.assertEqual(window.metric_bars["vram"].value(), 44)
        self.assertIn("↓ 3.20 Mbps", window.metric_labels["network"].text())

    def test_v10_uses_the_supplied_opengl_orb_and_routes_real_voice_envelopes(self):
        window = self.make_window()
        self.assertIsInstance(window.orb, SuppliedNeuralOrbWidget)
        window.orb.set_mode("listening")
        self.assertEqual(window.orb._target_state, OrbState.LISTENING)
        window.orb.set_audio_level(0.5)
        self.assertAlmostEqual(window.orb._target_rms, 0.5)
        self.assertAlmostEqual(window.orb._target_bass, 0.36)
        self.assertAlmostEqual(window.orb._target_mid, 0.24)
        self.assertAlmostEqual(window.orb._target_treble, 0.14)
        window._on_voice_audio_spectrum(0.41, 0.22, 0.33, 0.11)
        self.assertAlmostEqual(window.orb._target_rms, 0.41)
        self.assertAlmostEqual(window.orb._target_bass, 0.22)
        self.assertAlmostEqual(window.orb._target_mid, 0.33)
        self.assertAlmostEqual(window.orb._target_treble, 0.11)
        window.orb.set_mode("thinking")
        self.assertEqual(window.orb._target_state, OrbState.THINKING)
        window.orb.set_mode("speaking")
        window.orb._tick()
        self.assertGreater(window.orb._target_tts, 0.0)
        window.orb.set_mode("idle")
        window.orb.set_rendering_enabled(False)
        self.assertFalse(window.orb._timer.isActive())
        window.orb.set_rendering_enabled(True)
        self.assertTrue(window.orb._timer.isActive())

    def test_orb_compacts_during_processing_and_expands_when_idle(self):
        window = self.make_window()
        self.assertFalse(window._orb_compact)
        window.busy = True
        window._set_orb_activity()
        self.assertTrue(window._orb_compact)
        window.busy = False
        window._set_orb_activity()
        self.assertFalse(window._orb_compact)

    def test_personalization_response_style_is_passed_to_the_real_chat_task(self):
        window = self.make_window()
        window.config["system_prompt"] = "Base system prompt."
        window.config["response_style"] = "concise"
        captured = []
        with patch("vice.pyside6_app.ViceWindow._start_chat_generation",
                   autospec=True,
                   side_effect=lambda instance, text=None: captured.append(instance.config["system_prompt"])):
            window._start_chat_generation("Summarize this.")
        self.assertEqual(len(captured), 1)
        self.assertIn("Prefer concise answers", captured[0])
        self.assertEqual(window.config["system_prompt"], "Base system prompt.")

    def test_think_toggle_changes_real_model_routing_mode(self):
        window = self.make_window()
        window.think_toggle.setChecked(True)
        self.assertEqual(window.mode_box.currentText(), "Think")
        window.think_toggle.setChecked(False)
        self.assertEqual(window.mode_box.currentText(), "Auto")

    def test_applications_is_a_central_workspace_and_uses_real_discovery_service(self):
        window = self.make_window()
        with patch.object(window, "_discover_v10_apps") as discover:
            window._open_applications()
        self.assertIs(window.workspace_stack.currentWidget(), window._applications_page)
        discover.assert_called_once()
        self.assertIsNotNone(window.apps_list)
        self.assertIsNotNone(window.apps_launch)

    def test_direct_application_tile_launch_keeps_policy_but_skips_redundant_prompt(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        window = self.make_window()
        start = Mock()
        window.pool = SimpleNamespace(start=start)
        window.apps_list.addItem("Notepad")
        row = window.apps_list.item(0)
        row.setData(Qt.ItemDataRole.UserRole, ("Notepad", ["notepad.exe"]))
        window.apps_list.setCurrentItem(row)
        proposal = SimpleNamespace(
            operation="open_application", action_id="proposal-1", fingerprint="fingerprint-1"
        )
        with (
            patch.object(window.policy, "propose_open", return_value=proposal) as propose,
            patch.object(window.policy, "approve", return_value=proposal) as approve,
            patch.object(window.policy, "reject") as reject,
            patch("vice.pyside6_v10.QMessageBox.question") as confirm,
        ):
            window._launch_v10_app()
        propose.assert_called_once_with("Notepad", ["notepad.exe"])
        approve.assert_called_once_with("proposal-1", "fingerprint-1")
        reject.assert_not_called()
        confirm.assert_not_called()
        start.assert_called_once()

    def test_reminders_are_managed_in_the_central_workspace(self):
        window = self.make_window()
        with patch("vice.pyside6_v10.list_reminders", return_value=[]):
            window._open_reminders()
        self.assertIs(window.workspace_stack.currentWidget(), window._reminders_page)
        self.assertEqual(window.reminder_list.count(), 0)
        self.assertIsNotNone(window.reminder_save)
        self.assertIsNotNone(window.reminder_delete)

    def test_gfg_classes_have_a_central_schedule_workspace(self):
        window = self.make_window()
        with patch("vice.pyside6_v10.list_gfg_schedules", return_value=[]):
            window._open_gfg_classes()
        self.assertIs(window.workspace_stack.currentWidget(), window._gfg_page)
        self.assertIsNotNone(window.gfg_schedule_list)
        self.assertIsNotNone(window.gfg_full_controls)

    def test_connectors_skills_profile_personalization_and_settings_have_pages(self):
        window = self.make_window()
        window._show_reserved_page("Connectors")
        self.assertIs(window.workspace_stack.currentWidget(), window._connectors_page)
        window._show_reserved_page("Skills")
        self.assertIs(window.workspace_stack.currentWidget(), window._skills_page)
        window._open_profile_page()
        self.assertIs(window.workspace_stack.currentWidget(), window._profile_page)
        window._open_personalization_page()
        self.assertIs(window.workspace_stack.currentWidget(), window._personalization_page)
        window._open_settings_page()
        self.assertIs(window.workspace_stack.currentWidget(), window._settings_page)

    def test_chats_submenu_can_close_without_changing_selected_page(self):
        window = self.make_window()
        window._open_chats_panel()
        self.assertFalse(window.recent_container.isHidden())
        window._open_chats_panel()
        self.assertTrue(window.recent_container.isHidden())
        self.assertIs(window.workspace_stack.currentWidget(), window._chats_page)
        self.assertTrue(window.chats_nav.isChecked())
        window._open_chats_panel()
        self.assertFalse(window.recent_container.isHidden())

    def test_chats_submenu_survives_sidebar_collapse(self):
        window = self.make_window()
        window._open_chats_panel()
        self.assertFalse(window.recent_container.isHidden())
        window._toggle_sidebar()
        self.assertTrue(window.sidebar_collapsed)
        self.assertTrue(window.recent_container.isHidden())
        window._toggle_sidebar()
        self.assertFalse(window.recent_container.isHidden())
        self.assertEqual(window.conversation_id, 17)

    def test_recent_chat_panel_groups_search_list_and_new_chat_control(self):
        window = self.make_window()
        self.assertEqual(window.recent_container.objectName(), "V10RecentContainer")
        self.assertIs(window.recent_search.parentWidget(), window.recent_container)
        self.assertIs(window.conversation_list.parentWidget(), window.recent_container)
        self.assertIs(window.new_chat_btn.parentWidget(), window.recent_container)
        self.assertTrue(window.recent_search.isClearButtonEnabled())
        self.assertEqual(window.new_chat_btn.objectName(), "V10Nav")
        self.assertEqual(window.new_chat_btn.height(), 40)
        self.assertLessEqual(window.conversation_list.maximumHeight(), 180)

    def test_recent_chat_search_filters_titles_and_restores_active_selection(self):
        conversations = [
            {"id": 17, "display_title": "Python notes"},
            {"id": 18, "display_title": "Project planning"},
            {"id": 19, "display_title": "PyTorch experiments"},
        ]
        window = self.make_window()
        with patch("vice.pyside6_app.database.list_conversations", return_value=conversations):
            window._refresh_conversations()
            window.recent_search.setText("PYTHON")
            self.assertEqual(window.conversation_list.count(), 3)
            self.assertFalse(window.conversation_list.item(0).isHidden())
            self.assertTrue(window.conversation_list.item(1).isHidden())
            self.assertTrue(window.conversation_list.item(2).isHidden())
            self.assertEqual(
                window.conversation_list.currentItem().data(Qt.ItemDataRole.UserRole), 17
            )
            window.recent_search.setText("project")
            self.assertIsNone(window.conversation_list.currentItem())
            self.assertEqual(window.conversation_id, 17)
            window.conversation_list.setCurrentItem(window.conversation_list.item(1))
            self.assertEqual(window.conversation_id, 18)
            self.assertTrue(window.conversation_list.item(0).isHidden())
            self.assertFalse(window.conversation_list.item(1).isHidden())
            window.recent_search.clear()
            self.assertFalse(window.conversation_list.item(0).isHidden())
            self.assertEqual(
                window.conversation_list.currentItem().data(Qt.ItemDataRole.UserRole), 18
            )

    def test_recent_chat_search_shows_and_clears_no_results_state(self):
        window = self.make_window()
        with patch("vice.pyside6_app.database.list_conversations", return_value=[
            {"id": 17, "display_title": "Python notes"}
        ]):
            window._refresh_conversations()
            window.recent_search.setText("no matching title")
            self.assertFalse(window.recent_empty_state.isHidden())
            self.assertEqual(window.recent_empty_state.text(), "No chats match your search")
            window.recent_search.clear()
            self.assertTrue(window.recent_empty_state.isHidden())

    def test_long_recent_chat_list_scrolls_inside_panel_without_hiding_navigation(self):
        window = self.make_window()
        conversations = [
            {"id": index + 1, "display_title": f"Saved conversation {index + 1}"}
            for index in range(60)
        ]
        # Keep the 60-row fixture active through _open_chats_panel(): opening
        # the panel refreshes history again via the inherited lifecycle method.
        # Ending the patch before that refresh silently replaced the 60 rows
        # with setUp's one-row default and made the scrollbar assertion invalid.
        with patch("vice.pyside6_app.database.list_conversations", return_value=conversations):
            window.show()
            window._open_chats_panel()
            self.qt_app.processEvents()
            self.assertEqual(window.conversation_list.count(), 60)
            self.assertGreater(window.conversation_list.verticalScrollBar().maximum(), 0)
            self.assertTrue(window.nav_buttons["Applications"].isVisible())
            self.assertTrue(window.nav_buttons["Reminders"].isVisible())


if __name__ == "__main__":
    unittest.main()
