import ast
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from vice.local_vision import prepare_local_image, analyze_local_image
from vice.ai import OllamaClient


class LocalVisionTests(unittest.TestCase):
    def test_runtime_does_not_import_pillow_or_imagemath(self):
        package_root = Path(__file__).resolve().parents[1] / "vice"
        for source_path in package_root.rglob("*.py"):
            tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    blocked = ("PIL", "pyautogui", "pyscreeze", "pytesseract")
                    self.assertFalse(
                        any(alias.name == name or alias.name.startswith(name + ".")
                            for alias in node.names for name in blocked),
                        str(source_path),
                    )
                elif isinstance(node, ast.ImportFrom):
                    blocked = ("PIL", "pyautogui", "pyscreeze", "pytesseract")
                    module = str(node.module or "")
                    self.assertFalse(
                        any(module == name or module.startswith(name + ".") for name in blocked),
                        str(source_path),
                    )
                elif isinstance(node, ast.Name):
                    self.assertNotEqual(node.id, "ImageMath", str(source_path))
                elif isinstance(node, ast.Attribute):
                    self.assertNotEqual(node.attr, "ImageMath", str(source_path))
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn("PIL.ImageMath", node.value, str(source_path))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "sample.png"
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        image = QImage(320, 180, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        self.assertTrue(image.save(str(self.path), "PNG"))
        self.addCleanup(self.temp.cleanup)

    def test_prepares_local_image_as_bounded_jpeg(self):
        data, dimensions = prepare_local_image(str(self.path))
        self.assertGreater(len(data), 0)
        self.assertLessEqual(len(data), 12 * 1024 * 1024)
        self.assertEqual(dimensions, (320, 180))
        self.assertTrue(data.startswith(b"\xff\xd8"))

    def test_missing_image_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            prepare_local_image(str(self.path.parent / "missing.png"))

    def test_unsupported_extension_is_rejected(self):
        path = self.path.parent / "script.py"
        path.write_text("print('no')")
        with self.assertRaises(ValueError):
            prepare_local_image(str(path))

    def test_image_size_limit_is_enforced_before_decode(self):
        self.path.write_bytes(b"x" * (20 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "20 MB"):
            prepare_local_image(str(self.path))


    def test_image_preview_requires_configured_search_root(self):
        data, dimensions = prepare_local_image(str(self.path), [str(self.path.parent)])
        self.assertTrue(data)
        self.assertEqual(dimensions, (320, 180))
        with self.assertRaises(PermissionError):
            prepare_local_image(str(self.path), [str(self.path.parent.parent / "outside")])

    def test_image_symlink_is_rejected(self):
        link = self.path.parent / "linked.png"
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Symbolic-link"):
            prepare_local_image(str(link), [str(self.path.parent)])

    def test_analyze_calls_local_client_and_includes_dimensions(self):
        client = Mock()
        client.chat_with_image.return_value = "A white image."
        result = analyze_local_image(client, str(self.path), "Describe this.", "llava")
        self.assertIn("320×180", result)
        self.assertIn("A white image.", result)
        client.chat_with_image.assert_called_once()
        self.assertEqual(client.chat_with_image.call_args.args[1], "Describe this.")
        self.assertEqual(client.chat_with_image.call_args.kwargs["model"], "llava")

    def test_client_sends_base64_image_to_loopback_api(self):
        client = OllamaClient("http://127.0.0.1:11434", "llava")
        response = Mock()
        response.json.return_value = {"message": {"content": "A diagram."}}
        response.raise_for_status.return_value = None
        client.session.post = Mock(return_value=response)
        result = client.chat_with_image(b"image-bytes", "Describe it", model="llava")
        self.assertEqual(result, "A diagram.")
        kwargs = client.session.post.call_args.kwargs
        self.assertEqual(client.session.post.call_args.args[0], "http://127.0.0.1:11434/api/chat")
        payload = kwargs["json"]
        self.assertEqual(payload["model"], "llava")
        self.assertEqual(base64.b64decode(payload["messages"][0]["images"][0]), b"image-bytes")

    def test_client_rejects_oversized_image(self):
        client = OllamaClient("http://127.0.0.1:11434", "llava")
        with self.assertRaises(ValueError):
            client.chat_with_image(b"x" * (12 * 1024 * 1024 + 1), "Describe", "llava")


if __name__ == "__main__":
    unittest.main()
