import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from vice.policy import PolicyBroker, MAX_TEXT_CHARS
from vice.permission_policy import CONFIRMATION_REQUIRED, confirmation_reason
from vice.planner import TaskPlanner
from vice.agent import ActionExecutionResult, execute_approved
from vice.database import initialize
from vice.apps import discover_applications
from vice.documents import extract_document_text

class PolicyTests(unittest.TestCase):
    def test_explicit_window_actions_are_allowlisted_for_approval(self):
        from unittest.mock import patch
        identity = {
            "title": "Google Chrome", "hwnd": 123, "pid": 456,
            "process_path": r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
            "app_user_model_id": "",
        }
        policy = PolicyBroker()
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            for action in ("new_tab", "close_tab", "fullscreen", "terminate"):
                proposal = policy.propose_window_action(action, "Google Chrome")
                self.assertEqual(proposal.operation, "window_action")
                self.assertEqual(proposal.parameters[0], action)

    def setUp(self):
        self.db_temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.db_temp.name) / "test.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.db_temp.cleanup)
        initialize()
        self.broker = PolicyBroker(approval_ttl_seconds=60)

    def test_allowlisted_proposal_and_single_use_approval(self):
        p = self.broker.propose_open("notepad", ["notepad.exe"])
        approved = self.broker.approve(p.action_id, p.fingerprint)
        self.assertEqual(approved.target, "notepad")
        with self.assertRaises(PermissionError):
            self.broker.approve(p.action_id, p.fingerprint)

    def test_pending_approval_view_is_bounded_and_does_not_expose_parameters(self):
        proposal = self.broker.propose_open("Example App", ["C:\\Apps\\example.exe", "--private-flag"])
        pending = self.broker.pending_actions()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["action_id"], proposal.action_id)
        self.assertEqual(pending[0]["operation"], "open_application")
        self.assertEqual(pending[0]["target"], "Example App")
        self.assertNotIn("parameters", pending[0])
        self.broker.approve(proposal.action_id, proposal.fingerprint)
        self.assertEqual(self.broker.pending_actions(), [])

    def test_confirmation_prompts_explain_common_risk_categories(self):
        for operation in (
            "move_file", "recycle_file", "desktop_type_text",
            "browser_navigate", "browser_allow_domain", "system_brightness",
        ):
            with self.subTest(operation=operation):
                reason = confirmation_reason(operation)
                self.assertTrue(reason)
                self.assertNotIn("additional safety check", reason)

    def test_every_confirmation_required_operation_has_specific_reason(self):
        for operation in CONFIRMATION_REQUIRED:
            with self.subTest(operation=operation):
                reason = confirmation_reason(operation)
                self.assertTrue(reason)
                self.assertNotEqual(reason, "This action needs an additional safety check.")

    def test_document_extraction_limit_is_reported_not_silently_hidden(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.txt"
            path.write_text("A" * (MAX_TEXT_CHARS + 500), encoding="utf-8")
            extracted = extract_document_text(str(path), include_anchors=True)
        self.assertLessEqual(len(extracted), MAX_TEXT_CHARS)
        self.assertIn("[VICE: SOURCE EXTRACTION TRUNCATED", extracted)
        self.assertIn("Remaining content was not included", extracted)

    def test_media_key_proposals_are_allowlisted_and_one_use(self):
        proposal = self.broker.propose_media_key("play_pause")
        self.assertEqual(proposal.operation, "media_key")
        self.assertEqual(proposal.parameters, ("play_pause",))
        approved = self.broker.approve(proposal.action_id, proposal.fingerprint)
        self.assertEqual(approved, proposal)
        with self.assertRaises(PermissionError):
            self.broker.approve(proposal.action_id, proposal.fingerprint)
        with self.assertRaises(ValueError):
            self.broker.propose_media_key("open_browser")

    def test_approved_media_key_uses_the_bounded_windows_adapter(self):
        proposal = self.broker.propose_media_key("play_pause")
        approved = self.broker.approve(proposal.action_id, proposal.fingerprint)
        with patch("vice.windows_control.send_media_key", return_value="media key sent") as send:
            result = execute_approved(approved)
        send.assert_called_once_with("play_pause")
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("Playback state was not independently verified", result)

    def test_desktop_proposals_bind_exact_foreground_window_identity(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 100, "pid": 200}
        with patch("vice.windows_control.active_window_identity", return_value=identity):
            typing = self.broker.propose_desktop_type("hello")
            hotkey = self.broker.propose_desktop_hotkey(("ctrl", "s"))
        self.assertEqual(typing.target, identity["title"])
        self.assertEqual(typing.parameters, ("hello", identity["title"], "100", "200"))
        self.assertEqual(
            hotkey.parameters,
            ("ctrl", "s", "__WINDOW__", identity["title"], "__IDENTITY__", "100", "200"),
        )

    def test_enter_key_proposal_is_bound_to_the_active_window(self):
        with patch("vice.windows_control.active_window_identity", return_value={
            "title": "Notepad", "hwnd": 123, "pid": 456,
        }):
            proposal = self.broker.propose_desktop_hotkey(("enter",))
        self.assertEqual(proposal.operation, "desktop_hotkey")
        self.assertEqual(proposal.parameters[:1], ("enter",))
        self.assertEqual(proposal.parameters[-2:], ("123", "456"))

    def test_desktop_proposal_fails_closed_without_window_identity(self):
        with patch("vice.windows_control.active_window_identity", return_value=None):
            with self.assertRaisesRegex(PermissionError, "cannot securely identify"):
                self.broker.propose_desktop_type("hello")

    def test_emergency_stop_blocks_approval_and_clears_pending(self):
        p = self.broker.propose_open("calculator", ["calc.exe"])
        self.broker.stop()
        with self.assertRaises(PermissionError):
            self.broker.approve(p.action_id, p.fingerprint)

    def test_expired_pending_approvals_are_pruned_and_logged(self):
        broker = PolicyBroker(approval_ttl_seconds=1)
        with patch("vice.policy.monotonic", side_effect=[100.0, 102.0]), \
             patch("vice.policy.database.log_event") as log_event:
            proposal = broker.propose_open("notepad", ["notepad.exe"])
            self.assertEqual(broker.pending_actions(), [])
        self.assertNotIn(proposal.action_id, broker._pending)
        log_event.assert_any_call(proposal.action_id, "expired", "notepad")

    def test_expired_approval_rejected(self):
        p = self.broker.propose_open("notepad", ["notepad.exe"])
        with patch("vice.policy.monotonic", return_value=p.expires_at + 1):
            with self.assertRaisesRegex(PermissionError, "expired"):
                self.broker.approve(p.action_id, p.fingerprint)

    def test_wrong_fingerprint_invalidates_approval(self):
        p = self.broker.propose_open("notepad", ["notepad.exe"])
        with self.assertRaisesRegex(PermissionError, "changed"):
            self.broker.approve(p.action_id, "wrong")

    def test_browser_rejects_non_http_schemes(self):
        with self.assertRaises(ValueError):
            self.broker.propose_browser_open("file:///C:/Windows/win.ini")

    def test_browser_rejects_credentials_in_url(self):
        with self.assertRaises(ValueError):
            self.broker.propose_browser_open("https://user:pass@example.com")

class PlannerTests(unittest.TestCase):
    def test_plan_multiple_allowlisted_steps(self):
        plan = TaskPlanner().create_plan("open notepad and then open calculator")
        self.assertEqual([s.target for s in plan.steps], ["notepad", "calculator"])

    def test_planner_rejects_unknown_or_ambiguous_requests(self):
        with self.assertRaises(ValueError):
            TaskPlanner().create_plan("delete all files")

class FileAgentTests(unittest.TestCase):
    def setUp(self):
        self.db_temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.db_temp.name) / "test.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.db_temp.cleanup)
        initialize()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "source").mkdir()
        (self.root / "destination").mkdir()
        (self.root / "source" / "notes.txt").write_text("Vice test document", encoding="utf-8")
        self.broker = PolicyBroker()

    def tearDown(self):
        self.temp.cleanup()

    def approve(self, proposal):
        return self.broker.approve(proposal.action_id, proposal.fingerprint)

    def test_approved_text_read(self):
        p = self.broker.propose_read_file(str(self.root / "source" / "notes.txt"), [str(self.root)])
        self.assertEqual(execute_approved(self.approve(p)), "Vice test document")

    def test_copy_approved_and_no_overwrite(self):
        src = self.root / "source" / "notes.txt"
        dst = self.root / "destination" / "copied.txt"
        p = self.broker.propose_file_operation("copy_file", str(src), str(dst), [str(self.root)])
        execute_approved(self.approve(p))
        self.assertEqual(dst.read_text(encoding="utf-8"), "Vice test document")
        with self.assertRaises(FileExistsError):
            self.broker.propose_file_operation("copy_file", str(src), str(dst), [str(self.root)])

    def test_move_approved(self):
        src = self.root / "source" / "notes.txt"
        dst = self.root / "destination" / "moved.txt"
        p = self.broker.propose_file_operation("move_file", str(src), str(dst), [str(self.root)])
        execute_approved(self.approve(p))
        self.assertFalse(src.exists())
        self.assertTrue(dst.exists())

    def test_read_outside_allowed_root_rejected(self):
        outside = Path(self.temp.name).parent / "outside-vice-test.txt"
        outside.write_text("not allowed", encoding="utf-8")
        try:
            with self.assertRaises(PermissionError):
                self.broker.propose_read_file(str(outside), [str(self.root)])
        finally:
            outside.unlink(missing_ok=True)

    def test_symlink_source_rejected(self):
        src = self.root / "source" / "notes.txt"
        link = self.root / "source" / "linked.txt"
        try:
            link.symlink_to(src)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(PermissionError):
            self.broker.propose_file_operation("copy_file", str(link), str(self.root / "destination" / "x"), [str(self.root)])

