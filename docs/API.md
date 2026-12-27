# API Reference

Interactive OpenAPI documentation is served at `/docs` when the API is running.

## Health

`GET /health`

Example response:

```json
{
  "status": "ok",
  "database": "/absolute/path/to/docupilot.db",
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

## Search

`POST /search`

```json
{
  "query": "termination notice period",
  "limit": 5
}
```

An optional `document_ids` array restricts search to selected documents.

## Ask a question

`POST /chat/ask`

```json
{
  "question": "How much notice is required before termination?",
  "top_k": 5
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

`mode` is one of `retrieval_only`, `llm_grounded`, or `no_match`.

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
