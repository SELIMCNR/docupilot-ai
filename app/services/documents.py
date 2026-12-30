"""Safe document ingestion, text extraction, chunking and file lifecycle."""
from __future__ import annotations

import hashlib
import re
import uuid
from io import BytesIO
from pathlib import Path

import pymupdf as fitz
from docx import Document as DocxDocument

from app.config import Settings
from app.db import Database, utc_now
from app.services.embeddings import embed_texts

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class DocumentError(ValueError):
    """A user-correctable document ingestion error."""


def _safe_filename(filename: str) -> str:
    name = Path(filename or "document").name
    name = re.sub(r"[^\w.() -]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:160] or "document"


def _extract_sections(content: bytes, extension: str, settings: Settings) -> list[tuple[int, str, str]]:
    """Return (unit number, source location, text) tuples for each source section."""
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise DocumentError("The file extension is PDF, but the file signature is invalid.")
        try:
            pdf = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise DocumentError("The PDF could not be opened. It may be damaged or invalid.") from exc
        try:
            if pdf.is_encrypted:
                raise DocumentError("Password-protected PDFs are not supported in this version.")
            if pdf.page_count == 0:
                raise DocumentError("The PDF contains no pages.")
            if pdf.page_count > settings.max_pdf_pages:
                raise DocumentError(f"The PDF exceeds the {settings.max_pdf_pages}-page limit.")
            sections = []
            for index, page in enumerate(pdf, start=1):
                text = page.get_text("text").strip()
                if not text and settings.ocr_enabled:
                    try:
                        import pytesseract
                        from PIL import Image
                    except ImportError as exc:
                        raise DocumentError(
                            "OCR is enabled but optional dependencies are missing. Install with: pip install -e '.[ocr]'."
                        ) from exc
                    try:
                        image_bytes = page.get_pixmap(dpi=220, alpha=False).tobytes("png")
                        image = Image.open(BytesIO(image_bytes))
                        text = pytesseract.image_to_string(image, lang=settings.ocr_languages).strip()
                    except pytesseract.TesseractNotFoundError as exc:
                        raise DocumentError(
                            "Tesseract OCR executable was not found. Install Tesseract and add it to PATH."
                        ) from exc
                    except pytesseract.TesseractError as exc:
                        raise DocumentError(
                            "Tesseract OCR failed. Check that the requested language packs are installed."
                        ) from exc
                if text:
                    sections.append((index, f"Page {index}", text))
        finally:
            pdf.close()
        if not sections:
            if settings.ocr_enabled:
                raise DocumentError("No readable text was found, even after OCR.")
            raise DocumentError("No selectable text was found. Enable OCR to process scanned PDFs.")
        return sections

    if extension == ".docx":
        if not content.startswith(b"PK"):
            raise DocumentError("The file extension is DOCX, but the file is not a valid Office document.")
        try:
            document = DocxDocument(BytesIO(content))
        except Exception as exc:
            raise DocumentError("The DOCX document could not be opened. It may be damaged or invalid.") from exc
        sections: list[tuple[int, str, str]] = []
        unit_number = 0
        for paragraph_number, paragraph in enumerate(document.paragraphs, start=1):
            text = paragraph.text.strip()
            if not text:
                continue
            unit_number += 1
            style = getattr(paragraph.style, "name", "Text") if paragraph.style else "Text"
            location = f"Paragraph {paragraph_number}"
            if style and style != "Normal":
                location += f" ({style})"
            sections.append((unit_number, location, text))
        for table_number, table in enumerate(document.tables, start=1):
            for row_number, row in enumerate(table.rows, start=1):
                cells = [cell.text.strip().replace("\n", " / ") for cell in row.cells]
                text = " | ".join(value for value in cells if value)
                if text:
                    unit_number += 1
                    sections.append((unit_number, f"Table {table_number}, Row {row_number}", text))
        if not sections:
            raise DocumentError("The DOCX document contains no readable paragraphs or table rows.")
        return sections

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentError("Text files must use UTF-8 encoding.") from exc
    text = text.replace("\x00", "").strip()
    if not text:
        raise DocumentError("The document is empty.")
    return [(1, "Text file", text)]


def _split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Chunk overlap must be smaller than chunk size.")
    normalized = re.sub(r"\r\n?", "\n", text).strip()
    if not normalized:
        return []
    chunks: list[str] = []
    start = 0
    length = len(normalized)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            boundary = max(
                normalized.rfind("\n\n", start, end),
                normalized.rfind("\n", start, end),
                normalized.rfind(". ", start, end),
                normalized.rfind("? ", start, end),
                normalized.rfind("! ", start, end),
            )
            if boundary > start + chunk_size // 2:
                end = boundary + (2 if normalized[boundary:boundary + 2] in {"\n\n", ". ", "? ", "! "} else 1)
        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(start + 1, end - overlap)
    return chunks


def ingest_document(
    db: Database,
    settings: Settings,
    filename: str,
    content: bytes,
    content_type: str | None = None,
) -> tuple[dict, bool]:
    safe_name = _safe_filename(filename)
    extension = Path(safe_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentError("Unsupported file type. Upload a PDF, DOCX, TXT or Markdown file.")
    if not content:
        raise DocumentError("The uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise DocumentError(f"The file exceeds the {max_mb} MB upload limit.")

    digest = hashlib.sha256(content).hexdigest()
    existing = db.find_by_hash(digest)
    if existing:
        existing["chunk_count"] = len(db.get_document_chunks(existing["id"]))
        return existing, True

    sections = _extract_sections(content, extension, settings)
    document_id = str(uuid.uuid4())
    stored_name = f"{document_id}{extension}"
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    stored_path = settings.storage_path / stored_name
    stored_path.write_bytes(content)

    uploaded_at = utc_now()
    document = {
        "id": document_id,
        "filename": safe_name,
        "media_type": MIME_TYPES[extension],
        "size_bytes": len(content),
        "sha256": digest,
        "stored_path": str(stored_path.resolve()),
        "page_count": len(sections),
        "uploaded_at": uploaded_at,
        "extracted_chars": sum(len(text) for _, _, text in sections),
    }
    chunks: list[dict] = []
    for unit_number, source_location, section_text in sections:
        for index, part in enumerate(_split_text(section_text, settings.chunk_size, settings.chunk_overlap)):
            chunks.append({
                "id": str(uuid.uuid4()),
                "page_number": unit_number,
                "source_location": source_location,
                "chunk_index": index,
                "content": part,
            })
    if not chunks:
        stored_path.unlink(missing_ok=True)
        raise DocumentError("No searchable text could be extracted from this document.")
    try:
        db.add_document(document, chunks)
    except Exception:
        stored_path.unlink(missing_ok=True)
        raise
    return {**document, "chunk_count": len(chunks)}, False


def index_document_embeddings(db: Database, document_id: str, settings: Settings) -> int:
    """Create or refresh embeddings for every chunk belonging to a document."""
    if not db.get_document(document_id):
        raise LookupError("Document not found.")
    if not settings.embedding_api_key:
        raise ValueError("No embedding API key is configured.")
    chunks = []
    offset = 0
    while True:
        page = db.get_document_chunks(document_id, limit=100, offset=offset)
        if not page:
            break
        chunks.extend(page)
        offset += len(page)
        if len(page) < 100:
            break
    if not chunks:
        return 0
    vectors = embed_texts([chunk["content"] for chunk in chunks], settings)
    if len(vectors) != len(chunks):
        raise ValueError("The embedding provider returned an incomplete result.")
    records = [
        (chunk["id"], settings.embedding_model, vector)
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    return db.upsert_chunk_embeddings(records)


def remove_document(db: Database, document_id: str) -> bool:
    record = db.delete_document(document_id)
    if not record:
        return False
    Path(record["stored_path"]).unlink(missing_ok=True)
    return True
