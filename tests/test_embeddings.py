from __future__ import annotations

from dataclasses import replace

from app.services.embeddings import cosine_similarity
from app.services.retrieval import search_documents


def test_cosine_similarity_handles_normalized_and_invalid_vectors():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert cosine_similarity([1.0], [1.0, 2.0]) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0


def test_semantic_search_uses_indexed_vectors_and_preserves_sources(client, monkeypatch):
    first = client.post(
        "/documents/upload",
        files={"file": ("vehicle.txt", b"Automobile engine and transportation system information.", "text/plain")},
    ).json()
    second = client.post(
        "/documents/upload",
        files={"file": ("garden.txt", b"Plant watering and garden soil information.", "text/plain")},
    ).json()
    db = client.app.state.db
    first_chunk = db.get_document_chunks(first["id"])[0]
    second_chunk = db.get_document_chunks(second["id"])[0]
    db.upsert_chunk_embeddings([
        (first_chunk["id"], "test-embedding-model", [1.0, 0.0]),
        (second_chunk["id"], "test-embedding-model", [0.0, 1.0]),
    ])
    monkeypatch.setattr("app.services.retrieval.embed_texts", lambda texts, settings: [[1.0, 0.0]])
    config = replace(
        client.app.state.settings,
        embedding_api_key="test-key",
        embedding_model="test-embedding-model",
    )
    metadata = {}
    results = search_documents(
        db,
        "How does a car move?",
        limit=5,
        retrieval_mode="semantic",
        embedding_settings=config,
        metadata=metadata,
    )
    assert results[0]["document_id"] == first["id"]
    assert results[0]["page_number"] == 1
    assert results[0]["retrieval_method"] == "semantic"
    assert metadata["actual_mode"] == "semantic"


def test_hybrid_search_fuses_lexical_and_semantic_rankings(client, monkeypatch):
    doc = client.post(
        "/documents/upload",
        files={"file": ("mobility.txt", b"Vehicle mobility and engine performance details.", "text/plain")},
    ).json()
    db = client.app.state.db
    chunk = db.get_document_chunks(doc["id"])[0]
    db.upsert_chunk_embeddings([(chunk["id"], "test-model", [0.8, 0.2])])
    monkeypatch.setattr("app.services.retrieval.embed_texts", lambda texts, settings: [[0.8, 0.2]])
    config = replace(client.app.state.settings, embedding_api_key="test", embedding_model="test-model")
    metadata = {}
    results = search_documents(
        db, "vehicle engine", retrieval_mode="hybrid", embedding_settings=config, metadata=metadata
    )
    assert results
    assert results[0]["retrieval_method"] == "hybrid"
    assert metadata["actual_mode"] == "hybrid"


def test_semantic_mode_falls_back_to_bm25_without_key(client):
    uploaded = client.post(
        "/documents/upload",
        files={"file": ("plain.txt", b"The payment deadline is thirty days.", "text/plain")},
    )
    document_id = uploaded.json()["id"]
    response = client.post("/search", json={"query": "payment deadline", "retrieval_mode": "semantic"})
    assert response.status_code == 200
    result = response.json()
    assert result["retrieval"]["actual_mode"] == "bm25"
    assert "No embedding API key" in result["retrieval"]["fallback_reason"]
    assert result["results"][0]["document_id"] == document_id


def test_semantic_mode_falls_back_when_document_vectors_are_missing(client, monkeypatch):
    uploaded = client.post(
        "/documents/upload",
        files={"file": ("unembedded.txt", b"The invoice payment deadline is thirty days.", "text/plain")},
    )
    document_id = uploaded.json()["id"]
    monkeypatch.setattr("app.services.retrieval.embed_texts", lambda texts, settings: [[1.0, 0.0]])
    config = replace(client.app.state.settings, embedding_api_key="test", embedding_model="test-model")
    response_metadata = {}
    results = search_documents(
        client.app.state.db,
        "payment deadline",
        retrieval_mode="semantic",
        embedding_settings=config,
        metadata=response_metadata,
    )
    assert results[0]["document_id"] == document_id
    assert response_metadata["actual_mode"] == "bm25"
    assert "Build embeddings" in response_metadata["fallback_reason"]


def test_semantic_search_respects_document_scope(client, monkeypatch):
    first = client.post(
        "/documents/upload",
        files={"file": ("first.txt", b"Document alpha describes vehicle engines.", "text/plain")},
    ).json()
    second = client.post(
        "/documents/upload",
        files={"file": ("second.txt", b"Document beta describes vehicle engines.", "text/plain")},
    ).json()
    db = client.app.state.db
    first_chunk = db.get_document_chunks(first["id"])[0]
    second_chunk = db.get_document_chunks(second["id"])[0]
    db.upsert_chunk_embeddings([
        (first_chunk["id"], "test-model", [1.0, 0.0]),
        (second_chunk["id"], "test-model", [0.0, 1.0]),
    ])
    monkeypatch.setattr("app.services.retrieval.embed_texts", lambda texts, settings: [[1.0, 0.0]])
    config = replace(client.app.state.settings, embedding_api_key="test", embedding_model="test-model")
    results = search_documents(
        db,
        "transport mechanism",
        limit=10,
        document_ids=[second["id"]],
        retrieval_mode="semantic",
        embedding_settings=config,
    )
    assert results
    assert {item["document_id"] for item in results} == {second["id"]}


def test_document_delete_cascades_to_vectors(client):
    uploaded = client.post(
        "/documents/upload",
        files={"file": ("delete-vector.txt", b"Document with a semantic vector.", "text/plain")},
    ).json()
    db = client.app.state.db
    chunk = db.get_document_chunks(uploaded["id"])[0]
    db.upsert_chunk_embeddings([(chunk["id"], "test-model", [0.25, 0.75])])
    assert db.count_embeddings(document_ids=[uploaded["id"]]) == 1
    deleted = client.delete(f"/documents/{uploaded['id']}")
    assert deleted.status_code == 204
    assert db.get_embedding_stats()["embedded_chunks"] == 0


def test_retrieval_status_reports_semantic_configuration(client):
    response = client.get("/retrieval/status")
    assert response.status_code == 200
    assert response.json()["semantic_configured"] is False
    assert response.json()["default_mode"] == "bm25"


def test_embedding_build_endpoint_requires_configuration(client):
    uploaded = client.post(
        "/documents/upload",
        files={"file": ("plain.txt", b"Embedding indexing needs a provider.", "text/plain")},
    ).json()
    response = client.post(f"/documents/{uploaded['id']}/embeddings")
    assert response.status_code == 503


def test_embedding_build_endpoint_persists_vectors(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import settings
    from app.main import create_app

    config = replace(
        settings,
        database_path=tmp_path / "embedding-test.sqlite",
        storage_path=tmp_path / "uploads",
        embedding_api_key="test-key",
        embedding_model="test-model",
        llm_api_key=None,
    )
    monkeypatch.setattr(
        "app.services.documents.embed_texts",
        lambda texts, provider_settings: [[1.0, 0.0] for _ in texts],
    )
    with TestClient(create_app(config)) as test_client:
        uploaded = test_client.post(
            "/documents/upload",
            files={"file": ("indexed.txt", b"Document text to embed for semantic retrieval.", "text/plain")},
        )
        document_id = uploaded.json()["id"]
        response = test_client.post(f"/documents/{document_id}/embeddings")
        assert response.status_code == 200
        assert response.json()["embedded_chunks"] == 1
        status = test_client.get("/retrieval/status").json()
        assert status["embedded_chunks"] == 1
        assert status["semantic_configured"] is True
