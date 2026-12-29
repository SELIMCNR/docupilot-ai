"""Safe document ingestion, text extraction, chunking and file lifecycle."""
from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path

import pymupdf as fitz

from app.config import Settings
from app.db import Database, utc_now
from app.services.embeddings import embed_texts

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
MIME_TYPES = {".pdf": "application/pdf", ".txt": "text/plain", ".md": "text/markdown"}


class DocumentError(ValueError):
    """A user-correctable document ingestion error."""


def _safe_filename(filename: str) -> str:
    name = Path(filename or "document").name
    name = re.sub(r"[^\w.() -]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:160] or "document"


def _extract_pages(content: bytes, extension: str, max_pdf_pages: int) -> list[tuple[int, str]]:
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
            if pdf.page_count > max_pdf_pages:
                raise DocumentError(f"The PDF exceeds the {max_pdf_pages}-page limit.")
            pages = [(index + 1, page.get_text("text").strip()) for index, page in enumerate(pdf)]
        finally:
            pdf.close()
        if not any(text for _, text in pages):
            raise DocumentError("No selectable text was found. Scanned PDFs need OCR, which is not enabled.")
        return pages

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentError("Text files must use UTF-8 encoding.") from exc
    text = text.replace("\x00", "").strip()
    if not text:
        raise DocumentError("The document is empty.")
    return [(1, text)]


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
        next_start = max(start + 1, end - overlap)
        start = next_start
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
        raise DocumentError("Unsupported file type. Upload a PDF, TXT or Markdown file.")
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

    pages = _extract_pages(content, extension, settings.max_pdf_pages)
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
        "page_count": len(pages),
        "uploaded_at": uploaded_at,
        "extracted_chars": sum(len(text) for _, text in pages),
    }
    chunks: list[dict] = []
    for page_number, page_text in pages:
        for index, part in enumerate(_split_text(page_text, settings.chunk_size, settings.chunk_overlap)):
            chunks.append({
                "id": str(uuid.uuid4()),
                "page_number": page_number,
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
