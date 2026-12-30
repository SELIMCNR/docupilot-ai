"""FastAPI entry point for DocuPilot AI."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse, Response

from app import __version__
from app.config import Settings
from app.config import settings as default_settings
from app.db import Database
from app.schemas import AskRequest, CompareRequest, SearchRequest
from app.services.compare import compare_documents
from app.services.documents import DocumentError, index_document_embeddings, ingest_document, remove_document
from app.services.embeddings import EmbeddingProviderError
from app.services.llm import LLMProviderError
from app.services.report_export import render_report_html, render_report_pdf
from app.services.retrieval import answer_question, search_documents


def _public_document(record: dict[str, Any], duplicate: bool = False) -> dict[str, Any]:
    return {
        "id": record["id"],
        "filename": record["filename"],
        "media_type": record["media_type"],
        "size_bytes": record["size_bytes"],
        "page_count": record["page_count"],
        "uploaded_at": record["uploaded_at"],
        "extracted_chars": record["extracted_chars"],
        "chunk_count": record.get("chunk_count", 0),
        "duplicate": duplicate,
    }


def create_app(app_settings: Settings | None = None) -> FastAPI:
    current_settings = app_settings or default_settings
    db = Database(current_settings.database_path)
    db.initialize()
    current_settings.storage_path.mkdir(parents=True, exist_ok=True)

    application = FastAPI(
        title="DocuPilot AI",
        description="Document intelligence API with source-grounded retrieval and comparison.",
        version=__version__,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )
    application.state.settings = current_settings
    application.state.db = db

    @application.exception_handler(DocumentError)
    async def document_error_handler(request, exc: DocumentError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(EmbeddingProviderError)
    async def embedding_error_handler(request, exc: EmbeddingProviderError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @application.get("/", tags=["system"])
    async def root():
        return {"name": "DocuPilot AI", "version": __version__, "docs": "/docs"}

    @application.get("/health", tags=["system"])
    async def health():
        result = db.health()
        if result["status"] != "ok":
            raise HTTPException(status_code=503, detail="Database integrity check failed.")
        result.pop("database", None)
        return result

    @application.post("/documents/upload", status_code=status.HTTP_201_CREATED, tags=["documents"])
    async def upload_document(file: Annotated[UploadFile, File()]):
        filename = file.filename or "document"
        content = await file.read(current_settings.max_upload_bytes + 1)
        await file.close()
        record, duplicate = ingest_document(
            db=db,
            settings=current_settings,
            filename=filename,
            content=content,
            content_type=file.content_type,
        )
        response = _public_document(record, duplicate=duplicate)
        return JSONResponse(status_code=200 if duplicate else 201, content=response)

    @application.get("/documents", tags=["documents"])
    async def list_documents():
        return [_public_document(item) for item in db.list_documents()]

    @application.get("/documents/{document_id}", tags=["documents"])
    async def get_document(document_id: str):
        record = db.get_document(document_id)
        if not record:
            raise HTTPException(status_code=404, detail="Document not found.")
        return _public_document(record)

    @application.get("/documents/{document_id}/chunks", tags=["documents"])
    async def list_document_chunks(
        document_id: str,
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
    ):
        document = db.get_document(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found.")
        chunks = db.get_document_chunks(document_id, limit=limit, offset=offset)
        return {
            "document_id": document_id,
            "filename": document["filename"],
            "total_chunks": document["chunk_count"],
            "offset": offset,
            "limit": limit,
            "results": chunks,
        }

    @application.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["documents"])
    async def delete_document(document_id: str):
        if not remove_document(db, document_id):
            raise HTTPException(status_code=404, detail="Document not found.")
        return None

    @application.get("/retrieval/status", tags=["retrieval"])
    async def retrieval_status():
        stats = db.get_embedding_stats()
        return {
            "default_mode": "bm25",
            "semantic_configured": bool(current_settings.embedding_api_key),
            "embedding_model": current_settings.embedding_model if current_settings.embedding_api_key else None,
            **stats,
        }

    @application.post("/documents/{document_id}/embeddings", tags=["retrieval"])
    async def rebuild_document_embeddings(document_id: str):
        if not current_settings.embedding_api_key:
            raise HTTPException(status_code=503, detail="Configure DOCUPILOT_EMBEDDING_API_KEY to build semantic indexes.")
        try:
            embedded = index_document_embeddings(db, document_id, current_settings)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "embedding_model": current_settings.embedding_model,
            "embedded_chunks": embedded,
        }

    @application.post("/search", tags=["retrieval"])
    async def search(request: SearchRequest):
        if request.document_ids:
            missing = [document_id for document_id in request.document_ids if not db.get_document(document_id)]
            if missing:
                raise HTTPException(status_code=404, detail="One or more selected documents were not found.")
        diagnostics: dict[str, Any] = {}
        results = search_documents(
            db, request.query, request.limit, request.document_ids,
            retrieval_mode=request.retrieval_mode,
            embedding_settings=current_settings,
            metadata=diagnostics,
        )
        return {
            "query": request.query,
            "result_count": len(results),
            "retrieval": diagnostics,
            "results": results,
        }

    @application.post("/chat/ask", tags=["retrieval"])
    async def ask(request: AskRequest):
        if request.document_ids:
            missing = [document_id for document_id in request.document_ids if not db.get_document(document_id)]
            if missing:
                raise HTTPException(status_code=404, detail="One or more selected documents were not found.")
        try:
            return answer_question(
                db, request.question, request.top_k, current_settings,
                document_ids=request.document_ids, retrieval_mode=request.retrieval_mode,
            )
        except LLMProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @application.post("/documents/compare", tags=["analysis"])
    async def compare(request: CompareRequest):
        if request.first_document_id == request.second_document_id:
            raise HTTPException(status_code=400, detail="Choose two different documents to compare.")
        try:
            return compare_documents(db, request.first_document_id, request.second_document_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail="One or both documents were not found.") from exc

    @application.get("/reports/{report_id}", tags=["analysis"])
    async def get_report(report_id: str):
        report = db.get_report(report_id)
        if not report:
            raise HTTPException(status_code=404, detail="Report not found.")
        return report

    @application.get("/reports/{report_id}/export", tags=["analysis"])
    async def export_report(report_id: str, format: str = Query(default="html", pattern="^(html|pdf)$")):
        report = db.get_report(report_id)
        if not report:
            raise HTTPException(status_code=404, detail="Report not found.")
        filename = f"docupilot-report-{report_id}"
        if format == "html":
            return Response(
                content=render_report_html(report),
                media_type="text/html; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}.html"'},
            )
        return Response(
            content=render_report_pdf(report),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
        )

    return application


app = create_app()
