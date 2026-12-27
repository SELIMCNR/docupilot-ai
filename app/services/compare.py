"""Explainable, heuristic document comparison."""
from __future__ import annotations

import re
import uuid
from collections import Counter
from typing import Any

from app.db import Database

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "has", "have", "had",
    "shall", "will", "would", "could", "should", "into", "than", "then", "there", "their", "they",
    "you", "your", "our", "not", "but", "can", "may", "all", "any", "each", "per", "via",
    "bir", "ve", "veya", "ile", "için", "bu", "şu", "olan", "olarak", "dahil", "gibi", "daha",
    "çok", "az", "her", "tüm", "ise", "ise", "mi", "mu", "mı", "mü", "de", "da", "ki", "the",
}


def _terms(text: str) -> Counter[str]:
    tokens = re.findall(r"[a-zA-Z0-9_ğüşöçıİĞÜŞÖÇ-]{3,}", text.lower())
    return Counter(token for token in tokens if token not in STOPWORDS and not token.isdigit())


def compare_documents(db: Database, first_id: str, second_id: str) -> dict[str, Any]:
    first = db.get_document(first_id)
    second = db.get_document(second_id)
    if not first or not second:
        missing = first_id if not first else second_id
        raise LookupError(f"Document not found: {missing}")

    first_chunks = db.get_document_chunks(first_id)
    second_chunks = db.get_document_chunks(second_id)
    first_text = "\n".join(item["content"] for item in first_chunks)
    second_text = "\n".join(item["content"] for item in second_chunks)
    first_terms = _terms(first_text)
    second_terms = _terms(second_text)

    shared = set(first_terms) & set(second_terms)
    only_first = set(first_terms) - set(second_terms)
    only_second = set(second_terms) - set(first_terms)
    shared_ranked = sorted(shared, key=lambda term: (first_terms[term] + second_terms[term], term), reverse=True)[:20]
    first_ranked = sorted(only_first, key=lambda term: (first_terms[term], term), reverse=True)[:20]
    second_ranked = sorted(only_second, key=lambda term: (second_terms[term], term), reverse=True)[:20]

    union = set(first_terms) | set(second_terms)
    similarity = len(shared) / len(union) if union else 1.0
    report_id = str(uuid.uuid4())
    result = {
        "report_id": report_id,
        "documents": [
            {"id": first_id, "filename": first["filename"], "page_count": first["page_count"], "extracted_chars": first["extracted_chars"]},
            {"id": second_id, "filename": second["filename"], "page_count": second["page_count"], "extracted_chars": second["extracted_chars"]},
        ],
        "similarity_estimate": round(similarity, 4),
        "shared_terms": shared_ranked,
        "terms_only_in_first": first_ranked,
        "terms_only_in_second": second_ranked,
        "sample_passages": {
            "first": [{"page_number": item["page_number"], "excerpt": item["content"][:700]} for item in first_chunks[:3]],
            "second": [{"page_number": item["page_number"], "excerpt": item["content"][:700]} for item in second_chunks[:3]],
        },
        "method": "Lexical overlap heuristic based on normalized terms. It does not establish legal, semantic or factual equivalence.",
        "limitations": [
            "A low lexical overlap does not necessarily mean the documents conflict.",
            "A shared term does not prove that two clauses have the same meaning.",
            "Review the cited source passages before making decisions.",
        ],
    }
    db.save_report(report_id, "document_comparison", f"{first['filename']} vs {second['filename']}", result)
    return result
