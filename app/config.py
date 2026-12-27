"""Environment-backed application settings."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path(os.getenv("DOCUPILOT_DB", str(PROJECT_ROOT / "data" / "docupilot.db")))
    storage_path: Path = Path(os.getenv("DOCUPILOT_STORAGE", str(PROJECT_ROOT / "data" / "uploads")))
    max_upload_bytes: int = _env_int("DOCUPILOT_MAX_UPLOAD_MB", 20) * 1024 * 1024
    max_pdf_pages: int = _env_int("DOCUPILOT_MAX_PDF_PAGES", 500)
    chunk_size: int = _env_int("DOCUPILOT_CHUNK_SIZE", 1200)
    chunk_overlap: int = _env_int("DOCUPILOT_CHUNK_OVERLAP", 180)
    default_top_k: int = _env_int("DOCUPILOT_TOP_K", 5)
    llm_api_key: str | None = os.getenv("OPENAI_API_KEY")
    llm_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    llm_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm_timeout_seconds: int = _env_int("DOCUPILOT_LLM_TIMEOUT", 45)


settings = Settings()
