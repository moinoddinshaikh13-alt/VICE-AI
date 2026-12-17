from pathlib import Path
import re
from .policy import MAX_READ_BYTES, MAX_TEXT_CHARS, READABLE_EXTENSIONS

def extract_document_text(path_text, *, include_anchors=False):
    path = Path(path_text)
    if not path.is_file() or path.is_symlink():
        raise ValueError("Document is not a regular file.")
    suffix = path.suffix.lower()
    if suffix not in READABLE_EXTENSIONS:
        raise ValueError(f"Unsupported format: {suffix}")
    if path.stat().st_size > MAX_READ_BYTES:
        raise ValueError("Document exceeds the 10 MB limit.")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("PDF support is optional. Install pypdf using install_and_run.bat.") from exc
        reader = PdfReader(str(path), strict=False)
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
            for sheet in workbook.worksheets[:10]:
                parts.append(f"[Sheet: {sheet.title}]")
                for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                    if row_index > 500:
                        parts.append("[Sheet truncated after 500 rows.]")
                        break
                    cells = ["" if value is None else str(value)[:300] for value in row[:50]]
                    if any(cells):
                        row_text = " | ".join(cells)
                        parts.append(
                            (f"[Sheet: {sheet.title}, row {row_index}] " if include_anchors else "")
                            + row_text
                        )
                    if sum(len(part) for part in parts) >= MAX_TEXT_CHARS:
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

    return text[:MAX_TEXT_CHARS]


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
