"""Environment-backed application settings."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value")


def _env_int(name: str, default: int, *, allow_zero: bool = False) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < 0 or (value == 0 and not allow_zero):
        qualifier = "non-negative" if allow_zero else "greater than zero"
        raise ValueError(f"{name} must be {qualifier}")
    return value


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path(os.getenv("DOCUPILOT_DB", str(PROJECT_ROOT / "data" / "docupilot.db")))
    storage_path: Path = Path(os.getenv("DOCUPILOT_STORAGE", str(PROJECT_ROOT / "data" / "uploads")))
    max_upload_bytes: int = _env_int("DOCUPILOT_MAX_UPLOAD_MB", 20) * 1024 * 1024
    max_pdf_pages: int = _env_int("DOCUPILOT_MAX_PDF_PAGES", 500)
    chunk_size: int = _env_int("DOCUPILOT_CHUNK_SIZE", 1200)
    chunk_overlap: int = _env_int("DOCUPILOT_CHUNK_OVERLAP", 180, allow_zero=True)
    default_top_k: int = _env_int("DOCUPILOT_TOP_K", 5)
    llm_api_key: str | None = os.getenv("OPENAI_API_KEY")
    llm_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    llm_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm_timeout_seconds: int = _env_int("DOCUPILOT_LLM_TIMEOUT", 45)
    embedding_api_key: str | None = os.getenv("DOCUPILOT_EMBEDDING_API_KEY") or os.getenv("OPENAI_API_KEY")
    embedding_base_url: str = os.getenv(
        "DOCUPILOT_EMBEDDING_BASE_URL", os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    )
    embedding_model: str = os.getenv("DOCUPILOT_EMBEDDING_MODEL", "text-embedding-3-small")
    embedding_timeout_seconds: int = _env_int("DOCUPILOT_EMBEDDING_TIMEOUT", 45)
    hybrid_bm25_weight: float = float(os.getenv("DOCUPILOT_HYBRID_BM25_WEIGHT", "0.5"))
    hybrid_semantic_weight: float = float(os.getenv("DOCUPILOT_HYBRID_SEMANTIC_WEIGHT", "0.5"))
    ocr_enabled: bool = _env_bool("DOCUPILOT_OCR_ENABLED", False)
    ocr_languages: str = os.getenv("DOCUPILOT_OCR_LANGUAGES", "eng")

    def __post_init__(self) -> None:
        if self.max_upload_bytes <= 0:
            raise ValueError("max_upload_bytes must be greater than zero")
        if self.max_pdf_pages <= 0:
            raise ValueError("max_pdf_pages must be greater than zero")
        if not 100 <= self.chunk_size <= 10_000:
            raise ValueError("chunk_size must be between 100 and 10000 characters")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap must be non-negative and smaller than chunk_size")
        if not 1 <= self.default_top_k <= 20:
            raise ValueError("default_top_k must be between 1 and 20")
        if not 1 <= self.llm_timeout_seconds <= 300:
            raise ValueError("llm_timeout_seconds must be between 1 and 300")
        if not 1 <= self.embedding_timeout_seconds <= 300:
            raise ValueError("embedding_timeout_seconds must be between 1 and 300")
        if not 0 < self.hybrid_bm25_weight <= 1:
            raise ValueError("hybrid_bm25_weight must be between 0 and 1")
        if not 0 < self.hybrid_semantic_weight <= 1:
            raise ValueError("hybrid_semantic_weight must be between 0 and 1")
        if not self.embedding_model.strip():
            raise ValueError("embedding_model cannot be empty")
        if not self.ocr_languages.strip():
            raise ValueError("ocr_languages cannot be empty")


settings = Settings()