class AppDiscoveryTests(unittest.TestCase):
    def test_discovery_returns_mapping_without_launching(self):
        result = discover_applications()
        self.assertIsInstance(result, dict)

class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.db_temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.db_temp.name) / "test.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.db_temp.cleanup)
        initialize()
        self.broker = PolicyBroker(approval_ttl_seconds=60)

    def test_text_document_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.md"
            f.write_text("# Heading\\nbody", encoding="utf-8")
            self.assertIn("Heading", extract_document_text(str(f)))

    def test_recycle_file_proposal_is_root_scoped_and_never_permanent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "keep.txt"
            target.write_text("safe", encoding="utf-8")
            proposal = self.broker.propose_recycle_file(str(target), [str(root)])
            self.assertEqual(proposal.operation, "recycle_file")
            self.assertEqual(proposal.target, str(target.resolve()))
            self.assertEqual(proposal.parameters, (str(target.resolve()),))
            self.assertIn("recycle_file", CONFIRMATION_REQUIRED)
            with self.assertRaises(PermissionError):
                self.broker.propose_recycle_file(str(target), [str(root.parent / "outside")])
            self.assertTrue(target.exists(), "proposing must not delete or move the file")

    def test_recycle_file_rejects_directories_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "folder"
            folder.mkdir()
            with self.assertRaisesRegex(ValueError, "regular files"):
                self.broker.propose_recycle_file(str(folder), [str(root)])
            target = root / "target.txt"
            target.write_text("safe", encoding="utf-8")
            link = root / "link.txt"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaisesRegex(PermissionError, "Symbolic-link"):
                self.broker.propose_recycle_file(str(link), [str(root)])


    def test_screenshot_proposal_is_new_file_scoped_and_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "screen.png"
            proposal = self.broker.propose_screenshot(str(destination), [str(root)])
            self.assertEqual(proposal.operation, "capture_screenshot")
            self.assertEqual(proposal.target, str(destination.resolve()))
            self.assertIn("capture_screenshot", CONFIRMATION_REQUIRED)
            destination.write_bytes(b"existing screenshot")
            with self.assertRaisesRegex(ValueError, "new file"):
                self.broker.propose_screenshot(str(destination), [str(root)])
            with self.assertRaises(PermissionError):
                self.broker.propose_screenshot(str(root.parent / "outside.png"), [str(root)])

    def test_ocr_proposal_requires_existing_scoped_image(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "screen.png"
            image.write_bytes(b"image")
            proposal = self.broker.propose_ocr_image(str(image), [str(root)])
            self.assertEqual(proposal.operation, "ocr_image")
            self.assertEqual(proposal.target, str(image.resolve()))
            with self.assertRaisesRegex(ValueError, "Path cannot be resolved"):
                self.broker.propose_ocr_image(str(root / "missing.png"), [str(root)])
            with self.assertRaises(PermissionError):
                self.broker.propose_ocr_image(str(image), [str(root.parent / "outside")])


    def test_wireless_proposals_revalidate_saved_profiles_and_exact_devices(self):
        broker = PolicyBroker()
        with patch("vice.policy.database.log_event"), patch("vice.wireless_controls.wifi_profiles", return_value=["Home WiFi"]):
            proposal = broker.propose_wireless_action(
                "wifi_connect_saved_profile", "Home WiFi", ("",)
            )
        self.assertEqual(proposal.operation, "wifi_connect_saved_profile")
        self.assertEqual(proposal.target, "Home WiFi")
        with patch("vice.wireless_controls.wifi_profiles", return_value=["Office"]):
            with self.assertRaises(PermissionError):
                broker.propose_wireless_action(
                    "wifi_connect_saved_profile", "Home WiFi", ("",)
                )
        devices = [{"name": "Sony Headphones", "instance_id": "BTH\\\\SONY", "status": "OK"}]
        with patch("vice.policy.database.log_event"), patch("vice.wireless_controls.bluetooth_devices", return_value=devices):
            bluetooth = broker.propose_wireless_action(
                "bluetooth_set_enabled", "Sony Headphones", ("BTH\\\\SONY", "disable")
            )
        self.assertEqual(bluetooth.operation, "bluetooth_set_enabled")
        with patch("vice.wireless_controls.bluetooth_devices", return_value=devices):
            with self.assertRaises(PermissionError):
                broker.propose_wireless_action(
                    "bluetooth_set_enabled", "Different Device", ("BTH\\\\SONY", "disable")
                )


if __name__ == "__main__":
    unittest.main()
