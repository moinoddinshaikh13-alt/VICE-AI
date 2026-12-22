from pathlib import Path
import os
import re
from .policy import MAX_READ_BYTES, MAX_TEXT_CHARS, READABLE_EXTENSIONS

SOURCE_TRUNCATION_MARKER = "[VICE: SOURCE EXTRACTION TRUNCATED"

def find_devanagari_font(font_roots=None):
    """Find a locally installed Devanagari TrueType font for PDF text shaping."""
    roots = list(font_roots) if font_roots is not None else [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("/usr/share/fonts/truetype/noto"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".local/share/fonts",
        Path.home() / ".fonts",
    ]
    preferred = (
        "Nirmala.ttf", "mangal.ttf", "Aparajita.ttf",
        "NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari.ttf",
    )
    patterns = ("*Devanagari*.ttf", "*Mangal*.ttf", "*Nirmala*.ttf")
    for root in roots:
        root = Path(root).expanduser()
        if not root.is_dir():
            continue
        for filename in preferred:
            candidate = root / filename
            if candidate.is_file():
                return candidate
        for pattern in patterns:
            for candidate in sorted(root.glob(pattern)):
                if candidate.is_file():
                    return candidate
    return None


def extract_document_text(path_text, *, include_anchors=False):
    path = Path(path_text)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Document is not a regular file.")
    suffix = path.suffix.lower()
    if suffix not in READABLE_EXTENSIONS:
        raise ValueError(f"Unsupported format: {suffix}")
    if path.stat().st_size > MAX_READ_BYTES:
        raise ValueError("Document exceeds the 10 MB limit.")

    truncation_reasons = []
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("PDF support is optional. Install pypdf using install_and_run.bat.") from exc
        reader = PdfReader(str(path), strict=False)
        if len(reader.pages) > 100:
            truncation_reasons.append(
                f"PDF page limit reached (first 100 of {len(reader.pages)} pages)"
            )
        parts = []
        for page_number, page in enumerate(reader.pages[:100], start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                parts.append(
                    f"[PDF page {page_number}]\n{page_text}" if include_anchors else page_text
                )
        text = "\n\n".join(parts)
    elif suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("DOCX support is optional. Install python-docx using install_and_run.bat.") from exc
        doc = Document(str(path))
        parts = [
            (f"[Paragraph {index}] " if include_anchors else "") + paragraph.text
            for index, paragraph in enumerate(doc.paragraphs, start=1)
            if paragraph.text
        ]
        for table_index, table in enumerate(doc.tables, start=1):
            for row_index, row in enumerate(table.rows, start=1):
                row_text = " | ".join(cell.text for cell in row.cells)
                parts.append(
                    (f"[Table {table_index}, row {row_index}] " if include_anchors else "")
                    + row_text
                )
        text = "\n".join(parts)
    elif suffix == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise RuntimeError("XLSX support is optional. Run install_document_extras.bat.") from exc
        workbook = load_workbook(str(path), read_only=True, data_only=True)
        parts = []
        try:
            if len(workbook.worksheets) > 10:
                truncation_reasons.append(
                    f"workbook sheet limit reached (first 10 of {len(workbook.worksheets)} sheets)"
                )
            for sheet in workbook.worksheets[:10]:
                parts.append(f"[Sheet: {sheet.title}]")
                for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                    if row_index > 500:
                        parts.append("[Sheet truncated after 500 rows.]")
                        truncation_reasons.append(
                            f"sheet {sheet.title!r} exceeded the 500-row limit"
                        )
                        break
                    if len(row) > 50:
                        truncation_reasons.append(
                            f"sheet {sheet.title!r} exceeded the 50-column limit"
                        )
                    if any(value is not None and len(str(value)) > 300 for value in row[:50]):
                        truncation_reasons.append(
                            f"sheet {sheet.title!r} contained a cell exceeding 300 characters"
                        )
                    cells = ["" if value is None else str(value)[:300] for value in row[:50]]
                    if any(cells):
                        row_text = " | ".join(cells)
                        parts.append(
                            (f"[Sheet: {sheet.title}, row {row_index}] " if include_anchors else "")
                            + row_text
                        )
                    if sum(len(part) for part in parts) >= MAX_TEXT_CHARS:
                        truncation_reasons.append("workbook text-size limit reached")
                        break
                if sum(len(part) for part in parts) >= MAX_TEXT_CHARS:
                    break
        finally:
            workbook.close()
        text = "\n".join(parts)
    else:
        raw_text = path.read_text(encoding="utf-8-sig", errors="replace")
        text = (
            "\n".join(
                f"[Line {line_number}] {line}"
                for line_number, line in enumerate(raw_text.splitlines(), start=1)
            )
            if include_anchors else raw_text
        )

    if len(text) > MAX_TEXT_CHARS:
        truncation_reasons.append(
            f"extracted text exceeded the {MAX_TEXT_CHARS:,}-character limit"
        )
    if truncation_reasons:
        reasons = "; ".join(dict.fromkeys(truncation_reasons))
        notice = (
            f"\n\n{SOURCE_TRUNCATION_MARKER} — {reasons}. "
            "Remaining content was not included in the analysis.]"
        )
        text = text[:max(0, MAX_TEXT_CHARS - len(notice))] + notice
    else:
        text = text[:MAX_TEXT_CHARS]
    return text

_DOCUMENT_CITATION_PATTERN = re.compile(
    r"\[(PDF page \d+|Paragraph \d+|Table \d+, row \d+|"
    r"Sheet: [^\]\r\n]+, row \d+|Line \d+)\]"
)
_POTENTIAL_CITATION_PATTERN = re.compile(r"\[([^\]\r\n]{1,120})\]")
_CITATION_LIKE_LABEL = re.compile(
    r"^(?:pdf\s+page|page|paragraph|para|table|sheet|line|source|[sd]\d+|\d+)\b",
    re.I,
)


def validate_document_citations(answer, source_text):
    """Keep exact source anchors and remove unsupported citation-like labels."""
    allowed = set(_DOCUMENT_CITATION_PATTERN.findall(str(source_text or "")))
    removed = 0

    def keep_or_remove(match):
        nonlocal removed
        label = match.group(1).strip()
        if label in allowed:
            return match.group(0)
        if _CITATION_LIKE_LABEL.match(label):
            removed += 1
            return ""
        return match.group(0)

    cleaned = _POTENTIAL_CITATION_PATTERN.sub(keep_or_remove, str(answer or ""))
    return cleaned, removed


def export_document_pdf(content, destination, *, title="VICE Document Analysis"):
    """Export searchable text as a PDF through Qt's native PDF and text-layout engines."""
    import html
    import math
    import os
    from pathlib import Path

    body = str(content or "").strip()
    if not body:
        raise ValueError("There is no analysis text to export.")
    if len(body) > 200_000:
        raise ValueError("PDF export text exceeds the 200,000-character limit.")
    safe_title = str(title or "VICE Document Analysis")[:300]
    target = Path(destination).expanduser()
    if target.suffix.lower() != ".pdf":
        raise ValueError("Choose a PDF (.pdf) output file.")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        raise FileExistsError("VICE will not overwrite an existing PDF export.")

    try:
        from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QRectF, QSizeF, QMarginsF
        from PySide6.QtGui import (
            QFont, QFontDatabase, QPageLayout, QPageSize,
            QPainter, QPdfWriter, QTextDocument,
        )
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires the optional PySide6 desktop runtime. Run install_desktop.bat."
        ) from exc

    font_family = "Segoe UI"
    if any("\u0900" <= char <= "\u097f" for char in body + safe_title):
        font_path = find_devanagari_font()
        if font_path is None:
            raise RuntimeError(
                "Hindi/Devanagari PDF text needs a supported Windows or Noto Sans Devanagari font."
            )
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        if not families:
            raise RuntimeError("The selected Devanagari font could not be registered with Qt.")
        font_family = families[0]

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>",
        "body { color:#202938; font-family:'" + html.escape(font_family, quote=True) + "'; font-size:9.5pt; }",
        "h1 { font-size:16pt; text-align:center; margin:0 0 18pt 0; color:#142033; }",
        "h2 { font-size:12pt; margin:12pt 0 5pt 0; color:#142033; }",
        "p { margin:0 0 6pt 0; line-height:1.35; }",
        "pre { white-space:pre-wrap; font-family:Consolas,monospace; font-size:8pt; background:#F1F4F8; padding:6pt; }",
        ".bullet { margin-left:14pt; }",
        "</style></head><body>",
        "<h1>" + html.escape(safe_title) + "</h1>",
    ]
    in_code = False
    code_lines = []
    paragraph_lines = []

    def flush_paragraph():
        if paragraph_lines:
            parts.append("<p>" + html.escape(" ".join(paragraph_lines)) + "</p>")
            paragraph_lines.clear()

    def flush_code():
        if code_lines:
            parts.append("<pre>" + html.escape("\n".join(code_lines)) + "</pre>")
            code_lines.clear()

    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        if line.strip().startswith("```"):
            flush_paragraph()
            if in_code:
                flush_code()
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not line.strip():
            flush_paragraph()
            continue
        if line.startswith("#"):
            flush_paragraph()
            level = len(line) - len(line.lstrip("#"))
            heading = line[level:].strip()
            parts.append("<h2>" + html.escape(heading) + "</h2>")
        elif line.lstrip().startswith(("- ", "* ", "• ")):
            flush_paragraph()
            bullet = line.lstrip()[2:].strip()
            parts.append("<p class='bullet'>• " + html.escape(bullet) + "</p>")
        else:
            paragraph_lines.append(line.strip())
    flush_paragraph()
    flush_code()
    parts.append("</body></html>")

    payload = QByteArray()
    buffer = QBuffer(payload)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("Could not allocate an in-memory PDF buffer.")
    painter = None
    writer = None
    try:
        writer = QPdfWriter(buffer)
        writer.setResolution(144)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setPageMargins(
            QMarginsF(18, 18, 18, 18),
            QPageLayout.Unit.Millimeter,
        )
        writer.setTitle(safe_title)
        writer.setCreator("VICE AI")

        document = QTextDocument()
        document.setDefaultFont(QFont(font_family, 10))
        document.setDocumentMargin(0)
        document.setHtml("".join(parts))
        page_rect = writer.pageLayout().paintRectPixels(writer.resolution())
        page_width = float(page_rect.width())
        page_height = float(page_rect.height())
        if page_width <= 0 or page_height <= 0:
            raise RuntimeError("Qt returned an invalid PDF page layout.")
        document.setPageSize(QSizeF(page_width, page_height))
        page_count = max(1, int(document.pageCount()))

        painter = QPainter(writer)
        if not painter.isActive():
            raise RuntimeError("Qt could not start the PDF painter.")
        for page in range(page_count):
            if page and not writer.newPage():
                raise RuntimeError("Qt could not create the next PDF page.")
            painter.save()
            painter.translate(float(page_rect.left()), float(page_rect.top()) - page * page_height)
            document.drawContents(
                painter,
                QRectF(0, page * page_height, page_width, page_height),
            )
            painter.restore()
        if not painter.end():
            raise RuntimeError("Qt could not finalize the PDF document.")
        painter = None
        writer = None
        buffer.close()
        pdf_bytes = bytes(payload)
        if not pdf_bytes.startswith(b"%PDF-") or len(pdf_bytes) > 20 * 1024 * 1024:
            raise RuntimeError("Qt produced an invalid or oversized PDF.")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        descriptor = os.open(target, flags, 0o600)
        created = True
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(pdf_bytes)
                output.flush()
                os.fsync(output.fileno())
        except Exception:
            if created:
                target.unlink(missing_ok=True)
            raise
    finally:
        if painter is not None and painter.isActive():
            painter.end()
        if buffer.isOpen():
            buffer.close()
    return target
