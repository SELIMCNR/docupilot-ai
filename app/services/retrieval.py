"""Lexical, semantic and hybrid retrieval with source-grounded answer preparation."""
from __future__ import annotations

import re
from typing import Any

from app.db import Database
from app.services.embeddings import EmbeddingProviderError, embed_texts
from app.services.llm import generate_grounded_answer


def _public_result(row: dict[str, Any], score: float, method: str) -> dict[str, Any]:
    return {
        "chunk_id": row["chunk_id"],
        "document_id": row["document_id"],
        "filename": row["filename"],
        "page_number": row["page_number"],
        "source_location": row.get("source_location") or f"Page {row['page_number']}",
        "excerpt": row["content"],
        "rank": round(float(score), 8),
        "retrieval_method": method,
    }


def search_documents(
    db: Database,
    query: str,
    limit: int = 5,
    document_ids: list[str] | None = None,
    retrieval_mode: str = "bm25",
    embedding_settings: Any | None = None,
    metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Search with BM25, semantic cosine similarity, or reciprocal-rank fusion."""
    limit = max(1, min(limit, 20))
    diagnostics = metadata if metadata is not None else {}
    diagnostics.update({
        "requested_mode": retrieval_mode,
        "actual_mode": "bm25",
        "embedding_model": getattr(embedding_settings, "embedding_model", None),
        "fallback_reason": None,
    })
    lexical_rows = db.search_chunks(query, limit=max(limit * 4, limit), document_ids=document_ids)
    lexical = [_public_result(row, -float(row["rank"]), "bm25") for row in lexical_rows]
    if retrieval_mode == "bm25":
        return lexical[:limit]

    if embedding_settings is None or not getattr(embedding_settings, "embedding_api_key", None):
        diagnostics["fallback_reason"] = "No embedding API key is configured; BM25 results are shown."
        return lexical[:limit]

    available = db.count_embeddings(document_ids=document_ids, model=embedding_settings.embedding_model)
    if available == 0:
        diagnostics["fallback_reason"] = (
            "No matching document embeddings are indexed. Build embeddings for the selected documents first."
        )
        return lexical[:limit]

    try:
        query_vector = embed_texts([query], embedding_settings)[0]
    except (EmbeddingProviderError, IndexError):
        diagnostics["fallback_reason"] = "The embedding provider was unavailable; BM25 results are shown."
        return lexical[:limit]

    semantic_rows = db.search_similar_chunks(
        query_vector,
        limit=max(limit * 4, limit),
        document_ids=document_ids,
        model=embedding_settings.embedding_model,
    )
    semantic = [_public_result(row, float(row["rank"]), "semantic") for row in semantic_rows]
    if not semantic:
        diagnostics["fallback_reason"] = "No compatible vectors were found; BM25 results are shown."
        return lexical[:limit]

    diagnostics["actual_mode"] = retrieval_mode
    if retrieval_mode == "semantic":
        return semantic[:limit]
    if retrieval_mode != "hybrid":
        diagnostics["fallback_reason"] = "Unknown retrieval mode; BM25 results are shown."
        diagnostics["actual_mode"] = "bm25"
        return lexical[:limit]

    bm25_weight = float(embedding_settings.hybrid_bm25_weight)
    semantic_weight = float(embedding_settings.hybrid_semantic_weight)
    rrf_constant = 60
    combined: dict[str, dict[str, Any]] = {}
    for position, item in enumerate(lexical, start=1):
        combined[item["chunk_id"]] = {
            **item,
            "rank": bm25_weight / (rrf_constant + position),
            "retrieval_method": "hybrid",
        }
    for position, item in enumerate(semantic, start=1):
        score = semantic_weight / (rrf_constant + position)
        if item["chunk_id"] in combined:
            combined[item["chunk_id"]]["rank"] += score
        else:
            combined[item["chunk_id"]] = {**item, "rank": score, "retrieval_method": "hybrid"}
    fused = sorted(combined.values(), key=lambda item: item["rank"], reverse=True)
    return [{**item, "rank": round(item["rank"], 8)} for item in fused[:limit]]


def answer_question(
    db: Database,
    query: str,
    top_k: int,
    llm_settings: Any,
    document_ids: list[str] | None = None,
    retrieval_mode: str = "bm25",
) -> dict[str, Any]:
    diagnostics: dict[str, Any] = {}
    sources = search_documents(
        db,
        query,
        top_k,
        document_ids=document_ids,
        retrieval_mode=retrieval_mode,
        embedding_settings=llm_settings,
        metadata=diagnostics,
    )
    if not sources:
        return {
            "answer": "I could not find a matching passage in the uploaded documents. Try different terms or upload a relevant document.",
            "mode": "no_match",
            "citations": [],
            "retrieval": diagnostics,
        }

    labeled_context = []
    citations = []
    for index, source in enumerate(sources, start=1):
        label = f"S{index}"
        labeled_context.append(
            f"[{label}] Document: {source['filename']} | {source['source_location']}\n{source['excerpt']}"
        )
        citations.append({
            "source_id": label,
            "document_id": source["document_id"],
            "filename": source["filename"],
            "page_number": source["page_number"],
            "source_location": source["source_location"],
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

    allowed = {item["source_id"] for item in citations}
    found = re.findall(r"\[(S\d+)\]", answer)
    invalid = [item for item in found if item not in allowed]
    if invalid:
        answer = re.sub(r"\[(S\d+)\]", lambda match: match.group(0) if match.group(1) in allowed else "", answer)
    return {"answer": answer, "mode": mode, "citations": citations, "retrieval": diagnostics}
