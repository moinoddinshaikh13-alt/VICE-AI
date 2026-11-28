"""Explicit local desktop capture and OCR helpers."""
from pathlib import Path


def capture_screenshot(destination):
    try:
        import pyautogui
    except ImportError as exc:
        raise RuntimeError("Install optional desktop extras (install_desktop.bat) for screenshot capture.") from exc
    target = Path(destination).expanduser().resolve()
    if target.exists():
        raise FileExistsError("Screenshot destination already exists; VICE will not overwrite it.")
    if target.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("Screenshot filename must end in .png, .jpg or .jpeg.")
    target.parent.mkdir(parents=True, exist_ok=True)
    image = pyautogui.screenshot()
    image.save(target)
    return target, image.size


def ocr_image(source):
    path = Path(source).expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
        raise ValueError("Choose an existing PNG/JPEG/BMP/TIFF image.")
    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Image exceeds the 20 MB OCR limit.")
    try:
        from PIL import Image
        import pytesseract
    except ImportError as exc:
        raise RuntimeError("OCR requires optional Pillow and pytesseract extras, plus the Tesseract OCR engine installed on Windows.") from exc
    with Image.open(path) as image:
        image.thumbnail((2400, 2400))
        text = pytesseract.image_to_string(image, timeout=20)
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
