from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    test_settings = replace(
        settings,
        database_path=tmp_path / "test.db",
        storage_path=tmp_path / "uploads",
        llm_api_key=None,
        max_upload_bytes=2 * 1024 * 1024,
        max_pdf_pages=30,
        chunk_size=500,
        chunk_overlap=60,
    )
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
