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


def test_comparison_report_exports_html_and_pdf(client):
    first_id = upload(
        client,
        "first.txt",
        "Payment terms are thirty days. <script>alert('unsafe')</script>",
    )
    second_id = upload(client, "second.txt", "Payment terms are fifteen days.")
    compared = client.post(
        "/documents/compare",
        json={"first_document_id": first_id, "second_document_id": second_id},
    )
    assert compared.status_code == 200
    report_id = compared.json()["report_id"]

    html = client.get(f"/reports/{report_id}/export?format=html")
    assert html.status_code == 200
    assert "text/html" in html.headers["content-type"]
    assert "&lt;script&gt;" in html.text
    assert "<script>alert" not in html.text
    assert f"docupilot-report-{report_id}.html" in html.headers["content-disposition"]

    pdf = client.get(f"/reports/{report_id}/export?format=pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF-")
    assert f"docupilot-report-{report_id}.pdf" in pdf.headers["content-disposition"]


def test_report_export_returns_404_for_unknown_report(client):
    response = client.get("/reports/not-a-report/export?format=html")
    assert response.status_code == 404
