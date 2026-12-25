"""Explicit local desktop capture and OCR helpers."""
from pathlib import Path


def capture_screenshot(destination):
    from .image_processing import capture_virtual_screen_image
    raw_target = Path(destination).expanduser()
    if raw_target.exists() or raw_target.is_symlink():
        raise FileExistsError("Screenshot destination already exists; VICE will not overwrite it.")
    if raw_target.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("Screenshot filename must end in .png, .jpg or .jpeg.")
    target = raw_target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    image = capture_virtual_screen_image()
    if not image.save(str(target)):
        raise RuntimeError("The screenshot could not be saved.")
    return target, (image.width(), image.height())


def ocr_image(source):
    raw_path = Path(source).expanduser()
    if raw_path.is_symlink():
        raise ValueError("Symbolic-link images are not allowed.")
    path = raw_path.resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
        raise ValueError("Choose an existing PNG/JPEG/BMP/TIFF image.")
    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Image exceeds the 20 MB OCR limit.")
    from .image_processing import load_qimage, tesseract_tsv
    image = load_qimage(path, max_size=(2400, 2400), max_source_bytes=20 * 1024 * 1024)
    data = tesseract_tsv(image, timeout_seconds=20, page_segmentation_mode=6)
    words = [str(word).strip() for word in data.get("text", []) if str(word).strip()]
    text = " ".join(words)
    return text[:30000] if text else "No readable text was detected."


def list_windows():
    try:
        import pygetwindow
    except ImportError:
        return "Window inventory requires optional pygetwindow (install_desktop.bat)."
    try:
        titles = [str(title).strip() for title in pygetwindow.getAllTitles() if str(title).strip()]
    except Exception as exc:
        return f"Window inventory unavailable: {type(exc).__name__}: {exc}"
    return "OPEN WINDOWS (read-only)\n" + ("\n".join(f"- {title[:180]}" for title in titles[:100]) or "No titled windows found.")
