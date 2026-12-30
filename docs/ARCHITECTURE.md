# Architecture

## Design goals

DocuPilot AI is a local-first document intelligence service. Its first release prioritizes traceable retrieval over unsupported generative claims. The application can ingest, index, and search documents with no external AI provider.

## Components

### FastAPI (`app/main.py`)

Owns the REST contract and coordinates services. It exposes upload, document lifecycle, search, Q&A, comparison, health, and report endpoints. `create_app()` accepts a settings instance so tests can isolate their database and storage directories.

### Configuration (`app/config.py`)

Reads environment variables once at process startup. Database and upload paths are configurable. LLM credentials are optional and are not exposed through API responses.

### SQLite (`app/db.py`)

Stores document metadata, page-aware text chunks, per-chunk embedding vectors, and saved comparison reports. Foreign keys and a busy timeout are enabled. FTS5 indexes each chunk and stores its document and page metadata as unindexed fields. The `chunk_embeddings` table links vectors to chunks with cascading deletion. A SHA-256 unique constraint prevents the same content from being ingested twice.

### Ingestion (`app/services/documents.py`)

Accepts PDF, DOCX, TXT, and Markdown files. It validates upload size and format signatures, uses generated storage names rather than user paths, extracts PDF text per page and DOCX content by paragraph/table row, and stores a source-location label on every chunk. Optional Tesseract OCR processes PDF pages without selectable text when explicitly enabled. Existing SQLite databases receive an idempotent source-location migration and FTS5 index rebuild.

### Retrieval (`app/services/retrieval.py`)

Supports three modes: BM25 full-text retrieval, semantic cosine similarity over stored embeddings, and hybrid reciprocal-rank fusion. BM25 remains the default. Semantic vectors are generated on demand per document through an optional OpenAI-compatible embeddings endpoint. If the provider is not configured, unavailable, or the selected documents have no compatible vectors, the service falls back to BM25 and includes diagnostics. Q&A always returns citation metadata and can be scoped to selected document IDs. Without a chat LLM key, the response is explicitly labeled `retrieval_only`. Document chunk previews are paginated.

### Embeddings (`app/services/embeddings.py`)

Calls an OpenAI-compatible `/embeddings` endpoint in bounded batches. Vectors are validated for finite numeric values and consistent dimensions before they are persisted. Cosine similarity is implemented in Python to keep the base installation lightweight; this is intended for modest local workspaces.

### Optional LLM (`app/services/llm.py`)

Calls an OpenAI-compatible `/chat/completions` endpoint. The system instruction treats document text as untrusted and requires source identifiers. Errors are normalized so response bodies or credentials are not exposed.

### Comparison (`app/services/compare.py`)

Compares normalized term sets and returns shared and document-specific terms with sample passages. It labels the result as a lexical heuristic and warns against treating it as legal or semantic equivalence.

### Report export (`app/services/report_export.py`)

Renders stored comparison payloads as HTML and PDF attachments. HTML content is escaped before insertion, and PDF output uses an embedded Vera font to support extended Latin text.

### Streamlit (`app/streamlit_app.py`)

Provides document upload, listing, deletion, Q&A, passage search, comparison, and report download links. It talks to the API rather than accessing SQLite directly.

## Data flow

1. User uploads a file through Streamlit or the REST API.
2. The ingestion service validates and extracts text.
3. Text is split into page-aware chunks.
4. Metadata, chunks, and source-location labels are committed to SQLite; chunk text is also inserted into FTS5.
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
- `chunks`: extracted text with document, source-location, page/unit, and chunk indices.
- `chunks_fts`: FTS5 full-text index.
- `chunk_embeddings`: optional JSON vectors indexed by chunk ID and model.
- `reports`: JSON comparison result snapshots.

## Security boundaries

- Upload names are reduced to safe basenames and never used as storage paths.
- Stored file names are generated UUIDs.
- File extensions, PDF signatures, and upload size are checked.
- User-supplied text is tokenized before it is used as an FTS5 expression.
- LLM keys are only sent in the provider authorization header and are not logged by application code.
- The app has no authentication in this release; keep it local or put it behind a trusted authentication layer.

## Trade-offs

SQLite FTS5 is deterministic and inexpensive, but it is lexical rather than semantic. Semantic retrieval requires an optional embedding provider. The current vector implementation scans stored vectors in Python, which keeps deployment simple but does not scale to large corpora. A dedicated ANN index or vector database should be considered only after measuring real workload size and retrieval latency.
