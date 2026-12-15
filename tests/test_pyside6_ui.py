"""Contract tests for the new PySide6 workspace.

The test module is skipped on minimal/core environments where the optional
PySide6 desktop extra is not installed.
"""
import importlib.util
import os
import unittest
from unittest.mock import Mock, patch

HAS_QT = importlib.util.find_spec("PySide6") is not None
if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QUrl
    from vice.pyside6_app import (
        ViceWindow, SafeMarkdownBrowser, NeuralOrbWidget, _ChatTask,
        _populate_voice_device_selector,
    )


@unittest.skipUnless(HAS_QT, "PySide6 desktop extra is optional")
class PySide6WorkspaceTests(unittest.TestCase):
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
        self.db_patches = [
            patch("vice.pyside6_app.database.initialize"),
            patch("vice.pyside6_app.database.get_or_create_conversation", return_value=7),
            patch("vice.pyside6_app.database.list_conversations", return_value=[
                {"id": 7, "display_title": "New chat #7"}
            ]),
            patch("vice.pyside6_app.database.recent_messages", return_value=[]),
        ]
        for item in self.db_patches:
            item.start()
            self.addCleanup(item.stop)

    def test_official_vice_orb_icon_is_loaded_for_the_window(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        self.assertFalse(window.windowIcon().isNull())

    def test_workspace_builds_distinct_three_column_layout(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        self.assertEqual(window.windowTitle(), "VICE — Personal AI Workspace")
        self.assertEqual(window.conversation_list.count(), 1)
        self.assertEqual(window.model_box.currentText(), "qwen3:4b")
        self.assertIsNotNone(window.prompt)
        self.assertIsNotNone(window.send_btn)
        self.assertEqual(window.minimumWidth(), 1120)
        self.assertEqual(window.width(), 1520)
        self.assertIn("#00E5FF", window.styleSheet())
        self.assertIn("#8A6CFF", window.styleSheet())

    def test_workspace_has_one_collapsible_sidebar_and_live_four_metric_grid(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        self.assertEqual(window.sidebar.width(), 244)
        self.assertEqual(set(window.metric_labels), {"cpu", "ram", "gpu", "network"})
        window._toggle_sidebar()
        self.assertEqual(window.sidebar.width(), 76)
        self.assertTrue(window.sidebar_collapsed)
        window._toggle_sidebar()
        self.assertEqual(window.sidebar.width(), 244)
        self.assertFalse(window.sidebar_collapsed)

    def test_chats_opens_separate_panel_with_back_and_close_controls(self):
        from PySide6.QtWidgets import QPushButton
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._open_chats_panel()
        self.assertFalse(window.chat_dialog.isHidden())
        labels = {button.text() for button in window.chat_dialog.findChildren(QPushButton)}
        self.assertIn("← Back", labels)
        self.assertIn("Close", labels)
        window.chat_back_btn.click()
        self.assertTrue(window.chat_dialog.isHidden())

    def test_voice_pipeline_stages_track_live_service_state(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.busy = True
        window._refresh_pipeline_status()
        self.assertEqual(window.pipeline_labels["llm"].text(), "OLLAMA · WORKING")
        window.busy = False
        window.wake_enabled = True
        window._refresh_pipeline_status()
        self.assertEqual(window.pipeline_labels["wake"].text(), "WAKE · STARTING")

    def test_chat_back_returns_to_workspace_navigation(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.nav_buttons["▤   Chats"].setChecked(True)
        window._open_chats_panel()
        window.chat_back_btn.click()
        self.assertTrue(window.chat_dialog.isHidden())
        self.assertTrue(window.nav_buttons["◈   Workspace"].isChecked())

    def test_orb_animation_uses_lightweight_timer_and_respects_render_toggle(self):
        orb = NeuralOrbWidget()
        self.addCleanup(orb.deleteLater)
        self.assertEqual(orb._timer.interval(), 50)
        orb.set_active(True)
        self.assertEqual(orb._timer.interval(), 33)
        orb.set_active(False)
        self.assertEqual(orb._timer.interval(), 50)
        orb.set_rendering_enabled(False)
        self.assertFalse(orb._rendering_enabled)
        self.assertFalse(orb._timer.isActive())

    def test_workspace_navigation_is_exclusive_and_restores_current_chat(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        workspace = window.nav_buttons["◈   Workspace"]
        applications = window.nav_buttons["⌘   Applications"]
        self.assertTrue(workspace.isChecked())
        applications.setChecked(True)
        self.assertTrue(applications.isChecked())
        with patch("vice.pyside6_app.database.recent_messages", return_value=[
            {"role": "assistant", "content": "Restored chat"},
        ]) as recent:
            workspace.click()
        recent.assert_called_once_with(100, 7)
        self.assertTrue(workspace.isChecked())
        self.assertFalse(applications.isChecked())
        self.assertIn("Restored chat", window.transcript.document().toPlainText())

    def test_reminders_and_activity_are_available_in_their_new_locations(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)

        self.assertTrue(window.nav_buttons["⌘   Applications"].isEnabled())
        self.assertTrue(window.nav_buttons["◷   Reminders"].isEnabled())
        self.assertNotIn("▤   Activity", window.nav_buttons)

        profile_menu = window.profile_menu_button.menu()
        self.assertIsNotNone(profile_menu)
        self.assertEqual(
            [action.text() for action in profile_menu.actions() if not action.isSeparator()],
            ["Settings", "About VICE"],
        )
        settings_action = next(action for action in profile_menu.actions()
                               if action.text() == "Settings")
        settings_menu = settings_action.menu()
        self.assertIsNotNone(settings_menu)
        self.assertEqual([action.text() for action in settings_menu.actions()],
                         ["Voice", "Activity"])
        self.assertTrue(all(action.isEnabled() for action in settings_menu.actions()))
        self.assertTrue(all(action.isEnabled() for action in profile_menu.actions()))

    def test_workflows_are_inside_reminders_and_gfg_remains_in_navigation(self):
        from PySide6.QtWidgets import QTabWidget, QPushButton
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)

        self.assertNotIn("◇   Workflows", window.nav_buttons)
        self.assertTrue(window.nav_buttons["▣   GFG Classes"].isEnabled())

        captured = {}
        def capture_dialog(dialog):
            captured["dialog"] = dialog
            return 0

        with patch("vice.pyside6_app.QDialog.exec", new=capture_dialog):
            with patch("vice.pyside6_app.list_reminders", return_value=[]):
                window._open_reminders()

        dialog = captured["dialog"]
        tabs = dialog.findChild(QTabWidget)
        self.assertIsNotNone(tabs)
        self.assertEqual(tabs.count(), 2)
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())],
                         ["Reminders", "Workflows"])
        tabs.setCurrentIndex(1)
        open_manager = next(button for button in dialog.findChildren(QPushButton)
                            if button.text() == "Open workflow manager")
        with patch.object(window, "_open_workflows") as open_workflows:
            open_manager.click()
        open_workflows.assert_called_once_with()

    def test_workflow_manager_reads_persistent_stores(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.QDialog.exec", return_value=0):
            with patch("vice.pyside6_app.list_workflow_definitions", return_value=[]):
                with patch("vice.pyside6_app.list_workflows", return_value=[]):
                    with patch("vice.pyside6_app.list_pending_workflows", return_value=[]):
                        window._open_workflows()

    def test_gfg_manager_exposes_loopback_output_and_asr_preferences(self):
        from PySide6.QtWidgets import QComboBox, QPushButton
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        captured = {}

        def capture_dialog(dialog):
            captured["dialog"] = dialog
            return 0

        with patch("vice.pyside6_app.QDialog.exec", new=capture_dialog), \
             patch("vice.pyside6_app.list_gfg_schedules", return_value=[]):
            window._open_gfg_classes()

        combos = captured["dialog"].findChildren(QComboBox)
        texts = [combo.itemText(i) for combo in combos for i in range(combo.count())]
        self.assertIn("Windows default output", texts)
        self.assertIn("qwen3-asr", texts)
        self.assertIn("faster-whisper", texts)
        self.assertIn("hi", texts)
        buttons = {button.text() for button in captured["dialog"].findChildren(QPushButton)}
        self.assertIn("Find outputs", buttons)

    def test_gfg_manager_reads_saved_schedules_without_joining(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.QDialog.exec", return_value=0):
            with patch("vice.pyside6_app.list_gfg_schedules", return_value=[]):
                window._open_gfg_classes()

    def test_gfg_cancel_surfaces_wake_task_cleanup_failure(self):
        from PySide6.QtWidgets import QMessageBox, QPushButton, QTableWidget
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        schedule = {
            "id": 42, "course_name": "Python DSA",
            "class_title": "Queues - Live Class",
            "scheduled_start_utc": "2026-12-15T12:30:00+00:00",
            "display_offset": "+0530", "status": "scheduled",
        }
        captured = {}

        def capture_dialog(dialog):
            captured["dialog"] = dialog
            return 0

        with patch("vice.pyside6_app.QDialog.exec", new=capture_dialog), \
             patch("vice.pyside6_app.list_gfg_schedules", return_value=[schedule]), \
             patch("vice.pyside6_app.gfg_wake_task_status", return_value={"registered": True}), \
             patch("vice.pyside6_app.cancel_gfg_schedule", return_value=True) as cancel_schedule, \
             patch("vice.pyside6_app.remove_gfg_wake_task", side_effect=OSError("access denied")), \
             patch("vice.pyside6_app.QMessageBox.warning") as warning:
            window._open_gfg_classes()
            dialog = captured["dialog"]
            table = dialog.findChild(QTableWidget)
            table.selectRow(0)
            cancel_button = next(
                button for button in dialog.findChildren(QPushButton)
                if button.text() == "Cancel selected"
            )
            cancel_button.click()

        cancel_schedule.assert_called_once_with(42)
        warning.assert_called_once()
        self.assertEqual(warning.call_args.args[1], "Class cancelled; wake task remains")
        self.assertIn("Windows could not remove its wake task", warning.call_args.args[2])

    def test_wake_word_startup_failure_restores_button_state(self):
        from PySide6.QtWidgets import QPushButton
        from types import SimpleNamespace
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        captured = {}

        class FailingListener:
            is_alive = False
            def __init__(self, *_args, **_kwargs):
                pass
            def start(self, _on_wake, on_error=None, **_kwargs):
                if on_error:
                    on_error("test microphone startup failure")
            def stop(self):
                pass

        def capture_dialog(dialog):
            # Keep the dialog hidden: QDialog.exec is mocked, so showing it and
            # pumping the native Qt event loop here can crash the offscreen
            # Windows runner. The startup error signal is synchronous in this
            # test and can be asserted without processing GUI events.
            captured["dialog"] = dialog
            return 0

        with patch("vice.pyside6_app.QDialog.exec", new=capture_dialog), \
             patch.object(window.pool, "start"), \
             patch("vice.pyside6_app.WakeWordListener", FailingListener):
            window._open_voice_devices()
            dialog = captured["dialog"]
            wake_button = next(
                button for button in dialog.findChildren(QPushButton)
                if button.text() == "Enable wake word"
            )
            wake_button.click()

        self.assertFalse(window.wake_enabled)
        self.assertEqual(wake_button.text(), "Enable wake word")
        self.assertIn("Wake-word error:", next(
            label.text() for label in dialog.findChildren(__import__(
                "PySide6.QtWidgets", fromlist=["QLabel"]
            ).QLabel) if label.text().startswith("Wake-word error:")
        ))

    def test_voice_selector_keeps_windows_default_and_stable_device_choices(self):
        from PySide6.QtWidgets import QComboBox

        combo = QComboBox()
        found = [
            {"selector": "coreaudio-stable:headset", "label": "Bluetooth headset — WASAPI"},
            {"selector": "coreaudio-stable:laptop", "label": "Laptop microphone — WASAPI"},
        ]
        _populate_voice_device_selector(combo, found, "default")
        self.assertEqual(combo.itemData(0), "default")
        self.assertIn("Windows default microphone", combo.itemText(0))
        self.assertEqual(combo.currentData(), "default")
        self.assertEqual(combo.count(), 3)

        _populate_voice_device_selector(combo, found, "coreaudio-stable:headset")
        self.assertEqual(combo.currentData(), "coreaudio-stable:headset")

        _populate_voice_device_selector(combo, found, "coreaudio-endpoint:removed")
        self.assertEqual(combo.currentData(), "default")

    def test_voice_and_devices_are_available_under_profile_settings(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)

        self.assertNotIn("⌁   Voice & devices", window.nav_buttons)
        self.assertIsNotNone(window.voice_manager)
        self.assertIsNotNone(window.speech)

        profile_menu = window.profile_menu_button.menu()
        settings_action = next(action for action in profile_menu.actions()
                               if action.text() == "Settings")
        voice_action = next(action for action in settings_action.menu().actions()
                            if action.text() == "Voice")
        with patch.object(window, "_open_voice_devices") as open_voice:
            voice_action.trigger()
        open_voice.assert_called_once_with()

    def test_emergency_stop_blocks_actions_and_stops_voice_services(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._voice_capture_cancel = Mock()
        window._active_action_cancel = Mock()
        window.wake_listener = Mock()
        window.speech = Mock()
        with patch("vice.pyside6_app.QMessageBox.warning"):
            window._emergency_stop()
        self.assertTrue(window.policy.emergency_stopped)
        window._voice_capture_cancel.set.assert_called_once()
        window._active_action_cancel.set.assert_called_once()
        window.wake_listener.stop.assert_called_once()
        window.speech.stop.assert_called_once()
        self.assertTrue(window.resume_actions_btn.isEnabled())

    def test_workspace_shutdown_stops_voice_services_and_capture(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        window._voice_capture_cancel = Mock()
        window.wake_listener = Mock()
        window.wake_listener.is_alive = True
        window.speech = Mock()
        window.close()
        window._voice_capture_cancel.set.assert_called_once()
        window.wake_listener.stop.assert_called_once()
        window.speech.shutdown.assert_called_once()

    def test_reminder_and_activity_panels_load_from_existing_services(self):
        from PySide6.QtWidgets import QDialog
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.QDialog.exec", return_value=0):
            with patch("vice.pyside6_app.list_reminders", return_value=[]):
                window._open_reminders()
            with patch("vice.database.list_audit_events", return_value=[]):
                window._open_activity()


    def test_dashboard_renders_neural_orb_and_real_quick_access(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        self.assertIsNotNone(window.orb)
        self.assertEqual(window.orb_status.text(), "Standing by • Type a message")
        self.assertEqual(window.orb.minimumHeight(), 300)
        self.assertEqual(window.orb.maximumHeight(), 460)
        self.assertFalse(window.orb._timer.isActive())
        window.show()
        QApplication.processEvents()
        self.assertFalse(window.orb._timer.isActive())
        window.hide()
        QApplication.processEvents()
        self.assertFalse(window.orb._timer.isActive())

    def test_conversation_search_filters_history_without_deleting_items(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        with patch("vice.pyside6_app.database.list_conversations", return_value=[
            {"id": 7, "display_title": "Python notes"},
            {"id": 8, "display_title": "Project planning"},
        ]):
            window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.conversation_search.setText("python")
        self.assertFalse(window.conversation_list.item(0).isHidden())
        self.assertTrue(window.conversation_list.item(1).isHidden())
        self.assertEqual(window.conversation_list.count(), 2)

    def test_rename_conversation_uses_existing_database_service(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.QInputDialog.getText", return_value=("Renamed chat", True)):
            with patch("vice.pyside6_app.database.rename_conversation", return_value=True) as rename:
                window._rename_conversation(7, "Old title")
        rename.assert_called_once_with(7, "Renamed chat")

    def test_delete_active_conversation_creates_a_fresh_chat(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.QMessageBox.question", return_value=__import__(
            "PySide6.QtWidgets", fromlist=["QMessageBox"]
        ).QMessageBox.StandardButton.Yes):
            with patch("vice.pyside6_app.database.delete_conversation", return_value=True) as delete:
                with patch("vice.pyside6_app.database.create_conversation", return_value=8) as create:
                    window._delete_conversation(7)
        delete.assert_called_once_with(7)
        create.assert_called_once()
        self.assertEqual(window.conversation_id, 8)

    def test_assistant_markdown_is_rendered_and_user_text_is_literal(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "# Do not render this as a heading <script>alert(1)</script>"},
            {"role": "assistant", "content": "# Answer\n\n- first item\n- second item\n\n<script>alert('x')</script>"},
        ]
        window._render_transcript()
        rendered = window.transcript.document().toHtml()
        self.assertIn("YOU", rendered)
        self.assertIn("VICE", rendered)
        self.assertIn("# Do not render this as a heading", rendered)
        self.assertIn("Answer", rendered)
        self.assertIn("first item", rendered)
        self.assertIn("<h4", rendered.lower())
        self.assertIn("<h1", rendered.lower())
        self.assertNotIn("<script", rendered.lower())
        self.assertIn("&lt;script&gt;", rendered.lower())

    def test_copy_latest_response_copies_assistant_text_to_clipboard(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Latest **answer**"},
        ]
        window._copy_latest_response()
        self.assertEqual(QApplication.clipboard().text(), "Latest **answer**")
        self.assertEqual(window.status_label.text(), "●  RESPONSE COPIED")

    def test_streaming_updates_only_the_pending_assistant_message(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "Explain"},
            {"role": "assistant", "content": ""},
        ]
        window._answer_parts = []
        window._on_chunk("**hello**")
        self.assertEqual(window._visible_messages[0]["content"], "Explain")
        self.assertEqual(window._visible_messages[1]["content"], "**hello**")
        self.assertIn("hello", window.transcript.document().toPlainText())

    def test_new_conversation_uses_existing_database_api(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        with patch("vice.pyside6_app.database.create_conversation", return_value=8) as create:
            with patch("vice.pyside6_app.database.recent_messages", return_value=[]):
                window = ViceWindow(config=self.config, client=client)
                self.addCleanup(window.close)
                window._new_conversation()
                create.assert_called_once()
                self.assertEqual(window.conversation_id, 8)



    def test_markdown_browser_blocks_remote_and_file_resources(self):
        browser = SafeMarkdownBrowser()
        self.addCleanup(browser.deleteLater)
        self.assertIsNone(browser.loadResource(2, QUrl("https://example.invalid/pixel.png")))
        self.assertIsNone(browser.loadResource(2, QUrl("file:///C:/Windows/win.ini")))
        self.assertIsNone(browser.loadResource(2, QUrl("data:text/html,hello")))

    def test_stop_generation_cancels_stream_and_restores_controls(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        task = Mock()
        window._active_chat_task = task
        window.busy = True
        window.stop_btn.setVisible(True)
        window.stop_btn.setEnabled(True)
        window._stop_generation()
        task.cancel.assert_called_once()
        self.assertFalse(window.stop_btn.isEnabled())
        window._finish_request()
        self.assertTrue(window.send_btn.isEnabled())
        self.assertTrue(window.new_chat_btn.isEnabled())
        self.assertTrue(window.conversation_list.isEnabled())
        self.assertTrue(window.model_box.isEnabled())
        self.assertTrue(window.mode_box.isEnabled())
        self.assertTrue(window.stop_btn.isHidden())


    def test_chat_task_closes_active_http_response_when_cancelled(self):
        task = _ChatTask(Mock(), [], "system", False)
        response = Mock()
        task._set_response(response)
        task.cancel()
        self.assertTrue(task.cancel_event.is_set())
        response.close.assert_called_once()

    def test_new_conversation_is_blocked_while_streaming(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.busy = True
        with patch("vice.pyside6_app.database.create_conversation") as create:
            window._new_conversation()
        create.assert_not_called()
        self.assertEqual(window.conversation_id, 7)


    def test_empty_pending_assistant_message_renders_without_glitch(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": ""},
        ]
        window._render_transcript()
        rendered = window.transcript.document().toHtml()
        self.assertIn("YOU", rendered)
        self.assertIn("VICE", rendered)
        self.assertNotIn("None", rendered)

    def test_conversation_reload_renders_messages_from_existing_store(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        messages = [
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
        ]
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.database.recent_messages", return_value=messages) as recent:
            window._load_conversation(8)
        recent.assert_called_once_with(100, 8)
        self.assertEqual(window.conversation_id, 8)
        self.assertEqual(window._visible_messages, messages)
        self.assertIn("Earlier answer", window.transcript.document().toPlainText())

    def test_failed_request_replaces_pending_response_and_restores_controls(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "Explain"},
            {"role": "assistant", "content": "partial"},
        ]
        window.busy = True
        window.send_btn.setEnabled(False)
        window.new_chat_btn.setEnabled(False)
        window.conversation_list.setEnabled(False)
        window.model_box.setEnabled(False)
        window.mode_box.setEnabled(False)
        window.stop_btn.setVisible(True)
        window.stop_btn.setEnabled(True)
        window._on_failed("Ollama is unavailable")
        self.assertIn("Unable to complete the request", window._visible_messages[-1]["content"])
        self.assertIn("Ollama is unavailable", window._visible_messages[-1]["content"])
        self.assertFalse(window.busy)
        self.assertTrue(window.send_btn.isEnabled())
        self.assertTrue(window.new_chat_btn.isEnabled())
        self.assertTrue(window.conversation_list.isEnabled())
        self.assertTrue(window.model_box.isEnabled())
        self.assertTrue(window.mode_box.isEnabled())
        self.assertTrue(window.stop_btn.isHidden())

    def test_finished_response_persists_once_and_updates_pending_message(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [
            {"role": "user", "content": "Explain"},
            {"role": "assistant", "content": ""},
        ]
        with patch("vice.pyside6_app.database.add_message") as add:
            window._on_finished("Complete answer")
        add.assert_called_once_with("assistant", "Complete answer", 7)
        self.assertEqual(window._visible_messages[-1]["content"], "Complete answer")
        self.assertFalse(window.busy)
        self.assertTrue(window.send_btn.isEnabled())

    def test_send_enters_generation_state_and_disables_conflicting_controls(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.prompt.setText("Explain this")
        start = Mock()
        window.pool = type("Pool", (), {"start": start})()
        with patch("vice.pyside6_app.database.add_message"), \
             patch("vice.pyside6_app.database.recent_messages", return_value=[
                 {"role": "user", "content": "Explain this"}
             ]), \
             patch("vice.pyside6_app.select_model_for_request", return_value="qwen3:4b"), \
             patch("vice.pyside6_app.should_use_think", return_value=False):
            window._send()
        start.assert_called_once()
        self.assertTrue(window.busy)
        self.assertFalse(window.send_btn.isEnabled())
        self.assertFalse(window.new_chat_btn.isEnabled())
        self.assertFalse(window.conversation_list.isEnabled())
        self.assertFalse(window.model_box.isEnabled())
        self.assertFalse(window.mode_box.isEnabled())
        self.assertFalse(window.stop_btn.isHidden())
        window._finish_request()
        self.assertFalse(window.busy)
        self.assertTrue(window.send_btn.isEnabled())


    def test_empty_finished_response_becomes_an_explicit_retry_message(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._visible_messages = [{"role": "assistant", "content": ""}]
        with patch("vice.pyside6_app.database.add_message") as add:
            window._on_finished("   ")
        self.assertIn("returned an empty response", window._visible_messages[-1]["content"])
        add.assert_called_once_with("assistant", window._visible_messages[-1]["content"], 7)
        self.assertFalse(window.busy)

    def test_generated_answer_remains_visible_if_history_persistence_fails(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.busy = True
        window._visible_messages = [{"role": "assistant", "content": ""}]
        with patch("vice.pyside6_app.database.add_message", side_effect=OSError("database locked")):
            window._on_finished("Useful answer")
        self.assertIn("Useful answer", window._visible_messages[-1]["content"])
        self.assertIn("could not be saved", window._visible_messages[-1]["content"])
        self.assertFalse(window.busy)
        self.assertTrue(window.send_btn.isEnabled())

    def test_user_message_save_failure_does_not_leave_ui_busy(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.prompt.setText("Do not lose this message")
        with patch("vice.pyside6_app.database.add_message", side_effect=OSError("database locked")):
            window._send()
        self.assertFalse(window.busy)
        self.assertIn("Do not lose this message", window._visible_messages[0]["content"])
        self.assertIn("Unable to save this message locally", window._visible_messages[-1]["content"])
        self.assertTrue(window.send_btn.isEnabled())

    def test_async_model_refresh_does_not_reenable_selector_during_generation(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.busy = True
        window.model_box.setEnabled(False)
        window._on_models_loaded({"qwen3:4b", "qwen3:8b"})
        self.assertFalse(window.model_box.isEnabled())


    def test_closing_workspace_cancels_active_local_generation(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        task = Mock()
        window._active_chat_task = task
        window.close()
        task.cancel.assert_called_once()
        self.assertIsNone(window._active_chat_task)

    def test_capability_question_is_answered_without_calling_ollama(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        pool = Mock()
        window.pool = pool
        with patch("vice.pyside6_app.database.add_message"):
            window.prompt.setText("Do you use the microphone?")
            window._send()
        pool.start.assert_not_called()
        answer = window._visible_messages[-1]["content"]
        self.assertIn("RUNTIME CAPABILITY FACTS", answer)
        self.assertIn("Microphone input:", answer)
        self.assertFalse(window.busy)

    def test_capability_question_fails_closed_when_runtime_state_is_unavailable(self):
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        pool = Mock()
        window.pool = pool
        with patch("vice.pyside6_app.database.add_message"), \
             patch("vice.pyside6_app.build_runtime_capability_context", side_effect=RuntimeError("device query failed")):
            window.prompt.setText("Are you listening?")
            window._send()
        pool.start.assert_not_called()
        self.assertIn("can't verify VICE's current device", window._visible_messages[-1]["content"])
        self.assertFalse(window.busy)

    def test_capability_answer_reflects_live_wake_word_and_emergency_state(self):
        from types import SimpleNamespace
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window.wake_enabled = True
        window.wake_listener = SimpleNamespace(
            is_alive=True, listening=True, stop_requested=False
        )
        context = window._runtime_capability_context()
        self.assertIn("Wake-word listener is actively capturing", context)
        self.assertIn("not yet migrated to this interface", context)
        window.policy.stop()
        stopped = window._runtime_capability_context()
        self.assertIn("Emergency Stop is active", stopped)
        self.assertIn("new approved actions are blocked", stopped)

    def test_natural_language_gfg_schedule_requires_confirmation_and_saves_exact_time(self):
        from unittest.mock import call
        from PySide6.QtWidgets import QMessageBox
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        pool = Mock()
        window.pool = pool
        parsed = {"course": "Python DSA", "class_title": "Graph Traversal", "schedule": "2026-12-15T18:00:00+05:30"}
        schedule = {"due_at": "2026-12-15T18:00:00+05:30", "local_display": "15 Dec 2026 6:00 PM", "timezone": "Asia/Kolkata"}
        with patch("vice.pyside6_app.database.add_message"), \
             patch("vice.pyside6_app.is_gfg_schedule_request", return_value=True), \
             patch("vice.pyside6_app.parse_natural_gfg_schedule", return_value=parsed), \
             patch("vice.pyside6_app.parse_schedule", return_value=schedule), \
             patch("vice.pyside6_app.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes), \
             patch("vice.pyside6_app.schedule_gfg_class", return_value=91) as save_schedule:
            window.prompt.setText("Schedule my GFG class for Graph Traversal")
            window._send()
        save_schedule.assert_called_once_with("Python DSA", "Graph Traversal", "2026-12-15T18:00:00+05:30")
        pool.start.assert_not_called()
        self.assertIn("GFG class schedule #91 saved", window._visible_messages[-1]["content"])
        self.assertFalse(window.config.get("gfg_auto_join_enabled", False))
        self.assertFalse(window.config.get("gfg_class_audio_opted_in", False))
        self.assertFalse(window.busy)

    def test_natural_language_gfg_schedule_does_not_save_when_confirmation_declined(self):
        from PySide6.QtWidgets import QMessageBox
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        with patch("vice.pyside6_app.database.add_message"), \
             patch("vice.pyside6_app.is_gfg_schedule_request", return_value=True), \
             patch("vice.pyside6_app.parse_natural_gfg_schedule", return_value={
                 "course": "Python DSA", "class_title": "Graph Traversal",
                 "schedule": "2026-12-15T18:00:00+05:30",
             }), \
             patch("vice.pyside6_app.parse_schedule", return_value={
                 "due_at": "2026-12-15T18:00:00+05:30",
                 "local_display": "15 Dec 2026 6:00 PM", "timezone": "Asia/Kolkata",
             }), \
             patch("vice.pyside6_app.QMessageBox.question", return_value=QMessageBox.StandardButton.No), \
             patch("vice.pyside6_app.schedule_gfg_class") as save_schedule:
            window.prompt.setText("Schedule my GFG class")
            window._send()
        save_schedule.assert_not_called()
        self.assertIn("was not saved", window._visible_messages[-1]["content"])
        self.assertFalse(window.busy)

    def test_action_requests_are_routed_to_task_interpreter_worker(self):
        from types import SimpleNamespace
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        task = SimpleNamespace(signals=SimpleNamespace(result=Mock(), failed=Mock()))
        pool = Mock()
        window.pool = pool
        with patch("vice.pyside6_app.looks_like_action_request", return_value=True), \
             patch("vice.pyside6_app._TaskInterpretationTask", return_value=task) as task_type, \
             patch("vice.pyside6_app.database.add_message"):
            window.prompt.setText("open Notepad")
            window._send()
        task_type.assert_called_once_with(client, "open Notepad")
        pool.start.assert_called_once_with(task)
        self.assertTrue(window.busy)
        self.assertIs(window._active_task_interpretation, task)
        self.assertFalse(window.model_box.isEnabled())

    def test_direct_app_proposal_still_consumes_policy_and_skips_second_prompt(self):
        from vice.task_planner import TaskStep
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._task_apps = {"Notepad": ["notepad.exe"]}
        with patch("vice.policy.database.log_event"):
            proposal, title, description = window._prepare_task_proposal(
                TaskStep("open_app", "Notepad")
            )
        self.assertEqual(proposal.operation, "open_application")
        self.assertEqual(title, "Open application")
        self.assertIn("Notepad", description)
        from vice.permission_policy import requires_confirmation
        self.assertFalse(requires_confirmation(
            proposal.operation, explicitly_requested=True
        ))

    def test_file_mutation_proposal_requires_explicit_confirmation(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from vice.task_planner import TaskStep
        from vice.permission_policy import requires_confirmation
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        with TemporaryDirectory() as folder:
            source = Path(folder) / "notes.txt"
            source.write_text("keep me", encoding="utf-8")
            config = dict(self.config, search_roots=[folder])
            window = ViceWindow(config=config, client=client)
            self.addCleanup(window.close)
            with patch("vice.policy.database.log_event"):
                proposal, _, _ = window._prepare_task_proposal(
                    TaskStep("rename_file", str(source), "renamed.txt")
                )
            self.assertEqual(proposal.operation, "rename_file")
            self.assertTrue(requires_confirmation(
                proposal.operation, explicitly_requested=True
            ))
            self.assertTrue(source.exists())
            self.assertFalse((Path(folder) / "renamed.txt").exists())

    def test_unverified_app_launch_stops_remaining_plan_steps(self):
        from vice.task_planner import TaskStep
        client = type("Client", (), {
            "model": "qwen3:4b",
            "available_models": lambda _self: {"qwen3:4b"},
        })()
        window = ViceWindow(config=self.config, client=client)
        self.addCleanup(window.close)
        window._task_workflow_id = 42
        window._task_steps = [
            TaskStep("open_app", "Notepad"),
            TaskStep("open_app", "Calculator"),
        ]
        window._task_index = 0
        window._visible_messages = [{"role": "assistant", "content": ""}]
        with patch("vice.pyside6_app.launch_result_is_process_verified", return_value=False), \
             patch("vice.pyside6_app.record_step") as record, \
             patch("vice.pyside6_app.finish_workflow") as finish, \
             patch("vice.pyside6_app.database.add_message"):
            window._on_task_action_result(
                TaskStep("open_app", "Notepad"), "Notepad",
                "Windows accepted the launch request but process is not verified",
            )
        record.assert_called_once()
        finish.assert_called_once_with(
            42, "needs_attention",
            "The launch request was accepted, but the target process was not independently verified.",
        )
        self.assertEqual(window._task_steps, [])
        self.assertFalse(window.busy)

if __name__ == "__main__":
    unittest.main()
