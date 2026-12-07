"""Read CVs and job descriptions from PDF, DOCX, TXT or Markdown files."""

from __future__ import annotations

from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".text"}


class UnsupportedFileError(ValueError):
    pass


def read_document(path: str | Path) -> str:
    """Return the plain text of a document, choosing a reader by extension."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _read_pdf(path)
    if ext == ".docx":
        return _read_docx(path)
    if ext in {".txt", ".md", ".text", ""}:
        return path.read_text(encoding="utf-8", errors="replace")
    raise UnsupportedFileError(f"Unsupported file type '{ext}'. Use one of: {', '.join(sorted(SUPPORTED))}")


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _read_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)
