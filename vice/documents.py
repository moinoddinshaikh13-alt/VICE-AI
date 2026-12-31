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


def find_unicode_font(font_roots=None):
    """Find a locally installed Unicode TrueType font for searchable PDF text."""
    roots = list(font_roots) if font_roots is not None else [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/liberation2"),
        Path("/usr/share/fonts/truetype/noto"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".local/share/fonts",
        Path.home() / ".fonts",
    ]
    preferred = (
        "arial.ttf", "segoeui.ttf", "calibri.ttf",
        "DejaVuSans.ttf", "LiberationSans-Regular.ttf",
        "NotoSans-Regular.ttf",
    )
    patterns = (
        "*Arial*.ttf", "*SegoeUI*.ttf", "*DejaVuSans.ttf",
        "*LiberationSans-Regular.ttf", "*NotoSans-Regular.ttf",
    )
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
    """Export user-approved searchable text as a PDF without overwriting files."""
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
        from fpdf import FPDF
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires the optional fpdf2 document runtime. Run install_document_extras.bat."
        ) from exc

    font_family = "Helvetica"
    shaping = False
    all_text = body + safe_title
    has_devanagari = any("\u0900" <= char <= "\u097f" for char in all_text)
    needs_unicode_font = any(ord(char) > 127 for char in all_text)
    font_path = None
    if needs_unicode_font:
        font_path = find_devanagari_font() if has_devanagari else find_unicode_font()
        if font_path is None:
            if has_devanagari:
                raise RuntimeError(
                    "Hindi/Devanagari PDF text needs a supported Windows or Noto Sans Devanagari font."
                )
            raise RuntimeError(
                "This PDF contains Unicode characters but no supported Arial, DejaVu Sans or Noto Sans font was found."
            )
        try:
            import uharfbuzz  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Unicode PDF text shaping is unavailable. Run install_document_extras.bat."
            ) from exc
        font_family = "VICEUnicode"
        shaping = True

    pdf = FPDF(unit="mm", format="A4")
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_title(safe_title)
    pdf.set_author("VICE AI")
    if shaping:
        pdf.add_font(family=font_family, style="", fname=str(font_path))
        pdf.add_font(family=font_family, style="B", fname=str(font_path))
        pdf.set_text_shaping(True)
    pdf.add_page()

    def set_font(size, *, bold=False, code=False):
        family = "Courier" if code and not shaping else font_family
        pdf.set_font(family=family, style="B" if bold else "", size=size)

    set_font(16, bold=True)
    pdf.cell(0, 10, safe_title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    in_code = False
    code_lines = []
    paragraph_lines = []

    def flush_paragraph():
        if paragraph_lines:
            set_font(9.5)
            pdf.multi_cell(0, 5, " ".join(paragraph_lines), align="L")
            pdf.ln(1)
            paragraph_lines.clear()

    def flush_code():
        if code_lines:
            set_font(8, code=True)
            pdf.set_fill_color(241, 244, 248)
            pdf.multi_cell(0, 4.5, "\n".join(code_lines), fill=True, align="L")
            pdf.ln(2)
            code_lines.clear()

    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        if line.strip().startswith(chr(96) * 3):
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
            set_font(16 if level == 1 else 12, bold=True)
            pdf.multi_cell(0, 7 if level == 1 else 6, heading, align="L")
            pdf.ln(1)
        elif line.lstrip().startswith(("- ", "* ", "• ")):
            flush_paragraph()
            bullet = line.lstrip()[2:].strip()
            set_font(9.5)
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(0, 5, "• " + bullet, align="L")
            pdf.ln(1)
        else:
            paragraph_lines.append(line.strip())
    flush_paragraph()
    flush_code()

    payload = bytes(pdf.output())
    if not payload.startswith(b"%PDF-") or len(payload) > 20 * 1024 * 1024:
        raise RuntimeError("PDF generation produced an invalid or oversized document.")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target
