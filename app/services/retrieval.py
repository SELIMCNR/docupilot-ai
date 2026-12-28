"""Lexical retrieval and source-grounded answer preparation."""
from __future__ import annotations

import re
from typing import Any

from app.db import Database
from app.services.llm import generate_grounded_answer


def search_documents(db: Database, query: str, limit: int = 5, document_ids: list[str] | None = None) -> list[dict[str, Any]]:
    rows = db.search_chunks(query, limit=max(1, min(limit, 20)), document_ids=document_ids)
    results = []
    for row in rows:
        results.append({
            "chunk_id": row["chunk_id"],
            "document_id": row["document_id"],
            "filename": row["filename"],
            "page_number": row["page_number"],
            "excerpt": row["content"],
            "rank": round(float(row["rank"]), 6),
        })
    return results


def answer_question(
    db: Database,
    query: str,
    top_k: int,
    llm_settings: Any,
    document_ids: list[str] | None = None,
) -> dict[str, Any]:
    sources = search_documents(db, query, top_k, document_ids=document_ids)
    if not sources:
        return {
            "answer": "I could not find a matching passage in the uploaded documents. Try different terms or upload a relevant document.",
            "mode": "no_match",
            "citations": [],
        }

    labeled_context = []
    citations = []
    for index, source in enumerate(sources, start=1):
        label = f"S{index}"
        labeled_context.append(
            f"[{label}] Document: {source['filename']} | Page: {source['page_number']}\n{source['excerpt']}"
        )
        citations.append({
            "source_id": label,
            "document_id": source["document_id"],
            "filename": source["filename"],
            "page_number": source["page_number"],
            "excerpt": source["excerpt"],
        })

    if llm_settings.llm_api_key:
        answer = generate_grounded_answer(
            query=query,
            context="\n\n".join(labeled_context),
            api_key=llm_settings.llm_api_key,
            base_url=llm_settings.llm_base_url,
            model=llm_settings.llm_model,
            timeout=llm_settings.llm_timeout_seconds,
        )
        mode = "llm_grounded"
    else:
        snippets = "\n\n".join(
            f"[{item['source_id']}] {item['filename']} — page {item['page_number']}\n{item['excerpt']}"
            for item in citations
        )
        answer = (
            "No LLM provider is configured, so DocuPilot is showing retrieved source excerpts rather than generating a summary. "
            "The passages below are search results, not a synthesized answer.\n\n" + snippets
        )
        mode = "retrieval_only"

    # Citations are returned separately even if the model forgets to include an inline marker.
    allowed = {item["source_id"] for item in citations}
    found = re.findall(r"\[(S\d+)\]", answer)
    invalid = [item for item in found if item not in allowed]
    if invalid:
        answer = re.sub(r"\[(S\d+)\]", lambda match: match.group(0) if match.group(1) in allowed else "", answer)

    return {"answer": answer, "mode": mode, "citations": citations}
