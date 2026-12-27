from __future__ import annotations


def upload(client, filename, text):
    response = client.post("/documents/upload", files={"file": (filename, text.encode(), "text/plain")})
    assert response.status_code == 201
    return response.json()["id"]


def test_compare_documents_saves_report(client):
    first_id = upload(client, "contract-a.txt", "Payment due within thirty days. The contract is governed by Turkish law.")
    second_id = upload(client, "contract-b.txt", "Payment due within fifteen days. The agreement is governed by English law.")
    response = client.post("/documents/compare", json={"first_document_id": first_id, "second_document_id": second_id})
    assert response.status_code == 200
    comparison = response.json()
    assert comparison["report_id"]
    assert "payment" in comparison["shared_terms"]
    assert "turkish" in comparison["terms_only_in_first"]
    assert "english" in comparison["terms_only_in_second"]
    assert "heuristic" in comparison["method"].lower()

    saved = client.get(f"/reports/{comparison['report_id']}")
    assert saved.status_code == 200
    assert saved.json()["report_type"] == "document_comparison"


def test_compare_rejects_same_document(client):
    document_id = upload(client, "one.txt", "A simple document for testing.")
    response = client.post("/documents/compare", json={"first_document_id": document_id, "second_document_id": document_id})
    assert response.status_code == 400


def test_compare_returns_404_for_missing_document(client):
    response = client.post("/documents/compare", json={"first_document_id": "missing-a", "second_document_id": "missing-b"})
    assert response.status_code == 404
