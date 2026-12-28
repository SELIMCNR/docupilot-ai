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
  "top_k": 5,
  "document_ids": ["document-id-1", "document-id-2"]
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

`mode` is one of `retrieval_only`, `llm_grounded`, or `no_match`. The optional `document_ids` field accepts up to 50 IDs and restricts retrieval to those documents. If omitted or empty, all indexed documents are searched. Unknown selected IDs return `404`.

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
