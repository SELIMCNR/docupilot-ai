# Architecture

## Design goals

DocuPilot AI is a local-first document intelligence service. Its first release prioritizes traceable retrieval over unsupported generative claims. The application can ingest, index, and search documents with no external AI provider.

## Components

### FastAPI (`app/main.py`)

Owns the REST contract and coordinates services. It exposes upload, document lifecycle, search, Q&A, comparison, health, and report endpoints. `create_app()` accepts a settings instance so tests can isolate their database and storage directories.

### Configuration (`app/config.py`)

Reads environment variables once at process startup. Database and upload paths are configurable. LLM credentials are optional and are not exposed through API responses.

### SQLite (`app/db.py`)

Stores document metadata, page-aware text chunks, and saved comparison reports. Foreign keys and a busy timeout are enabled. FTS5 indexes each chunk and stores its document and page metadata as unindexed fields. A SHA-256 unique constraint prevents the same content from being ingested twice.

### Ingestion (`app/services/documents.py`)

Accepts only PDF, TXT, and Markdown extensions. It validates size and PDF signature, uses generated storage names rather than user paths, extracts PDF text per page, splits content into overlapping chunks, and writes metadata and index entries. Scanned PDFs without selectable text are rejected explicitly.

### Retrieval (`app/services/retrieval.py`)

Builds a sanitized FTS5 query from user terms and returns ranked source passages. Q&A always returns citation metadata and can be scoped to up to 50 selected document IDs. Without an LLM key, the response is explicitly labeled `retrieval_only` and contains retrieved excerpts, not a synthesized answer. Document chunk previews are paginated so clients can inspect extracted text without loading every chunk at once.

### Optional LLM (`app/services/llm.py`)

Calls an OpenAI-compatible `/chat/completions` endpoint. The system instruction treats document text as untrusted and requires source identifiers. Errors are normalized so response bodies or credentials are not exposed.

### Comparison (`app/services/compare.py`)

Compares normalized term sets and returns shared and document-specific terms with sample passages. It labels the result as a lexical heuristic and warns against treating it as legal or semantic equivalence.

### Streamlit (`app/streamlit_app.py`)

Provides document upload, listing, deletion, Q&A, passage search, comparison, and report retrieval. It talks to the API rather than accessing SQLite directly.

## Data flow

1. User uploads a file through Streamlit or the REST API.
2. The ingestion service validates and extracts text.
3. Text is split into page-aware chunks.
4. Metadata and chunks are committed to SQLite; chunk text is also inserted into FTS5.
5. Search retrieves ranked chunks with filename and page number, optionally within selected documents.
6. Q&A either displays retrieved passages or sends the passages to an optional LLM provider, optionally within selected documents.
7. Clients can request page-aware chunks with offset/limit pagination.
8. Comparison reports are persisted and can be fetched later.

## Persistence layout

```text
data/
  docupilot.db
  uploads/
    <uuid>.pdf
    <uuid>.txt
    <uuid>.md
  reports/
```

The database contains:

- `documents`: one row per unique content hash.
- `chunks`: extracted text with document, page, and chunk indices.
- `chunks_fts`: FTS5 full-text index.
- `reports`: JSON comparison result snapshots.

## Security boundaries

- Upload names are reduced to safe basenames and never used as storage paths.
- Stored file names are generated UUIDs.
- File extensions, PDF signatures, and upload size are checked.
- User-supplied text is tokenized before it is used as an FTS5 expression.
- LLM keys are only sent in the provider authorization header and are not logged by application code.
- The app has no authentication in this release; keep it local or put it behind a trusted authentication layer.

## Trade-offs

SQLite FTS5 is deterministic and inexpensive, but it is lexical rather than semantic. It may miss paraphrases. Embedding-based retrieval is intentionally left as an extension point instead of making a paid embedding service mandatory.
