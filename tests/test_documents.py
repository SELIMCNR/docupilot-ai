from __future__ import annotations

from io import BytesIO

import pymupdf as fitz
from docx import Document


def test_upload_txt_and_list_documents(client):
    response = client.post(
        "/documents/upload",
        files={"file": ("notes.txt", b"Payment must be made within thirty calendar days.", "text/plain")},
    )
    assert response.status_code == 201
    document = response.json()
    assert document["filename"] == "notes.txt"
    assert document["page_count"] == 1
    assert document["chunk_count"] >= 1

    listing = client.get("/documents")
    assert listing.status_code == 200
    assert len(listing.json()) == 1
    assert "stored_path" not in listing.json()[0]


def test_duplicate_file_is_idempotent(client):
    payload = b"The renewal period is twelve months."
    first = client.post("/documents/upload", files={"file": ("terms.txt", payload, "text/plain")})
    second = client.post("/documents/upload", files={"file": ("renamed.txt", payload, "text/plain")})
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/documents").json()) == 1


def test_pdf_extraction_preserves_page_numbers(client):
    pdf = fitz.open()
    page1 = pdf.new_page()
    page1.insert_text((72, 72), "First page overview and general definitions.")
    page2 = pdf.new_page()
    page2.insert_text((72, 72), "Arbitration location is Istanbul and the confidential notice period is forty days.")
    payload = pdf.tobytes()
    pdf.close()

    response = client.post("/documents/upload", files={"file": ("agreement.pdf", payload, "application/pdf")})
    assert response.status_code == 201
    assert response.json()["page_count"] == 2

    search = client.post("/search", json={"query": "arbitration confidential notice", "limit": 5})
    assert search.status_code == 200
    assert search.json()["result_count"] >= 1
    assert search.json()["results"][0]["page_number"] == 2


def test_unsupported_file_is_rejected(client):
    response = client.post("/documents/upload", files={"file": ("program.exe", b"MZ fake binary", "application/octet-stream")})
    assert response.status_code == 400
    assert "Unsupported" in response.json()["detail"]


def test_pdf_with_wrong_signature_is_rejected(client):
    response = client.post("/documents/upload", files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert response.status_code == 400
    assert "signature" in response.json()["detail"]


def test_upload_size_limit_is_enforced(client):
    response = client.post("/documents/upload", files={"file": ("large.txt", b"x" * (2 * 1024 * 1024 + 1), "text/plain")})
    assert response.status_code == 400
    assert "limit" in response.json()["detail"]


def test_delete_document_removes_record(client):
    uploaded = client.post("/documents/upload", files={"file": ("delete-me.md", b"This document should be deleted.", "text/markdown")})
    document_id = uploaded.json()["id"]
    deleted = client.delete(f"/documents/{document_id}")
    assert deleted.status_code == 204
    assert client.get(f"/documents/{document_id}").status_code == 404
    assert client.get("/documents").json() == []


def test_health_does_not_expose_database_filesystem_path(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert "database" not in response.json()


def test_upload_docx_extracts_paragraphs_and_table_rows(client):
    document = Document()
    document.add_heading("Service Agreement", level=1)
    document.add_paragraph("The supplier must deliver replacement parts within ten business days.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Item"
    table.cell(0, 1).text = "Payment term"
    table.cell(1, 0).text = "Invoice"
    table.cell(1, 1).text = "Net thirty days"
    stream = BytesIO()
    document.save(stream)

    response = client.post(
        "/documents/upload",
        files={
            "file": (
                "service-agreement.docx",
                stream.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201
    result = response.json()
    assert result["filename"] == "service-agreement.docx"
    assert result["media_type"].endswith("wordprocessingml.document")

    chunks = client.get(f"/documents/{result['id']}/chunks", params={"limit": 20}).json()["results"]
    locations = {item["source_location"] for item in chunks}
    assert "Paragraph 1 (Heading 1)" in locations
    assert "Paragraph 2" in locations
    assert "Table 1, Row 1" in locations
    assert "Table 1, Row 2" in locations

    search = client.post("/search", json={"query": "replacement parts", "limit": 5})
    assert search.status_code == 200
    assert search.json()["results"][0]["source_location"] == "Paragraph 2"


def test_invalid_docx_is_rejected(client):
    response = client.post(
        "/documents/upload",
        files={"file": ("broken.docx", b"PK this is not a valid Office archive", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "could not be opened" in response.json()["detail"]


def test_scanned_pdf_requires_explicit_ocr_configuration(client):
    pdf = fitz.open()
    pdf.new_page()
    payload = pdf.tobytes()
    pdf.close()

    response = client.post(
        "/documents/upload",
        files={"file": ("scanned.pdf", payload, "application/pdf")},
    )
    assert response.status_code == 400
    assert "Enable OCR" in response.json()["detail"]
