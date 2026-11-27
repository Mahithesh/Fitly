"""Turn an uploaded resume file into plain text.

PDF, DOCX, and TXT are supported. Scanned PDFs contain images, not text,
and this project does not run OCR, so they are rejected with a clear message.
"""

import io
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARACTERS = 30_000
SUPPORTED = {".pdf", ".docx", ".txt"}


class ResumeError(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise ResumeError("Upload a PDF, DOCX, or TXT file. Older .doc files are not supported.")
    if not data:
        raise ResumeError("The uploaded file is empty.")
    if len(data) > MAX_BYTES:
        raise ResumeError("The file is larger than 5 MB.")

    if suffix == ".pdf":
        text = _pdf_text(data)
    elif suffix == ".docx":
        text = _docx_text(data)
    else:
        text = _plain_text(data)

    lines = [" ".join(line.split()) for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    if len(cleaned) < 40:
        raise ResumeError(
            "No readable text was found. If this is a scanned PDF, export it as a text PDF or DOCX; "
            "this app does not run OCR."
        )
    return cleaned[:MAX_CHARACTERS]


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ResumeError("The PDF is password protected. Upload an unlocked copy.")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except PdfReadError as exc:
        raise ResumeError(f"The PDF could not be read: {exc}") from exc


def _docx_text(data: bytes) -> str:
    from docx import Document

    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeError("The DOCX file could not be opened.") from exc
    lines = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _plain_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")
