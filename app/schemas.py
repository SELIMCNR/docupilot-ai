"""API request and response contracts."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: str
    filename: str
    media_type: str
    size_bytes: int
    page_count: int
    uploaded_at: str
    extracted_chars: int
    chunk_count: int = 0
    duplicate: bool = False


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)
    document_ids: list[str] | None = Field(default=None, max_length=50)
    retrieval_mode: Literal["bm25", "semantic", "hybrid"] = "bm25"


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    excerpt: str
    rank: float


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)
    document_ids: list[str] | None = Field(default=None, max_length=50)
    retrieval_mode: Literal["bm25", "semantic", "hybrid"] = "bm25"


class Citation(BaseModel):
    source_id: str
    document_id: str
    filename: str
    page_number: int
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    mode: str
    citations: list[Citation]


class CompareRequest(BaseModel):
    first_document_id: str
    second_document_id: str


class ErrorResponse(BaseModel):
    detail: str
