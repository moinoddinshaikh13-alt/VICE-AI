"""Bounded Windows image capture, decoding and local Tesseract transport.

This module deliberately does not import Pillow or PyAutoGUI. QImageReader
handles user-selected image formats; MSS captures pixels; Tesseract receives
PNG bytes through stdin so screenshots are not written to temporary files.
"""
from __future__ import annotations

import csv
import io
import shutil
import subprocess
from pathlib import Path


_MAX_IMAGE_SOURCE_BYTES = 20 * 1024 * 1024
_MAX_IMAGE_PIXELS = 32_000_000


def load_qimage(path_text, *, max_size=(2048, 2048), max_source_bytes=_MAX_IMAGE_SOURCE_BYTES):
    raw_path = Path(path_text).expanduser()
    if raw_path.is_symlink():
        raise ValueError("Symbolic-link images are not allowed.")
    path = raw_path.resolve(strict=True)
    if not path.is_file() or path.stat().st_size <= 0 or path.stat().st_size > max_source_bytes:
        raise ValueError("Image is missing, empty or exceeds the supported source-size limit.")

    try:
        from PySide6.QtCore import QSize, Qt
        from PySide6.QtGui import QImage, QImageReader
    except ImportError as exc:
        raise RuntimeError("Image processing requires the optional PySide6 desktop runtime.") from exc

    try:
        QImageReader.setAllocationLimit(128)
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        original_size = reader.size()
        if not original_size.isValid():
            raise ValueError("Image dimensions could not be validated before decoding.")
        width, height = int(original_size.width()), int(original_size.height())
        if width <= 0 or height <= 0 or width * height > _MAX_IMAGE_PIXELS:
            raise ValueError("Image dimensions exceed the safe decoding limit.")
        if max_size and (width > int(max_size[0]) or height > int(max_size[1])):
            target_size = original_size.scaled(
                QSize(int(max_size[0]), int(max_size[1])),
                Qt.AspectRatioMode.KeepAspectRatio,
            )
            if target_size.isValid() and target_size != original_size:
                reader.setScaledSize(target_size)
        image = reader.read()
        if image.isNull():
            raise ValueError("Image could not be decoded safely.")
        if image.width() <= 0 or image.height() <= 0 or image.width() * image.height() > _MAX_IMAGE_PIXELS:
            raise ValueError("Decoded image dimensions exceed the safe limit.")
        if max_size and (image.width() > max_size[0] or image.height() > max_size[1]):
            image = image.scaled(
                int(max_size[0]), int(max_size[1]),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        return image.convertToFormat(QImage.Format.Format_RGB888)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Image could not be decoded safely.") from exc


def encode_qimage(image, image_format="PNG", quality=-1) -> bytes:
    from PySide6.QtCore import QByteArray, QBuffer, QIODevice
    from PySide6.QtGui import QImageWriter

    payload = QByteArray()
    buffer = QBuffer(payload)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("Could not allocate an in-memory image buffer.")
    try:
        writer = QImageWriter(buffer, str(image_format).lower().encode("ascii"))
        writer.setQuality(int(quality))
        if not writer.write(image):
            raise ValueError("Image encoding failed.")
        return bytes(payload)
    finally:
        buffer.close()


def _capture_region(rect):
    left, top, width, height = (int(value) for value in rect)
    if left < 0 or top < 0 or width <= 0 or height <= 0 or width * height > _MAX_IMAGE_PIXELS:
        raise ValueError("Screen capture rectangle is outside safe bounds.")
    try:
        import mss
        from PySide6.QtGui import QImage
    except ImportError as exc:
        raise RuntimeError("Screen capture requires the optional MSS and PySide6 desktop dependencies.") from exc
    try:
        with mss.mss() as capture:
            shot = capture.grab({"left": left, "top": top, "width": width, "height": height})
            image = QImage(
                shot.bgra, shot.width, shot.height, shot.width * 4,
                QImage.Format.Format_ARGB32,
            ).copy()
        if image.isNull() or image.width() != width or image.height() != height:
            raise RuntimeError("Screen capture returned unexpected dimensions.")
        return image
    except Exception as exc:
        raise RuntimeError("The requested screen region could not be captured locally.") from exc


def capture_screen_region(rect):
    return _capture_region(rect)


def capture_virtual_screen_image():
    try:
        import mss
        from PySide6.QtGui import QImage
    except ImportError as exc:
        raise RuntimeError("Screenshot capture requires the optional MSS and PySide6 desktop dependencies.") from exc
    try:
        with mss.mss() as capture:
            monitor = capture.monitors[0]
            shot = capture.grab(monitor)
            image = QImage(
                shot.bgra, shot.width, shot.height, shot.width * 4,
                QImage.Format.Format_ARGB32,
            ).copy()
        if image.isNull() or image.width() * image.height() > _MAX_IMAGE_PIXELS:
            raise RuntimeError("Captured desktop dimensions exceed the safe limit.")
        return image
    except Exception as exc:
        raise RuntimeError("The desktop could not be captured locally.") from exc


def tesseract_tsv(image, *, timeout_seconds=8, page_segmentation_mode=6) -> dict:
    executable = shutil.which("tesseract")
    if not executable:
        raise RuntimeError("The Tesseract OCR engine is not installed or not on PATH.")
    png = encode_qimage(image, "PNG")
    try:
        result = subprocess.run(
            [executable, "stdin", "stdout", "--psm", str(int(page_segmentation_mode)), "tsv"],
            input=png,
            capture_output=True,
            timeout=float(timeout_seconds),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Local Tesseract OCR exceeded its time limit.") from exc
    except OSError as exc:
        raise RuntimeError("The local Tesseract OCR engine could not be started.") from exc
    if result.returncode != 0:
        raise RuntimeError("Local Tesseract OCR failed.")
    try:
        decoded = result.stdout.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(decoded), delimiter="\t"))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise RuntimeError("Local Tesseract OCR returned malformed word data.") from exc
    if len(rows) > 20_000:
        raise RuntimeError("Local Tesseract OCR returned too many word records.")
    keys = ("text", "conf", "left", "top", "width", "height", "block_num", "par_num", "line_num")
    output = {key: [] for key in keys}
    for row in rows:
        if not row or not row.get("text", "").strip():
            continue
        try:
            for key in keys:
                output[key].append(row[key])
        except KeyError as exc:
            raise RuntimeError("Local Tesseract OCR returned incomplete word metadata.") from exc
    return output
