from __future__ import annotations


def test_search_returns_source_metadata(client):
    client.post(
        "/documents/upload",
        files={"file": ("policy.md", b"# Payment policy\nInvoices are payable within fifteen business days after receipt.", "text/markdown")},
    )
    response = client.post("/search", json={"query": "invoices payable business days", "limit": 3})
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["filename"] == "policy.md"
    assert result["page_number"] == 1
    assert "fifteen business days" in result["excerpt"]


def test_ask_uses_retrieval_only_without_api_key(client):
    client.post(
        "/documents/upload",
        files={"file": ("policy.txt", b"The cancellation notice must be delivered thirty days before renewal.", "text/plain")},
    )
    response = client.post("/chat/ask", json={"question": "When must cancellation notice be delivered?", "top_k": 3})
    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "retrieval_only"
    assert "not a synthesized answer" in result["answer"]
    assert result["citations"][0]["filename"] == "policy.txt"
    assert result["citations"][0]["page_number"] == 1


def test_ask_reports_no_match_without_inventing_answer(client):
    client.post("/documents/upload", files={"file": ("note.txt", b"This file only discusses gardening and soil.", "text/plain")})
    response = client.post("/chat/ask", json={"question": "What is the aircraft maintenance schedule?"})
    assert response.status_code == 200
    assert response.json()["mode"] == "no_match"
    assert response.json()["citations"] == []
    assert "could not find" in response.json()["answer"]


def test_query_validation(client):
    response = client.post("/search", json={"query": "x", "limit": 5})
    assert response.status_code == 422
