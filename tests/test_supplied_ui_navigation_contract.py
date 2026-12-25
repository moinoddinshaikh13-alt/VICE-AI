from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vice" / "supplied_ui" / "main_window.py"
MAIN_SOURCE = ROOT / "vice" / "supplied_ui" / "main.py"
RECOVERY_SOURCE = ROOT / "vice" / "supplied_ui" / "database_recovery.py"


class SuppliedUINavigationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")
        cls.main_source = MAIN_SOURCE.read_text(encoding="utf-8")
        cls.recovery_source = RECOVERY_SOURCE.read_text(encoding="utf-8")

    def test_every_workspace_is_registered_under_a_stable_key(self):
        expected = {
            "voice", "chats", "applications", "connectors", "skills",
            "reminders", "profile", "personalization", "settings", "tools",
        }
        registered = set(re.findall(r'_register_page\("([a-z_]+)"', self.source))
        # Connectors and Skills share a page factory and are registered using page_key.
        self.assertEqual(registered | {"connectors", "skills"}, expected)
        self.assertIn('self._register_page(page_key, page)', self.source)
        self.assertIn('"connectors",\n            "Connectors"', self.source)
        self.assertIn('self._register_page("skills", page)', self.source)
        self.assertIn('tabs.addTab(self._build_browser_workspace(), "Browser Automation")', self.source)
        self.assertIn('tabs.addTab(self._build_document_workspace(), "Document Generator")', self.source)


    def test_tools_workspace_exposes_encrypted_first_data_protection(self):
        self.assertIn('tabs.addTab(backup_page, "Data Protection")', self.source)
        self.assertIn('QPushButton("Create encrypted backup")', self.source)
        self.assertIn('self.backup_create_legacy_btn.setEnabled(False)', self.source)
        self.assertIn('lambda: create_encrypted_backup(None, passphrase)', self.source)
        self.assertIn('lambda: create_backup(None, allow_plaintext=True)', self.source)
        self.assertIn('pre_restore_passphrase=passphrase', self.source)
        self.assertIn('self._start_background_job(job_id, callback)', self.source)
        self.assertIn('active_inference or active_background or active_voice_capture or active_browser or active_document', self.source)

    def test_data_protection_exposes_read_only_managed_storage_inventory(self):
        self.assertIn('from vice.privacy_storage import storage_inventory, delete_storage_category', self.source)
        self.assertIn('QPushButton("Refresh local storage inventory")', self.source)
        self.assertIn('self.storage_inventory_refresh_btn.clicked.connect(self._refresh_storage_inventory)', self.source)
        self.assertIn('def _refresh_storage_inventory(self):', self.source)
        self.assertIn('self._start_background_job("storage_inventory", storage_inventory)', self.source)
        self.assertIn('def _render_storage_inventory(self, inventory):', self.source)
        self.assertIn('elif job_id == "storage_inventory":', self.source)
        self.assertIn('Read-only inventory — file contents were not opened.', self.source)
        self.assertIn('Shared Hugging Face/Ollama model caches', self.source)
        self.assertIn('are never removed by VICE cleanup.', self.source)
        self.assertIn('if item.get("truncated")', self.source)

    def test_data_protection_exposes_confirmed_cleanup_for_vice_owned_files_only(self):
        self.assertIn('from vice.privacy_storage import storage_inventory, delete_storage_category', self.source)
        self.assertIn('QPushButton("Delete selected local files")', self.source)
        self.assertIn('def _delete_selected_managed_storage(self):', self.source)
        self.assertIn('delete_storage_category(selected)', self.source)
        self.assertIn('Your existing browser tabs and sign-in sessions stay in Chrome / Edge', self.source)
        self.assertNotIn('VICE\'s isolated browser profile', self.source)
        self.assertIn('elif job_id == "storage_delete":', self.source)
        self.assertIn('Do not delete them unless you have verified another recovery path.', self.source)

    def test_chat_data_deletion_clears_live_ui_and_summary_cache(self):
        delete_handler = self.source.split(
            '    def _delete_selected_privacy_data(self):', 1
        )[1].split('    def _refresh_privacy_data_inventory(self):', 1)[0]
        self.assertIn('category == "chat" and self._inference_workers', delete_handler)
        completion = self.source.split('elif job_id == "privacy_delete":', 1)[1].split('elif job_id == "models":', 1)[0]
        self.assertIn('cache.clear()', completion)
        self.assertIn('self.chats = load_chats()', completion)
        self.assertIn('self._render_recent_chats()', completion)
        self.assertIn('self._load_active_chat()', completion)

    def test_data_protection_exposes_confirmed_category_scoped_database_deletion(self):
        self.assertIn('self.privacy_category_combo = QComboBox()', self.source)
        for category in (
            '"chat"', '"memories"', '"tasks"', '"reminders"',
            '"device-history"', '"notifications"', '"audit"',
        ):
            with self.subTest(category=category):
                self.assertIn(category, self.source)
        self.assertIn('QPushButton("Refresh database inventory")', self.source)
        self.assertIn('QPushButton("Delete selected data")', self.source)
        self.assertIn('def _refresh_privacy_data_inventory(self):', self.source)
        self.assertIn('database.data_inventory', self.source)
        self.assertIn('def _delete_selected_privacy_data(self):', self.source)
        self.assertIn('database.delete_data(selected)', self.source)
        self.assertIn('QMessageBox.StandardButton.Cancel', self.source)
        self.assertIn('This permanently deletes all VICE database records in:', self.source)
        self.assertIn('Paired devices must be revoked through the authenticated companion unpair flow', self.source)
        self.assertNotIn('("Paired devices and replay nonces", "paired-devices")', self.source)
        self.assertIn('elif job_id == "privacy_delete":', self.source)
        self.assertIn('elif job_id == "privacy_inventory":', self.source)

    def test_data_protection_exposes_explicit_sqlcipher_migration_and_separate_recovery(self):
        self.assertIn('QPushButton("Enable SQLCipher encryption")', self.source)
        self.assertIn('self.database_encryption_btn.clicked.connect(self._enable_database_encryption_from_ui)', self.source)
        self.assertIn('QFileDialog.getSaveFileName(', self.source)
        self.assertIn('label="Recovery passphrase"', self.source)
        self.assertIn('Close every other VICE instance before continuing.', self.source)
        self.assertIn('lambda: enable_database_encryption(', self.source)
        self.assertIn('"database_encryption_migration"', self.source)
        self.assertIn('QPushButton("Rotate encryption key")', self.source)
        self.assertIn('QPushButton("Recover missing key")', self.source)
        self.assertIn('self._rotate_database_key_from_ui', self.source)
        self.assertIn('self._recover_database_key_from_ui', self.source)
        self.assertIn('"database_key_rotation"', self.source)
        self.assertIn('"database_key_recovery"', self.source)
        self.assertIn('def _refresh_database_protection_status(self):', self.source)
        self.assertIn('Do not delete any generated ', self.source)
        self.assertIn('backup or recovery file', self.source)

    def test_missing_database_key_is_recovered_before_main_window_database_access(self):
        self.assertIn("database_protection_status()", self.main_source)
        self.assertIn('{"key_missing", "key_invalid_or_database_corrupt"}', self.main_source)
        self.assertIn("DatabaseRecoveryDialog(", self.main_source)
        self.assertIn("recover_pending_key_rotation", self.main_source)
        self.assertLess(
            self.main_source.index("database_protection_status()"),
            self.main_source.index("window = ViceMainWindow()"),
        )
        self.assertIn("recover_database_master_key(", self.recovery_source)
        self.assertIn("replace_invalid_key=self.replace_invalid_key", self.recovery_source)
        self.assertIn("FunctionWorker(", self.recovery_source)
        self.assertIn("if self._worker is not None:", self.recovery_source)

    def test_applications_page_declares_its_widget_before_building_layout(self):
        applications = self.source.split(
            "    def _build_applications_page(self):", 1
        )[1].split("    def _build_connectors_page(self):", 1)[0]
        self.assertRegex(applications, r"(?m)^        page = QWidget\(\)$")
        self.assertIn("lay = QVBoxLayout(page)", applications)
        self.assertNotIn(
            "Gaming Mode.\\n        page = QWidget()",
            applications,
        )

    def test_skills_workspaces_use_real_worker_services_and_approval_controls(self):
        self.assertIn("BrowserTaskWorker", self.source)
        self.assertIn("DocumentTaskWorker", self.source)
        self.assertIn('self.browser_approve_btn.clicked.connect(self._approve_browser_action)', self.source)
        self.assertIn('self.document_approve_btn.clicked.connect(self._approve_document_read)', self.source)
        self.assertIn('self.document_open_folder_btn.clicked.connect(self._open_document_export_folder)', self.source)
        self.assertIn('source extraction reached a safety limit', self.source)
        self.assertIn('source extraction was truncated', self.source)
        self.assertIn('self.browser_worker.emergency_stop()', self.source)
        self.assertIn('self.browser_worker.resume_actions()', self.source)

    def test_navigation_uses_actual_registered_indexes_not_hardcoded_positions(self):
        nav = self.source.split('    def _navigate(self, key: str):', 1)[1].split('\n    def ', 1)[0]
        self.assertIn('index = self.page_indices.get(key)', nav)
        self.assertIn('self.stack.setCurrentIndex(index)', nav)
        self.assertNotRegex(nav, r'"(?:voice|chats|applications|connectors|skills|reminders|profile|personalization|settings|tools)"\s*:\s*\d+')

    def test_sidebar_and_mode_controls_are_responsive_and_orb_status_wraps(self):
        self.assertIn('self.left_sidebar.setMinimumWidth(70)', self.source)
        self.assertIn('self.right_sidebar.setMinimumWidth(230)', self.source)
        self.assertIn('right_scroll.setWidgetResizable(True)', self.source)
        self.assertIn('right_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)', self.source)
        self.assertIn('mode_bar.setMinimumWidth(0)', self.source)
        self.assertIn('self.voice_status_lbl.setWordWrap(True)', self.source)
        self.assertNotIn('self.voice_status_lbl.setMaximumHeight(44)', self.source)

    def test_all_profile_and_utility_destinations_have_distinct_builders(self):
        for key, builder in {
            "reminders": "_build_reminders_page",
            "profile": "_build_profile_page",
            "personalization": "_build_personalization_page",
            "settings": "_build_settings_page",
            "tools": "_build_tools_page",
        }.items():
            self.assertIn(f'self._register_page("{key}",', self.source)
            self.assertIn(f'self.{builder}()', self.source)

    def test_duplicate_registration_is_rejected(self):
        self.assertIn('if key in self.page_indices:', self.source)
        self.assertIn('Duplicate VICE workspace registration', self.source)

    def test_navigation_remains_scrollable_when_window_is_short(self):
        self.assertIn('nav_scroll = QScrollArea()', self.source)
        self.assertIn('nav_scroll.setWidgetResizable(True)', self.source)
        self.assertIn('nav_lay.addWidget(btn)', self.source)

    def test_emergency_stop_cancels_voice_and_chat_dictation_workers(self):
        stop = self.source.split('    def _emergency_stop(self):', 1)[1].split('    def _resume_actions', 1)[0]
        self.assertIn('self._stop_capture_worker(self.speech_worker)', stop)
        self.assertIn('self._stop_capture_worker(self.chat_speech_worker)', stop)
        self.assertIn('self.wake_worker.wait(4000)', stop)
        self.assertIn('self.broker.emergency_stop()', stop)

    def test_shutdown_cancels_and_joins_inference_and_all_background_workers(self):
        close = self.source.split('    def closeEvent(self, event):', 1)[1]
        self.assertIn('self._stop_generation()', close)
        self.assertIn('self._request_generation += 1', close)
        self.assertIn('self.broker.shutdown()', close)
        self.assertIn("for worker in tuple(self._inference_workers):", close)
        self.assertIn('self._stop_and_wait_for_worker(worker, "model inference", 10000)', close)
        self.assertIn('("speech_worker", "voice capture")', close)
        self.assertIn('("chat_speech_worker", "chat speech capture")', close)
        self.assertIn('if not worker.wait(int(timeout_ms))', self.source)
        self.assertIn('event.ignore()', close)
        self.assertIn('self.tts.shutdown()', close)

    def test_chat_and_voice_use_live_streaming_and_stop_controls(self):
        self.assertIn("streamed = Signal(int, str)", self.source)
        self.assertIn("worker.streamed.connect(self._on_stream_chunk)", self.source)
        self.assertIn("self._active_stream_label = self._add_bubble(self.chat_stream_lay, \"assistant\", \"\", \"VICE\")", self.source)
        self.assertIn("self._active_stream_label = self._add_bubble(self.voice_stream_lay, \"assistant\", \"\", \"VICE\")", self.source)
        self.assertIn('self.chat_stop_btn.clicked.connect(self._stop_generation)', self.source)
        self.assertIn('self.voice_stop_btn.clicked.connect(self._stop_generation)', self.source)
        self.assertIn("self.ollama.cancel_generation()", self.source)
        self.assertIn("msg_lbl.setTextFormat(Qt.TextFormat.PlainText)", self.source)
        self.assertIn("self._active_stream_label = None\n        self._clear_layout(self.voice_stream_lay)", self.source)
        self.assertIn("self._active_stream_label = None\n        self._clear_layout(self.chat_stream_lay)", self.source)
        self.assertIn("self._stop_generation()\n        self._request_generation += 1", self.source)

    def test_emergency_stop_invalidates_active_chat_and_voice_results(self):
        source = self.source
        self.assertIn("self._request_generation += 1", source)
        self.assertIn("request_generation == self._request_generation", source)
        self.assertIn("This request was cancelled by Emergency Stop. No action was taken.", source)

    def test_busy_or_paused_voice_transcription_is_preserved_for_retry(self):
        preserve = self.source.split("def _preserve_voice_request", 1)[1].split("def _execute_voice_command", 1)[0]
        execute = self.source.split("def _execute_voice_command", 1)[1].split("def _activate_desktop_mode", 1)[0]
        self.assertIn("self.voice_input.setText", preserve)
        self.assertIn("self._preserve_voice_request(text)", execute)
        self.assertIn("recognized voice request has been preserved", execute)

    def test_emergency_stop_chat_message_is_visible_and_input_is_preserved(self):
        send = self.source.split("def _send_chat_message(self):", 1)[1].split("\n    def ", 1)[0]
        stopped = send.split("if self.broker.stopped:", 1)[1].split("if self._model_switch_pending:", 1)[0]
        self.assertIn("Emergency Stop is on. Press Resume to continue.", stopped)
        self.assertIn("Your message has been kept.", stopped)
        self.assertNotIn("self.chat_input.clear()", stopped)

    def test_legacy_pyside6_chat_uses_shared_bounded_context_and_configured_num_ctx(self):
        source = (ROOT / "vice" / "pyside6_app.py").read_text(encoding="utf-8")
        self.assertIn("build_conversation_context(", source)
        self.assertIn("max_messages=24", source)
        self.assertIn("num_ctx=self.config.get(\"num_ctx\", 8192)", source)
        self.assertIn("context_token_budget", source)

    def test_busy_voice_request_is_preserved_instead_of_dropped(self):
        execute = self.source.split("def _execute_voice_command(self, text: str):", 1)[1].split(
            "def _finish_voice_request", 1
        )[0]
        self.assertIn("if self.active_inference and self.active_inference.isRunning():", execute)
        self.assertIn("self._preserve_voice_request(text)", execute)
        self.assertIn("Your recognized voice request has been preserved", execute)

    def test_chat_and_voice_use_the_same_active_chat_message_history(self):
        voice = self.source.split("def _execute_voice_command(self, text: str):", 1)[1].split(
            "def _finish_voice_request", 1
        )[0]
        chat = self.source.split("def _send_chat_message(self):", 1)[1].split(
            "def _finish_chat_request", 1
        )[0]
        self.assertIn('chat_obj["messages"].append({"role": "user", "content": text})', voice)
        self.assertIn('c["messages"].append({"role": "user", "content": text})', chat)
        self.assertIn("chat_obj[\"messages\"],", voice)
        self.assertIn('c["messages"],', chat)
        self.assertIn("conversation_id=chat_obj[\"id\"]", voice)
        self.assertIn('conversation_id=c["id"]', chat)

    def test_blocking_utility_tasks_are_dispatched_to_background_workers(self):
        source = self.source
        self.assertIn("SystemVitalsWorker(self.vitals_monitor", source)
        self.assertIn("self.vitals_worker.failed.connect(self._on_vitals_failed)", source)
        self.assertEqual(source.count("def _run_local_diagnostics(self):"), 1)
        self.assertNotIn("self.vitals_monitor.sample()", source)
        self.assertIn('self._start_background_job("models"', source)
        self.assertIn('self._start_background_job("apps"', source)
        self.assertIn('self._start_background_job("diagnostics"', source)
        self.assertIn("worker.finished.connect(self._on_background_thread_finished)", source)
        self.assertIn("self._background_workers.get(job_id) is not worker", source)
        self.assertIn('self._start_background_job(\n            "switch_model"', source)
        diagnostics = source.split("    def _run_local_diagnostics(self):", 1)[1].split("    def _copy_diagnostics_report", 1)[0]
        self.assertNotIn("QApplication.processEvents()", diagnostics)
        self.assertIn("self._background_workers", source)

    def test_browser_workspace_exposes_history_and_privacy_controls(self):
        source = self.source
        for token in (
            "self.browser_back_btn", "self.browser_forward_btn", "self.browser_reload_btn",
            "self.browser_persistence_chk", "self.browser_clear_profile_btn",
            "def _propose_browser_history", "def _propose_browser_persistence",
            "def _propose_browser_clear_profile", "def _sync_browser_controls",
            "controls local cookie/site-data retention",
            "permanently deletes the stored VICE browser profile",
            'self._submit_browser("status")',
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)
        self.assertNotIn("browser_worker._service.status()", source)

    def test_emergency_stop_covers_document_worker(self):
        source = self.source
        self.assertIn('for worker_name in ("document_worker",):', source)
        self.assertIn("worker.emergency_stop()", source)
        self.assertIn("worker.resume_actions()", source)
        stop = source.split("    def _emergency_stop(self):", 1)[1].split("    def _resume_actions", 1)[0]
        self.assertIn("self._browser_proposal = None", stop)
        self.assertIn("self._document_proposal = None", stop)
        self.assertIn("self.document_source_preview.clear()", stop)
        self.assertIn("self.document_output.clear()", stop)
        resume = source.split("    def _resume_actions(self):", 1)[1].split("    def ", 1)[0]
        self.assertIn("self.document_extract_btn.setEnabled", resume)

    def test_relax_media_controls_use_allowlisted_broker_without_claiming_playback(self):
        self.assertIn("allowlisted Windows media key", self.source)
        self.assertIn("playback state may not be observable", self.source)
        self.assertIn("b.clicked.connect(lambda _=False, a=act_id: self._run_media_control(a))", self.source)
        self.assertIn("def _run_media_control(self, action)", self.source)

    def test_reminder_due_times_are_displayed_in_local_timezone(self):
        from datetime import datetime
        from vice.supplied_ui.main_window import ViceMainWindow

        value = "2026-12-15T12:00:00+00:00"
        expected = datetime.fromisoformat(value).astimezone().strftime("%d %b %Y, %I:%M %p %Z")
        self.assertEqual(ViceMainWindow._format_reminder_due(value), expected)
        self.assertEqual(ViceMainWindow._format_reminder_due(""), "time unavailable")
        self.assertEqual(ViceMainWindow._format_reminder_due("invalid"), "invalid")

    def test_reminders_workspace_reads_sqlite_content_field(self):
        source = self.source
        self.assertIn("self.reminders: List[Dict] = get_reminders()", source)
        self.assertIn('content = str(r.get("content") or r.get("title") or "Reminder")', source)
        self.assertNotIn("f\"○  {r['title']}", source)
        self.assertIn("self.reminders = get_reminders()", source)
        self.assertNotIn("LocalStore.load(REMINDERS_FILE", source)

    def test_reminders_page_uses_background_due_delivery_loop(self):
        source = self.source
        self.assertIn("self.reminder_timer.timeout.connect(self._poll_due_reminders)", source)
        self.assertIn("self.reminder_timer.start(10000)", source)
        self.assertIn("for item in due_reminders():", source)
        self.assertIn("for item in due_recurring_reminders():", source)
        self.assertIn('self._start_background_job("reminder_poll"', source)
        self.assertIn('notify("Reminder", content, severity="info", source="reminder", windows_toast=False)', source)
        self.assertIn('notify("Recurring reminder", content, severity="info", source="reminder", windows_toast=False)', source)
        self.assertIn("reminder_timer.stop()", source)

    def test_settings_exposes_real_local_diagnostics_and_report_copy(self):
        settings = self.source.split("    def _build_settings_page(self):", 1)[1].split(
            "    def _build_tools_page(self):", 1
        )[0]
        self.assertIn("from vice.diagnostics import run_diagnostics, format_diagnostics", self.source)
        self.assertIn("Diagnostics & Runtime Health", settings)
        self.assertIn("self.diagnostics_run_btn.clicked.connect(self._run_local_diagnostics)", settings)
        self.assertIn('self._start_background_job("diagnostics", run_diagnostics)', self.source)
        self.assertIn("report = format_diagnostics(results)", self.source)
        self.assertNotIn("results = run_diagnostics()", self.source)
        self.assertIn("def _copy_diagnostics_report(self):", self.source)
        self.assertIn("QApplication.clipboard().setText(report)", self.source)
        self.assertIn("No report was uploaded.", self.source)

    def test_production_launcher_uses_the_standalone_supplied_window(self):
        launcher = (ROOT / "launch_vice.py").read_text(encoding="utf-8")
        bootstrap = (ROOT / "vice" / "supplied_ui" / "main.py").read_text(encoding="utf-8")
        self.assertIn("from vice.supplied_ui.main import main", launcher)
        self.assertIn("from .main_window import ViceMainWindow", bootstrap)
        self.assertIn("window = ViceMainWindow()", bootstrap)
        self.assertNotIn("from main import", launcher)
        self.assertNotIn("ViceMainWindow(", launcher)

    def test_feature_inventory_references_the_real_production_ui_source(self):
        inventory = (ROOT / "docs" / "NEW_UI_REPLACEMENT_FEATURE_INVENTORY.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("launch_vice.py", inventory)
        self.assertIn("vice/supplied_ui/main_window.py", inventory)
        self.assertNotIn("vice_ai_desktop/main_window.py", inventory)


    def test_mode_svg_icon_renderer_is_high_dpi_transparent_and_antialiased(self):
        self.assertIn("from PySide6.QtSvg import QSvgRenderer", self.source)
        renderer = self.source.split("def render_mode_svg_icon(", 1)[1].split(
            "\ndef mode_icon_for_state", 1
        )[0]
        self.assertIn("QSvgRenderer(QByteArray(source.encode(\"utf-8\")))", renderer)
        self.assertIn("QPixmap(physical_size, physical_size)", renderer)
        self.assertIn("pixmap.setDevicePixelRatio(dpr)", renderer)
        self.assertIn("pixmap.fill(Qt.GlobalColor.transparent)", renderer)
        self.assertIn("QPainter.RenderHint.Antialiasing", renderer)
        self.assertIn("renderer.render(painter", renderer)
        self.assertIn("return QIcon(pixmap)", renderer)

    def test_all_six_modes_have_detailed_inline_svg_icons_and_active_colours(self):
        expected = {"standard", "gaming", "work", "study", "coding", "relax"}
        block = self.source.split("MODE_ICON_SVGS = {", 1)[1].split(
            "\n}\n", 1
        )[0]
        registered = set(re.findall(r'^    "([a-z_]+)": """<svg', block, re.MULTILINE))
        self.assertEqual(registered, expected)
        for mode in expected:
            svg = re.search(
                rf'^    "{mode}": """(.*?)"""',
                block,
                re.MULTILINE | re.DOTALL,
            )
            self.assertIsNotNone(svg, mode)
            self.assertIn("__PRIMARY__", svg.group(1), mode)
            self.assertGreaterEqual(svg.group(1).count("<path"), 1, mode)
        self.assertIn('MODE_ICON_ACTIVE = "#00E5FF"', self.source)
        self.assertIn('MODE_ICON_INACTIVE = "#9AA9B8"', self.source)
        self.assertIn("MODE_ICON_ACTIVE if active else MODE_ICON_INACTIVE", self.source)

    def test_sidebar_svg_icons_cover_every_navigation_destination_and_collapse_state(self):
        expected = {
            "voice", "chats", "applications", "connectors",
            "skills", "reminders", "tools",
        }
        block = self.source.split("SIDEBAR_ICON_SVGS = {", 1)[1].split(
            "\n}\n", 1
        )[0]
        registered = set(re.findall(r'^    "([a-z_]+)": """<svg', block, re.MULTILINE))
        self.assertEqual(registered, expected)
        toggle = self.source.split("    def _toggle_sidebar(self):", 1)[1].split(
            "\n    def _toggle_chats_submenu", 1
        )[0]
        self.assertIn("self._sidebar_icon(key, is_active)", toggle)
        self.assertIn('btn.setText("" if self.sidebar_collapsed else full)', toggle)
        self.assertIn("btn.setToolTip(full if self.sidebar_collapsed else \"\")", toggle)
        self.assertIn("QSize(21, 21) if self.sidebar_collapsed else QSize(19, 19)", toggle)
        self.assertIn("self.chats_submenu.setVisible(not self.sidebar_collapsed and self.chats_expanded)", toggle)
        self.assertIn("def _sidebar_icon(self, key: str, active: bool = False) -> QIcon:", self.source)

if __name__ == "__main__":
    unittest.main()
