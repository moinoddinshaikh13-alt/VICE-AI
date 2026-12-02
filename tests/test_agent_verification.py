import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.agent import execute_approved
from vice.policy import ActionProposal


class ApprovedFileOperationVerificationTests(unittest.TestCase):
    def proposal(self, operation, target, *parameters):
        return ActionProposal(
            action_id="test-action",
            operation=operation,
            target=str(target),
            parameters=tuple(str(item) for item in parameters),
            fingerprint="test-fingerprint",
            expires_at=0,
        )

    def test_copy_is_verified_by_size_and_sha256(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_bytes(b"VICE copy verification")
            result = execute_approved(self.proposal("copy_file", source, source, destination))
            self.assertIn("copied and basic verification passed", result)
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            self.assertEqual(hashlib.sha256(destination.read_bytes()).digest(),
                             hashlib.sha256(source.read_bytes()).digest())

    def test_copy_refuses_existing_destination_without_overwrite(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_text("source", encoding="utf-8")
            destination.write_text("keep existing", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                execute_approved(self.proposal("copy_file", source, source, destination))
            self.assertEqual(destination.read_text(encoding="utf-8"), "keep existing")

    def test_copy_verification_rejects_corrupted_destination(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_bytes(b"expected")
            import vice.agent as agent

            original_copy = agent.shutil.copy2

            def copy_then_corrupt(src, dst):
                original_copy(src, dst)
                Path(dst).write_bytes(b"corrupted")

            with patch("vice.agent.shutil.copy2", side_effect=copy_then_corrupt):
                with self.assertRaises(IOError):
                    execute_approved(self.proposal("copy_file", source, source, destination))

    def test_move_is_verified_and_source_is_absent(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "moved.txt"
            source.write_bytes(b"VICE move verification")
            result = execute_approved(self.proposal("move_file", source, source, destination))
            self.assertIn("moved and basic verification passed", result)
            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), b"VICE move verification")

    def test_rename_is_verified_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "before.txt"
            destination = root / "after.txt"
            source.write_bytes(b"VICE rename verification")
            result = execute_approved(self.proposal("rename_file", source, source, destination))
            self.assertIn("File renamed and basic verification passed", result)
            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), b"VICE rename verification")

    def test_folder_creation_is_verified(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            target = Path(directory) / "new-folder"
            result = execute_approved(self.proposal("create_folder", target, target))
            self.assertIn("Folder created and verified", result)
            self.assertTrue(target.is_dir())


if __name__ == "__main__":
    unittest.main()
