from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DesktopUILayoutContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main_source = (ROOT / "main.py").read_text(encoding="utf-8")
        cls.ui_source = (ROOT / "vice" / "jarvis_ui.py").read_text(encoding="utf-8")

    def test_main_sidebar_is_minimal_and_new_chat_stays_in_chats(self):
        self.assertIn('button(nav, "◎   VOICE CORE"', self.main_source)
        self.assertIn('button(nav, "▤   CHATS"', self.main_source)
        self.assertIn('button(nav, "⌘   QUICK TOOLS"', self.main_source)
        self.assertNotIn('button(nav, "＋   NEW CHAT"', self.main_source)
        self.assertIn('text="+  New chat"', self.main_source)

    def test_chat_lifecycle_checks_delete_result_and_resynchronizes_selection(self):
        self.assertIn('label = item.get("display_title", item["title"])', self.main_source)
        self.assertIn("self.chat_listbox.selection_clear(0, \"end\")", self.main_source)
        self.assertIn("if not deleted:", self.main_source)
        self.assertIn("database.list_conversations()", self.main_source)
        self.assertIn("self.chat_listbox.see(selected)", self.main_source)

    def test_response_panel_is_scrollable_and_animated(self):
        self.assertIn("self.response_transcript = JarvisTranscript", self.main_source)
        self.assertIn("def _animate_workspace_split", self.main_source)
        self.assertIn('text="×"', self.main_source)
        self.assertIn('text="← TOOLS"', self.main_source)
        self.assertIn("def begin_batch(self)", self.ui_source)

    def test_responsive_sidebar_collapses_and_restores_without_overriding_user_choice(self):
        self.assertIn('self.root.bind("<Configure>", self._adapt_workspace_to_window, add="+")', self.main_source)
        self.assertIn("def _set_sidebar_collapsed(self, collapsed, automatic=False):", self.main_source)
        self.assertIn("if event.width < 960", self.main_source)
        self.assertIn("elif event.width > 1080", self.main_source)
        self.assertIn("self._sidebar_user_override = True", self.main_source)

    def test_response_split_reflows_when_stage_is_resized(self):
        self.assertIn('self.stage.bind("<Configure>", self._on_stage_resize, add="+")', self.main_source)
        self.assertIn("def _apply_workspace_split_geometry(self):", self.main_source)
        self.assertIn("self._apply_workspace_split_geometry()", self.main_source)
        self.assertIn("stage_width = max(1, self.stage.winfo_width())", self.main_source)

    def test_chat_history_uses_batched_rendering(self):
        load_history = self.main_source.split("    def _load_history(self):", 1)[1].split(
            "\n    def ", 1
        )[0]
        self.assertIn("self.chat.begin_batch()", load_history)
        self.assertIn("self.chat.end_batch()", load_history)

    def test_live_header_monitor_refreshes_every_second(self):
        self.assertIn("self.header_metric_vars = {}", self.main_source)
        self.assertIn("self.root.after(1000, self._poll_system_monitor)", self.main_source)
        self.assertIn("REFRESHES EVERY 1 SECOND", self.main_source)

    def test_quick_tools_results_are_discovered_off_the_ui_thread(self):
        self.assertIn("def _finish_app_discovery", self.main_source)
        self.assertIn('elif command == "/apps":', self.main_source)
        self.assertIn('name="VICE-AppDiscovery"', self.main_source)

    def test_applications_have_a_dedicated_scrollable_workspace(self):
        self.assertIn("def _open_applications(self, loading=False):", self.main_source)
        self.assertIn("self.apps_canvas = tk.Canvas(", self.main_source)
        self.assertIn("self.apps_canvas.configure(yscrollcommand=apps_scrollbar.set)", self.main_source)
        self.assertIn("self.apps_canvas.itemconfigure(", self.main_source)
        self.assertIn('text="APPLICATIONS"', self.main_source)
        self.assertIn('text="←  VOICE CORE"', self.main_source)
        self.assertIn("def _close_applications(self):", self.main_source)

    def test_application_launches_use_explicit_request_policy_and_policy_broker(self):
        self.assertIn("def _launch_discovered_application(self, name):", self.main_source)
        self.assertIn("return self._propose_open(name, explicitly_requested=True)", self.main_source)
        self.assertIn("def _propose_open(self, app, *, explicitly_requested=False):", self.main_source)
        self.assertIn("explicitly_requested=explicitly_requested", self.main_source)
        self.assertIn("consumed = self.broker.approve(proposal.action_id, proposal.fingerprint)", self.main_source)
        self.assertIn("def _finish_app_discovery(self, apps, error=None):", self.main_source)
        finish = self.main_source.split("    def _finish_app_discovery(self, apps, error=None):", 1)[1].split(
            "\n    def ", 1
        )[0]
        self.assertIn("self._open_applications()", finish)
        self.assertNotIn("self._append(\"Vice\", output)", finish)

    def test_quick_auto_and_think_modes_are_exposed(self):
        self.assertIn('label="Quick mode"', self.main_source)
        self.assertIn('label="Auto mode"', self.main_source)
        self.assertIn('label="Think mode"', self.main_source)
        self.assertIn("should_use_think(self.pending_user_request, self.response_mode)", self.main_source)
        self.assertIn("mode=self.response_mode", self.main_source)

    def test_voice_settings_are_available_in_the_device_drawer(self):
        self.assertIn("self.voice_selector = ttk.Combobox", self.main_source)
        self.assertIn("self._preview_selected_voice", self.main_source)
        self.assertIn("self._use_selected_voice", self.main_source)
        self.assertIn("def _handle_voice_command", self.main_source)
        self.assertIn("self.voice_rate_scale.bind", self.main_source)
        self.assertIn("self.voice_style_selector = ttk.Combobox", self.main_source)
        self.assertIn("def _save_voice_style", self.main_source)
        self.assertIn("voice_language", self.main_source)

    def test_bottom_duplicate_presets_are_not_recreated(self):
        self.assertNotIn("presets = tk.Frame(controls", self.main_source)
        self.assertIn('("Applications", "/apps")', self.main_source)
        self.assertIn('("Reminders", "/reminders")', self.main_source)

    def test_busy_chat_selection_is_restored_to_active_conversation(self):
        select_chat = self.main_source.split("    def _select_chat(self, _event=None):", 1)[1].split(
            "\\n    def ", 1
        )[0]
        busy_branch = select_chat.split("if self.busy:", 1)[1].split(
            "self.current_conversation_id", 1
        )[0]
        self.assertIn("self._refresh_chat_list()", busy_branch)

    def test_busy_recent_chat_selection_is_restored(self):
        self.assertIn("def _restore_recent_chat_selection(self):", self.main_source)
        select_recent = self.main_source.split(
            "    def _select_recent_chat(self, _event=None):", 1
        )[1].split("\\n    def ", 1)[0]
        busy_branch = select_recent.split("if self.busy:", 1)[1].split(
            "selection = self.recent_chat_listbox.curselection()", 1
        )[0]
        self.assertIn("self._restore_recent_chat_selection()", busy_branch)


    def test_task_execution_stops_if_durable_run_record_cannot_be_created(self):
        task_plan = self.main_source.split("    def _finish_task_plan(self, interpreted):", 1)[1].split(
            "\n    def ", 1
        )[0]
        self.assertIn("begin_saved_workflow(", task_plan)
        self.assertIn("self._finish_unsupported_task(", task_plan)
        self.assertIn("No actions were run.", task_plan)
        self.assertIn("self._abort_task_after_history_error(", task_plan)
        self.assertIn("No action was run.", task_plan)
        self.assertIn("Inspect the real target state before retrying.", task_plan)
        self.assertIn("def _abort_task_after_history_error(self, message, status=\\"failed\\"):", self.main_source)
        failure = task_plan.index("except Exception as exc:")
        execution = task_plan.index("for index, step in enumerate(interpreted.steps, 1):", failure)
        self.assertLess(failure, execution)
        self.assertIn("            return", task_plan[failure:execution])

    def test_scheduled_workflow_requires_a_pending_approval_at_run_creation(self):
        self.assertIn("self.pending_workflow_requires_approval = True", self.main_source)
        self.assertIn("require_pending_approval=requires_scheduled_approval", self.main_source)
        self.assertIn("begin_saved_workflow", self.main_source)


if __name__ == "__main__":
    unittest.main()
