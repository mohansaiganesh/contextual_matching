"""Extract plain text from uploaded resumes."""

from __future__ import annotations

import io
from pathlib import Path

SUPPORTED_EXTENSIONS = (".txt", ".pdf", ".docx")
MAX_FILE_BYTES = 5 * 1024 * 1024


class DocumentError(ValueError):
    """The file cannot be used as a resume. The message is safe to show to the user."""


def clean_text(text: str) -> str:
    """Collapse whitespace. BM25 splits on single spaces, so line breaks would glue words."""
    return " ".join(text.split())


def extract_text(filename: str, content: bytes) -> str:
    """The text to rank, on one line."""
    return clean_text(read_text(filename, content))


def read_text(filename: str, content: bytes) -> str:
    """The text to show to a person, with its line breaks."""
    extension = Path(filename).suffix.lower()
    readers = {".txt": _read_txt, ".pdf": _read_pdf, ".docx": _read_docx}
    if extension not in readers:
        supported = ", ".join(SUPPORTED_EXTENSIONS)
        raise DocumentError(f"{filename}: unsupported file type. Use {supported}.")
    try:
        text = readers[extension](content)
    except Exception as error:
        raise DocumentError(f"{filename}: the file could not be read.") from error
    if not text.strip():
        hint = " It may be a scanned image." if extension == ".pdf" else ""
        raise DocumentError(f"{filename}: no text found.{hint}")
    return text


def _read_txt(content: bytes) -> str:
    return content.decode("utf-8-sig", errors="ignore")


def _read_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)


def _read_docx(content: bytes) -> str:
    from docx import Document
    from docx.table import Table

    parts = []
    for block in Document(io.BytesIO(content)).iter_inner_content():
        if isinstance(block, Table):
            parts.extend(cell.text for row in block.rows for cell in row.cells)
        else:
            parts.append(block.text)
    return "\n".join(parts)
