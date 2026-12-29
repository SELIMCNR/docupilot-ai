# API Reference

Interactive OpenAPI documentation is served at `/docs` when the API is running.

## Health

`GET /health`

Example response:

```json
{
  "status": "ok",
  "integrity": "ok",
  "documents": 2,
  "chunks": 14
}
```

## Upload a document

`POST /documents/upload` as `multipart/form-data`, field name `file`.

Supported extensions: `.pdf`, `.txt`, `.md`.

The same file content is idempotent: an existing document record is returned with `duplicate: true` rather than being indexed again.

## List documents

`GET /documents`

Document metadata is returned without local storage paths or content hashes.

## Preview extracted text

`GET /documents/{document_id}/chunks?offset=0&limit=20`

Returns page-aware chunks for one document. `offset` must be zero or greater; `limit` must be between 1 and 100. The response includes the total chunk count so clients can paginate without downloading the entire document at once. Unknown document IDs return `404`.

## Retrieval status

`GET /retrieval/status`

Returns whether an embedding provider is configured and the total/embedded/missing chunk counts. It never returns API credentials.

## Build or refresh semantic embeddings

`POST /documents/{document_id}/embeddings`

Requires `DOCUPILOT_EMBEDDING_API_KEY` or `OPENAI_API_KEY`. Creates or replaces vectors for every chunk in the selected document. Unknown document IDs return `404`; provider failures return `502`.

## Search

`POST /search`

```json
{
  "query": "termination notice period",
  "limit": 5,
  "retrieval_mode": "hybrid",
  "document_ids": ["document-id-1"]
}
```

The optional `retrieval_mode` is `bm25` (default), `semantic`, or `hybrid`. The optional `document_ids` array restricts search to selected documents. Semantic and hybrid modes use cosine similarity over stored chunk vectors; hybrid mode combines BM25 and vector rankings with Reciprocal Rank Fusion. If the provider is unavailable or no compatible vectors are indexed, the response reports the reason and uses BM25 instead.

## Ask a question

`POST /chat/ask`

```json
{
  "question": "How much notice is required before termination?",
  "top_k": 5,
  "document_ids": ["document-id-1", "document-id-2"],
  "retrieval_mode": "semantic"
}
```

Response shape:

```json
{
  "answer": "...",
  "mode": "retrieval_only",
  "citations": [
    {
      "source_id": "S1",
      "document_id": "...",
      "filename": "contract.pdf",
      "page_number": 4,
      "excerpt": "..."
    }
  ]
}
```

`mode` is one of `retrieval_only`, `llm_grounded`, or `no_match`. The optional `document_ids` field accepts up to 50 IDs. The optional `retrieval_mode` is `bm25`, `semantic`, or `hybrid`. A `retrieval` diagnostics object reports requested/actual mode and any BM25 fallback reason.

## Compare documents

`POST /documents/compare`

```json
{
  "first_document_id": "document-id-1",
  "second_document_id": "document-id-2"
}
```

The response includes a report ID, lexical overlap estimate, shared terms, terms found only in each document, sample passages, and limitations. This is not a semantic or legal opinion.

## Retrieve a report

`GET /reports/{report_id}`
