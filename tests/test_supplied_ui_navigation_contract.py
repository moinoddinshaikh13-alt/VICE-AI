from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vice" / "supplied_ui" / "main_window.py"


class SuppliedUINavigationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_every_workspace_is_registered_under_a_stable_key(self):
        expected = {
            "voice", "chats", "applications", "connectors", "skills",
            "gfg", "reminders", "profile", "personalization", "settings", "tools",
        }
        registered = set(re.findall(r'_register_page\("([a-z_]+)"', self.source))
        # Connectors and Skills share a page factory and are registered using page_key.
        self.assertEqual(registered | {"connectors", "skills"}, expected)
        self.assertIn('self._register_page(page_key, page)', self.source)
        self.assertIn("def _build_connectors_page(self):", self.source)
        self.assertIn('self._register_page("connectors", page)', self.source)
        self.assertIn('self._register_page("skills", page)', self.source)
        self.assertIn('tabs.addTab(self._build_browser_workspace(), "Browser Automation")', self.source)
        self.assertIn('tabs.addTab(self._build_document_workspace(), "Document Generator")', self.source)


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
        self.assertNotRegex(nav, r'"(?:voice|chats|applications|connectors|skills|gfg|reminders|profile|personalization|settings|tools)"\s*:\s*\d+')

    def test_gfg_has_one_sidebar_entry_and_no_duplicate_voice_header_button(self):
        self.assertIn('self._register_page("gfg", page)', self.source)
        self.assertIn('("gfg", "GFG Classes")', self.source)
        self.assertNotIn('self.gfg_quick_btn', self.source)
        self.assertIn('if key == "gfg":', self.source)
        self.assertIn('self._refresh_gfg_schedules()', self.source)

    def test_date_time_pickers_and_gfg_delete_action_are_present(self):
        self.assertIn('self.rem_due_input = QDateTimeEdit(', self.source)
        self.assertIn('self.rem_due_input.setCalendarPopup(True)', self.source)
        self.assertIn('self.gfg_start_input = QDateTimeEdit(', self.source)
        self.assertIn('self.gfg_start_input.setCalendarPopup(True)', self.source)
        self.assertIn('self.gfg_delete_btn.clicked.connect(self._delete_gfg_from_ui)', self.source)
        self.assertIn('def _delete_gfg_from_ui(self):', self.source)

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

    def test_gfg_page_is_scrollable_and_uses_real_service_worker(self):
        self.assertIn('def _build_gfg_page(self):', self.source)
        self.assertIn('page = QScrollArea()', self.source)
        self.assertIn('self.gfg_worker = GFGTaskWorker(self)', self.source)
        self.assertIn('self.gfg_worker.submit(request_id, operation, **kwargs)', self.source)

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
        self.assertIn('self._stop_and_wait_for_worker(self.active_inference', close)
        self.assertIn('("speech_worker", "voice capture")', close)
        self.assertIn('("chat_speech_worker", "chat speech capture")', close)
        self.assertIn('("connector_worker", "Google connectors")', close)
        self.assertIn('("gfg_worker", "GeeksforGeeks class worker")', close)
        self.assertIn('if not worker.wait(int(timeout_ms))', self.source)
        self.assertIn('event.ignore()', close)
        self.assertIn('self.tts.shutdown()', close)

    def test_emergency_stop_updates_gfg_consent_controls(self):
        source = self.source
        self.assertIn("self.gfg_auto_join_enabled = False", source)
        self.assertIn("self.gfg_audio_enabled = False", source)
        self.assertIn("self.gfg_auto_join_chk.setChecked(False)", source)
        self.assertIn("self.gfg_audio_chk.setChecked(False)", source)

    def test_chat_and_voice_use_live_streaming_and_stop_controls(self):
        self.assertIn("streamed = Signal(int, str)", self.source)
        self.assertIn("self.active_inference.streamed.connect(self._on_stream_chunk)", self.source)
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

    def test_connectors_workspace_uses_real_oauth_worker_and_approval_gates(self):
        source = self.source
        connector = (ROOT / "vice" / "connectors.py").read_text(encoding="utf-8")
        worker = (ROOT / "vice" / "supplied_ui" / "connectors_ui_service.py").read_text(encoding="utf-8")
        for token in (
            "ConnectorTaskWorker",
            'self.connector_worker.start()',
            'self._submit_connector("status")',
            'self._submit_connector("begin_auth", provider=provider)',
            'self._submit_connector("finish_auth", provider=provider)',
            "authorization_url",
            "propose_write",
            "approve_write",
            "reject_write",
            '("document_worker", "gfg_worker", "connector_worker")',
            '("connector_worker", "Google connectors")',
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)
        for token in ("code_challenge_method", "secrets.compare_digest", "AESGCM", "calendar_freebusy"):
            with self.subTest(connector_token=token):
                self.assertIn(token, connector)
        self.assertIn("class ConnectorTaskWorker(QThread)", worker)
        self.assertNotIn("Google Workspace bridge · For future use", source)
        self.assertNotIn("Calendar, Gmail & Drive bridge · For future use", source)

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

    def test_emergency_stop_covers_document_and_gfg_workers(self):
        source = self.source
        self.assertIn('for worker_name in ("document_worker", "gfg_worker", "connector_worker"):', source)
        self.assertIn("worker.emergency_stop()", source)
        self.assertIn("worker.resume_actions()", source)
        stop = source.split("    def _emergency_stop(self):", 1)[1].split("    def _resume_actions", 1)[0]
        self.assertIn("self._browser_proposal = None", stop)
        self.assertIn("self._document_proposal = None", stop)
        self.assertIn("self.document_source_preview.clear()", stop)
        self.assertIn("self.document_output.clear()", stop)
        resume = source.split("    def _resume_actions(self):", 1)[1].split("    def ", 1)[0]
        self.assertIn("self.document_extract_btn.setEnabled", resume)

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

    def test_reminders_page_has_a_foreground_due_delivery_loop(self):
        source = self.source
        self.assertIn("self.reminder_timer.timeout.connect(self._poll_due_reminders)", source)
        self.assertIn("self.reminder_timer.start(10000)", source)
        self.assertIn("for item in due_reminders():", source)
        self.assertIn("for item in due_recurring_reminders():", source)
        self.assertIn('show_windows_toast("VICE reminder", content)', source)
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

    def test_gfg_ui_exposes_runner_generated_markdown_and_pdf_exports(self):
        self.assertIn('def _gfg_exports_directory():', self.source)
        self.assertIn('return root / "GFG Notes"', self.source)
        self.assertIn('folder.glob("*.md")', self.source)
        self.assertIn('markdown.with_suffix(".pdf")', self.source)
        self.assertIn('def _open_selected_gfg_export(self):', self.source)
        self.assertIn('self._refresh_gfg_exports()', self.source)


if __name__ == "__main__":
    unittest.main()
