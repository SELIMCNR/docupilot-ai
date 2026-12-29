# Retrieval Evaluation

DocuPilot ships a small offline benchmark so retrieval changes can be measured against a repeatable baseline.

## Run the baseline

No API key or network access is required:

```bash
python scripts/evaluate_retrieval.py --mode bm25 --k 5
```

The script creates a temporary SQLite database, ingests the synthetic documents in `evaluation/dataset.json`, evaluates the queries, prints JSON metrics, and deletes its temporary files.

## Evaluate semantic and hybrid modes

Configure an OpenAI-compatible embeddings endpoint, then run:

```bash
python scripts/evaluate_retrieval.py --mode semantic --k 5
python scripts/evaluate_retrieval.py --mode hybrid --k 5
```

The script builds temporary embeddings for all benchmark documents before evaluating. The embedding API may incur provider charges. It does not call the chat-completion endpoint.

## Metrics

- **Recall@K:** fraction of the relevant document set retrieved in the first K unique documents.
- **MRR:** reciprocal rank of the first relevant document.
- **nDCG@K:** ranking quality with a logarithmic discount for relevant results appearing lower in the list.

## Interpreting results

The included dataset is deliberately small and synthetic. It is a regression smoke benchmark, not evidence of production-grade accuracy or a universal comparison between embedding models. Add representative, non-confidential queries and expected source documents before making claims about retrieval quality. Keep evaluation documents free of secrets and personal data.
