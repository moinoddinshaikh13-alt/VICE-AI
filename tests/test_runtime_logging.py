import ast
import io
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from vice.runtime_logging import _PrivacyFormatter, configure_logging


class RuntimeLoggingPrivacyTests(unittest.TestCase):
    def test_redacts_credentials_urls_and_machine_paths(self):
        formatter = _PrivacyFormatter("%(message)s")
        record = logging.LogRecord(
            "vice.test", logging.INFO, __file__, 1,
            "password=hunter2 token:abc123 Authorization=Bearer xyz "
            "Bearer standalone-token password='long secret value' "
            "https://alice:secret@example.test/path?access_token=private "
            r"C:\Users\Alice\Documents\private.txt, "
            "C:/Users/Alice/Documents/forward-private.txt, "
            r"\\private-server\private-share\network-private.txt, "
            r"C:\Users\Alice Smith\Documents\private file.txt, "
            r"\\private server\private share\network private.txt, "
            "/home/alice/private/file.txt",
            (), None,
        )

        rendered = formatter.format(record)

        for secret in (
            "hunter2", "abc123", "xyz", "alice:secret", "private.txt",
            "forward-private.txt", "private-server", "private-share",
            "long secret value", "Alice Smith", "private server", "private share",
        ):
            self.assertNotIn(secret, rendered)
        self.assertIn("password=[REDACTED]", rendered)
        self.assertIn("Authorization=[REDACTED]", rendered)
        self.assertIn("Bearer [REDACTED]", rendered)
        self.assertIn("[USER-PATH]", rendered)
        self.assertIn("[NETWORK-PATH]", rendered)
        self.assertIn("[LOCAL-PATH]", rendered)
        self.assertNotIn("Alice", rendered)
        self.assertNotIn("/home/alice", rendered)

    def test_exception_message_and_traceback_details_are_not_written(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(_PrivacyFormatter("%(message)s"))
        logger = logging.getLogger("vice.runtime_logging_test")
        logger.handlers.clear()
        logger.propagate = False
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
        try:
            try:
                raise RuntimeError("token=top-secret private transcript")
            except RuntimeError:
                logger.exception("Voice operation failed")
        finally:
            logger.removeHandler(handler)
            handler.close()

        rendered = stream.getvalue()
        self.assertIn("Voice operation failed", rendered)
        self.assertIn("RuntimeError: [exception details redacted]", rendered)
        self.assertNotIn("top-secret", rendered)
        self.assertNotIn("private transcript", rendered)
        self.assertNotIn("Traceback", rendered)

    def test_preformatted_exception_text_cannot_bypass_redaction(self):
        formatter = _PrivacyFormatter("%(message)s")
        try:
            raise RuntimeError("password=top-secret C:\\Users\\Alice\\private.txt")
        except RuntimeError:
            record = logging.LogRecord(
                "vice.test", logging.ERROR, __file__, 1,
                "Operation failed", (), sys.exc_info(),
            )
        record.exc_text = (
            "Traceback (most recent call last): password=top-secret "
            r"C:\Users\Alice\private.txt"
        )

        rendered = formatter.format(record)

        self.assertIn("RuntimeError: [exception details redacted]", rendered)
        self.assertNotIn("top-secret", rendered)
        self.assertNotIn("private.txt", rendered)
        self.assertNotIn("Traceback", rendered)

    def test_formatter_does_not_mutate_original_record(self):
        formatter = _PrivacyFormatter("%(message)s")
        record = logging.LogRecord(
            "vice.test", logging.INFO, __file__, 1,
            "api_key=original-secret", (), None,
        )

        formatter.format(record)

        self.assertEqual(record.getMessage(), "api_key=original-secret")

    def test_configure_logging_secures_log_folder_backups_and_file_on_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "logs"
            folder.mkdir()
            rotated = folder / "vice-runtime.log.1"
            rotated.write_text("previous log", encoding="utf-8")
            logger = logging.getLogger("vice")
            for existing in list(logger.handlers):
                logger.removeHandler(existing)
                existing.close()
            try:
                with patch("vice.runtime_logging.ROOT", root), \
                     patch("vice.runtime_logging.sys.platform", "win32"), \
                     patch("vice.runtime_logging.secure_current_user_acl") as secure:
                    logger = configure_logging()
                    handler = logger.handlers[0]
                    self.assertEqual(
                        secure.call_args_list,
                        [
                            call(folder, is_directory=True),
                            call(rotated, is_directory=False),
                            call(Path(handler.baseFilename), is_directory=False),
                        ],
                    )
            finally:
                for handler in list(logger.handlers):
                    logger.removeHandler(handler)
                    handler.close()

    def test_canonical_supplied_ui_configures_logging_before_runtime_services(self):
        source = Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main.py"
        module = ast.parse(source.read_text(encoding="utf-8"))
        main_function = next(
            node for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        first = main_function.body[0]
        self.assertIsInstance(first, ast.Expr)
        self.assertIsInstance(first.value, ast.Call)
        self.assertIsInstance(first.value.func, ast.Name)
        self.assertEqual(first.value.func.id, "configure_logging")

    def test_rotation_retention_and_path_remain_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            logger = logging.getLogger("vice")
            for existing in list(logger.handlers):
                logger.removeHandler(existing)
                existing.close()
            with patch("vice.runtime_logging.ROOT", Path(directory)):
                logger = configure_logging()
                try:
                    self.assertEqual(len(logger.handlers), 1)
                    handler = logger.handlers[0]
                    self.assertEqual(handler.maxBytes, 1_000_000)
                    self.assertEqual(handler.backupCount, 3)
                    self.assertEqual(
                        Path(handler.baseFilename),
                        Path(directory) / "logs" / "vice-runtime.log",
                    )
                    self.assertIsInstance(handler.formatter, _PrivacyFormatter)
                finally:
                    for handler in list(logger.handlers):
                        logger.removeHandler(handler)
                        handler.close()


if __name__ == "__main__":
    unittest.main()
