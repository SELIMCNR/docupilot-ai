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


def test_ask_can_be_limited_to_selected_documents(client):
    first = client.post(
        "/documents/upload",
        files={"file": ("finance.txt", b"Payment obligations require approval from the finance manager.", "text/plain")},
    ).json()
    second = client.post(
        "/documents/upload",
        files={"file": ("operations.txt", b"Payment terms are reviewed by the operations team every month.", "text/plain")},
    ).json()

    all_results = client.post("/chat/ask", json={"question": "payment terms", "top_k": 10})
    scoped_results = client.post(
        "/chat/ask",
        json={"question": "payment terms", "top_k": 10, "document_ids": [first["id"]]},
    )

    assert all_results.status_code == 200
    assert {item["document_id"] for item in all_results.json()["citations"]} == {first["id"], second["id"]}
    assert scoped_results.status_code == 200
    assert {item["document_id"] for item in scoped_results.json()["citations"]} == {first["id"]}


def test_ask_returns_no_match_when_selected_documents_do_not_match(client):
    first = client.post(
        "/documents/upload",
        files={"file": ("finance.txt", b"Finance reviews invoices and payment approvals.", "text/plain")},
    ).json()
    second = client.post(
        "/documents/upload",
        files={"file": ("science.txt", b"Quantum entanglement experiments use photon detectors.", "text/plain")},
    ).json()

    response = client.post(
        "/chat/ask",
        json={"question": "quantum entanglement", "top_k": 5, "document_ids": [first["id"]]},
    )

    assert response.status_code == 200
    assert response.json()["mode"] == "no_match"
    assert response.json()["citations"] == []
    assert second["id"] not in str(response.json())


def test_ask_rejects_unknown_document_filter(client):
    response = client.post(
        "/chat/ask",
        json={"question": "payment terms", "document_ids": ["unknown-document"]},
    )
    assert response.status_code == 404
