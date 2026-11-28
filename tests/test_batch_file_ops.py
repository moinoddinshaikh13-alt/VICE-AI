import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from vice.batch_file_ops import (
    plan_batch_copy, plan_batch_move, format_batch_copy_preview, format_batch_file_preview,
    execute_batch_copy, execute_batch_move,
    MAX_BATCH_FILES, MAX_BATCH_BYTES
)


class FakeBroker:
    def __init__(self):
        self.counter = 0

    def propose_file_operation(self, operation, source, destination, roots):
        src = Path(source).resolve(strict=True)
        dst = Path(destination).resolve()
        if not any(src.is_relative_to(Path(r).resolve()) and dst.is_relative_to(Path(r).resolve()) for r in roots):
            raise PermissionError("outside approved root")
        if dst.exists():
            raise FileExistsError("no overwrite")
        self.counter += 1
        return SimpleNamespace(action_id=str(self.counter), fingerprint="fingerprint",
                               operation=operation, target=str(src), parameters=[str(src), str(dst)])


class BatchFileOpsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.source.mkdir()
        self.destination.mkdir()
        (self.source / "one.pdf").write_bytes(b"pdf-one")
        (self.source / "two.pdf").write_bytes(b"pdf-two")
        (self.source / "notes.txt").write_text("text")
        self.broker = FakeBroker()
        self.addCleanup(self.temp.cleanup)

    def test_plan_is_non_recursive_and_matches_pattern(self):
        (self.source / "nested").mkdir()
        (self.source / "nested" / "three.pdf").write_bytes(b"nested")
        proposals = plan_batch_copy(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        self.assertEqual(len(proposals), 2)
        # The planner intentionally canonicalizes source paths before approval.
        self.assertTrue(all(Path(item["source"]).resolve().parent == self.source.resolve() for item in proposals))

    def test_preview_lists_destinations_and_no_mutation(self):
        proposals = plan_batch_copy(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        preview = format_batch_copy_preview(proposals)
        self.assertIn("NO FILES HAVE BEEN CHANGED", preview)
        self.assertIn("one.pdf", preview)
        self.assertFalse((self.destination / "one.pdf").exists())

    def test_existing_destination_aborts_preflight(self):
        (self.destination / "two.pdf").write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            plan_batch_copy(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        self.assertEqual((self.destination / "two.pdf").read_bytes(), b"existing")

    def test_path_patterns_are_rejected(self):
        for pattern in ("../*.pdf", "folder/*.pdf", "C:\\\\*.pdf", ""):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                plan_batch_copy(str(self.source), str(self.destination), pattern, self.broker, [str(self.root)])

    def test_source_and_destination_must_be_directories(self):
        with self.assertRaises(ValueError):
            plan_batch_copy(str(self.source / "one.pdf"), str(self.destination), "*.pdf", self.broker, [str(self.root)])

    def test_outside_allowed_roots_is_rejected(self):
        with self.assertRaises(PermissionError):
            plan_batch_copy(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.source)])

    def test_execute_stops_after_first_failure(self):
        proposals = plan_batch_copy(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        class Approver:
            def __init__(self): self.calls = 0
            def approve(self, action_id, fingerprint):
                self.calls += 1
                return proposals[self.calls - 1]["proposal"]
        approver = Approver()
        def execute(item):
            if item.parameters[0].endswith("two.pdf"):
                raise OSError("simulated copy failure")
            return "copied"
        result = execute_batch_copy(proposals, approver, execute)
        self.assertTrue(result["stopped"])
        self.assertEqual(len(result["completed"]), 1)
        self.assertIn("simulated copy failure", result["error"])
        self.assertEqual(approver.calls, 2)

    def test_symlink_source_folder_is_rejected(self):
        link = self.root / "source-link"
        try:
            link.symlink_to(self.source, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            plan_batch_copy(str(link), str(self.destination), "*.pdf", self.broker, [str(self.root)])

    def test_batch_move_plan_uses_move_policy_for_every_file(self):
        proposals = plan_batch_move(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        self.assertEqual(len(proposals), 2)
        self.assertTrue(all(item["proposal"].operation == "move_file" for item in proposals))

    def test_batch_move_preview_warns_sources_will_be_removed(self):
        proposals = plan_batch_move(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        preview = format_batch_file_preview(proposals, "move_file")
        self.assertIn("BATCH MOVE PREVIEW", preview)
        self.assertIn("remove source files", preview)

    def test_batch_move_executor_uses_individual_approvals(self):
        proposals = plan_batch_move(str(self.source), str(self.destination), "*.pdf", self.broker, [str(self.root)])
        class Approver:
            def __init__(self): self.approved=[]
            def approve(self, action_id, fingerprint):
                self.approved.append(action_id)
                return action_id
            def reject(self, action_id): pass
        approver=Approver()
        result=execute_batch_move(proposals,approver,lambda approved: "moved")
        self.assertFalse(result["stopped"])
        self.assertEqual(len(result["completed"]),2)
        self.assertEqual(len(approver.approved),2)

    def test_batch_limits_are_sane(self):
        self.assertEqual(MAX_BATCH_FILES, 25)
        self.assertEqual(MAX_BATCH_BYTES, 250 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
