from pathlib import Path
from .policy import MAX_READ_BYTES, MAX_TEXT_CHARS, READABLE_EXTENSIONS

def extract_document_text(path_text):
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
        for page in reader.pages[:100]:
            parts.append(page.extract_text() or "")
        text = "\n\n".join(parts)
    elif suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("DOCX support is optional. Install python-docx using install_and_run.bat.") from exc
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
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
                        parts.append(" | ".join(cells))
                    if sum(len(part) for part in parts) >= MAX_TEXT_CHARS:
                        break
                if sum(len(part) for part in parts) >= MAX_TEXT_CHARS:
                    break
        finally:
            workbook.close()
        text = "\n".join(parts)
    else:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    return text[:MAX_TEXT_CHARS]
