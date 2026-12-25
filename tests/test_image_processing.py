import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from vice import image_processing


class ImageProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "sample.png"
        image = QImage(320, 180, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        self.assertTrue(image.save(str(self.path), "PNG"))
        self.addCleanup(self.temp.cleanup)

    def test_qimage_reader_auto_orients_and_scales(self):
        image = image_processing.load_qimage(self.path, max_size=(160, 160))
        self.assertEqual((image.width(), image.height()), (160, 90))
        self.assertEqual(image.format(), QImage.Format.Format_RGB888)

    def test_qimage_reader_rejects_symlink(self):
        link = self.path.with_name("linked.png")
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Symbolic-link"):
            image_processing.load_qimage(link)

    def test_qimage_reader_rejects_oversized_source_before_decode(self):
        self.path.write_bytes(b"x" * (1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "source-size"):
            image_processing.load_qimage(self.path, max_source_bytes=1024 * 1024)

    def test_tesseract_uses_stdin_and_parses_bounded_tsv_without_temp_files(self):
        tsv = (
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "5\t1\t1\t1\t1\t1\t10\t20\t40\t15\t95.0\tHello\n"
            "5\t1\t1\t1\t1\t2\t60\t20\t30\t15\t90.0\tVICE\n"
        ).encode()
        with patch.object(image_processing.shutil, "which", return_value="tesseract.exe"), patch(
            "vice.image_processing.encode_qimage", return_value=b"PNG-BYTES"
        ), patch(
            "vice.image_processing.subprocess.run",
            return_value=CompletedProcess([], 0, stdout=tsv, stderr=b""),
        ) as run:
            data = image_processing.tesseract_tsv(QImage(10, 10, QImage.Format.Format_RGB32))
        self.assertEqual(data["text"], ["Hello", "VICE"])
        self.assertEqual(data["left"], ["10", "60"])
        self.assertEqual(run.call_args.kwargs["input"], b"PNG-BYTES")
        self.assertTrue(run.call_args.args[0][0].endswith("tesseract.exe"))
        self.assertIn("tsv", run.call_args.args[0])

    def test_tesseract_missing_executable_fails_closed(self):
        with patch.object(image_processing.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "not installed"):
                image_processing.tesseract_tsv(QImage(10, 10, QImage.Format.Format_RGB32))

    def test_mss_region_capture_copies_pixel_buffer(self):
        from types import SimpleNamespace
        fake_image = SimpleNamespace(bgra=bytes([0, 0, 255, 255] * 4), width=2, height=2)
        fake_capture = Mock()
        fake_capture.grab.return_value = fake_image
        class FakeMSS:
            def __enter__(self):
                return fake_capture
            def __exit__(self, *_args):
                return False
        with patch.dict("sys.modules", {"mss": SimpleNamespace(mss=FakeMSS)}):
            image = image_processing.capture_screen_region((10, 20, 2, 2))
        self.assertEqual((image.width(), image.height()), (2, 2))
        fake_capture.grab.assert_called_once_with({"left": 10, "top": 20, "width": 2, "height": 2})


if __name__ == "__main__":
    unittest.main()
