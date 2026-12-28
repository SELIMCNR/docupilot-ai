from __future__ import annotations


def test_document_chunks_are_paginated(client):
    text = ("Payment obligations and delivery terms are documented for each project. " * 100).encode()
    uploaded = client.post("/documents/upload", files={"file": ("long-policy.txt", text, "text/plain")})
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    first_page = client.get(f"/documents/{document_id}/chunks", params={"limit": 2, "offset": 0})
    second_page = client.get(f"/documents/{document_id}/chunks", params={"limit": 2, "offset": 2})

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert first_page.json()["total_chunks"] > 2
    assert len(first_page.json()["results"]) == 2
    assert first_page.json()["results"][0]["chunk_index"] == 0
    assert second_page.json()["results"][0]["chunk_index"] == 2
    assert first_page.json()["results"][0]["id"] != second_page.json()["results"][0]["id"]


def test_document_chunks_validates_pagination(client):
    uploaded = client.post(
        "/documents/upload",
        files={"file": ("brief.txt", b"A short document with useful content.", "text/plain")},
    )
    document_id = uploaded.json()["id"]

    assert client.get(f"/documents/{document_id}/chunks", params={"offset": -1}).status_code == 422
    assert client.get(f"/documents/{document_id}/chunks", params={"limit": 101}).status_code == 422


def test_document_chunks_returns_404_for_unknown_document(client):
    response = client.get("/documents/not-a-real-id/chunks")
    assert response.status_code == 404
