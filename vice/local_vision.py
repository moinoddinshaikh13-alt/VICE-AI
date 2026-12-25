"""Local-only image preprocessing for Ollama vision requests."""
from __future__ import annotations

from pathlib import Path


_ALLOWED = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
_MAX_SOURCE = 20 * 1024 * 1024
_MAX_OUTPUT = 12 * 1024 * 1024


def prepare_local_image(path_text: str, allowed_roots=None) -> tuple[bytes, tuple[int, int]]:
    raw_path = Path(path_text).expanduser()
    if raw_path.is_symlink():
        raise ValueError("Symbolic-link images are not allowed.")
    path = raw_path.resolve(strict=True)
    if allowed_roots is not None:
        permitted = False
        for root_text in allowed_roots:
            try:
                allowed = Path(root_text).expanduser().resolve(strict=True)
                if path == allowed or allowed in path.parents:
                    permitted = True
                    break
            except OSError:
                continue
        if not permitted:
            raise PermissionError("Image must be inside one of VICE's configured search roots.")
    if not path.is_file() or path.suffix.lower() not in _ALLOWED:
        raise ValueError("Choose an existing PNG, JPEG, BMP, WEBP or TIFF image.")
    if path.stat().st_size <= 0 or path.stat().st_size > _MAX_SOURCE:
        raise ValueError("Image must be 1 byte–20 MB.")
    from .image_processing import encode_qimage, load_qimage
    try:
        image = load_qimage(path, max_size=(2048, 2048), max_source_bytes=_MAX_SOURCE)
        dimensions = (image.width(), image.height())
        data = encode_qimage(image, "JPEG", 85)
    except Exception as exc:
        if isinstance(exc, ValueError):
            raise
        raise ValueError("Image could not be decoded safely.") from exc
    if not data or len(data) > _MAX_OUTPUT:
        raise ValueError("Preprocessed image exceeds the 12 MB vision request limit.")
    return data, dimensions


def analyze_local_image(client, image_path: str, question: str, model: str, allowed_roots=None):
    if not isinstance(question, str) or not question.strip() or len(question) > 4000:
        raise ValueError("Provide a question of 1–4,000 characters.")
    image_bytes, dimensions = prepare_local_image(image_path, allowed_roots=allowed_roots)
    result = client.chat_with_image(image_bytes, question, model=model)
    return f"LOCAL VISION MODEL: {model}\nImage dimensions sent: {dimensions[0]}×{dimensions[1]}\n\n{result}"
