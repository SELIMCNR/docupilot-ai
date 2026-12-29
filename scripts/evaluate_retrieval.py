"""Run the offline document retrieval benchmark.

Usage:
    python scripts/evaluate_retrieval.py --mode bm25
    DOCUPILOT_EMBEDDING_API_KEY=... python scripts/evaluate_retrieval.py --mode hybrid
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings as default_settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.services.documents import index_document_embeddings, ingest_document  # noqa: E402
from app.services.evaluation import ndcg_at_k, recall_at_k, reciprocal_rank  # noqa: E402
from app.services.retrieval import search_documents  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate DocuPilot document retrieval quality.")
    parser.add_argument("--mode", choices=["bm25", "semantic", "hybrid"], default="bm25")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    if args.k < 1 or args.k > 20:
        parser.error("--k must be between 1 and 20")

    dataset_path = ROOT / "evaluation" / "dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if args.mode != "bm25" and not default_settings.embedding_api_key:
        parser.error("Semantic/hybrid evaluation requires DOCUPILOT_EMBEDDING_API_KEY or OPENAI_API_KEY.")

    with tempfile.TemporaryDirectory(prefix="docupilot-eval-") as temporary:
        folder = Path(temporary)
        config = replace(
            default_settings,
            database_path=folder / "evaluation.sqlite",
            storage_path=folder / "uploads",
            llm_api_key=None,
        )
        db = Database(config.database_path)
        db.initialize()
        ids = {}
        for document in dataset["documents"]:
            record, _ = ingest_document(
                db, config, document["filename"], document["content"].encode("utf-8"), "text/plain"
            )
            ids[document["filename"]] = record["id"]

        if args.mode in {"semantic", "hybrid"}:
            for document_id in ids.values():
                index_document_embeddings(db, document_id, config)

        rows = []
        for case in dataset["queries"]:
            expected = {ids[name] for name in case["relevant_documents"]}
            results = search_documents(
                db, case["query"], limit=args.k, retrieval_mode=args.mode, embedding_settings=config
            )
            ranked_documents = []
            for result in results:
                if result["document_id"] not in ranked_documents:
                    ranked_documents.append(result["document_id"])
            rows.append({
                "query": case["query"],
                "recall_at_k": recall_at_k(ranked_documents, expected, args.k),
                "mrr": reciprocal_rank(ranked_documents, expected),
                "ndcg_at_k": ndcg_at_k(ranked_documents, expected, args.k),
            })

        count = len(rows) or 1
        summary = {
            "dataset_version": dataset["version"],
            "mode": args.mode,
            "k": args.k,
            "queries": len(rows),
            "mean_recall_at_k": round(sum(row["recall_at_k"] for row in rows) / count, 4),
            "mean_mrr": round(sum(row["mrr"] for row in rows) / count, 4),
            "mean_ndcg_at_k": round(sum(row["ndcg_at_k"] for row in rows) / count, 4),
            "results": rows,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
