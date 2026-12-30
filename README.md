# DocuPilot AI

**An AI-powered document intelligence workspace with source-grounded retrieval, full-text search, document comparison, and an optional OpenAI-compatible LLM provider.**

DocuPilot AI is a local-first document intelligence workspace. It ingests PDF, DOCX, TXT, and Markdown files, preserves page or paragraph/table source locations, indexes text with SQLite FTS5, supports optional semantic retrieval, and returns explicit citations. When no LLM provider is configured, it switches to retrieval-only mode and shows source excerpts instead of pretending to generate an AI answer.

> **Current version:** `0.4.0` · **Status:** Early development release. This version adds DOCX extraction, optional OCR for scanned PDFs, source-aware citations, and downloadable HTML/PDF comparison reports. Authentication and multi-user access are not included yet.

## Features

- Upload PDF, DOCX, TXT, and Markdown documents.
- Extract PDF text page by page and DOCX paragraphs/table rows with source locations.
- Optional CPU-based OCR for scanned PDF pages using Tesseract (disabled by default).
- Split text into overlapping chunks with configurable limits.
- Index and search chunks using SQLite FTS5 (BM25 ranking).
- Optional semantic retrieval using OpenAI-compatible embedding APIs.
- Hybrid ranking using Reciprocal Rank Fusion (BM25 + cosine similarity).
- Build or refresh semantic indexes per document; BM25 remains available without an API key.
- Evaluate retrieval with a versioned dataset using Recall@K, MRR, and nDCG@K.
- Prevent duplicate ingestion using SHA-256 content hashes.
- Ask questions across all documents or restrict retrieval to selected documents.
- Inspect extracted chunks with paginated, page-aware document previews.
- Ask questions with source excerpts and page-level citations.
- Optional OpenAI-compatible chat-completions provider.
- Retrieval-only mode without an API key.
- Heuristic document comparison with a saved report and explicit limitations.
- Export comparison reports as self-contained HTML or PDF with escaped source excerpts.
- FastAPI REST API with generated OpenAPI documentation.
- Streamlit interface for upload, search, Q&A, comparison, and reports.
- Docker Compose setup for API and UI.
- Pytest suite and GitHub Actions CI workflow.

## Architecture

```mermaid
flowchart TD
    U[User] --> UI[Streamlit UI]
    U --> API[FastAPI REST API]
    UI --> API
    API --> ING[Document ingestion]
    ING --> EXT[PDF / TXT / Markdown extraction]
    EXT --> CH[Page-aware chunking]
    CH --> DB[(SQLite documents + chunks)]
    CH --> FTS[(SQLite FTS5 index)]
    API --> RET[BM25 retrieval]
    FTS --> RET
    RET --> ANS{LLM configured?}
    ANS -->|No| RO[Retrieval-only excerpts]
    ANS -->|Yes| LLM[OpenAI-compatible provider]
    RO --> CIT[Source citations]
    LLM --> CIT
    API --> CMP[Heuristic document comparison]
    CMP --> DB
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for implementation details and [docs/API.md](docs/API.md) for endpoint examples.

## Requirements

- Python 3.11 or newer.
- SQLite built with FTS5 support (standard recent Python builds generally include it).
- For PDF text extraction: PyMuPDF.
- For DOCX extraction: python-docx (installed automatically).
- For PDF reports: ReportLab (installed automatically).
- Optional OCR: install `pip install -e ".[ocr]"` and the Tesseract OCR executable.
- Optional: an OpenAI-compatible API key for generated answers. No key is required for upload, indexing, search, retrieval-only Q&A, or comparison.

## Quick start — Windows PowerShell

```powershell
# 1. Create and activate a virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install --upgrade pip
pip install -e ".[dev]"

# 3. Copy environment template
Copy-Item .env.example .env

# 4. Start the API (terminal 1)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 5. Start the UI (terminal 2)
streamlit run app/streamlit_app.py
```

Open:

- Streamlit UI: <http://localhost:8501>
- API health: <http://localhost:8000/health>
- OpenAPI docs: <http://localhost:8000/docs>

## Quick start — macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env

# Terminal 1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2
streamlit run app/streamlit_app.py
```

## Docker Compose

```bash
cp .env.example .env
# Optional: edit .env and add OPENAI_API_KEY.
docker compose up --build
```

Open <http://localhost:8501>. The API is available at <http://localhost:8000>. Uploaded documents and the SQLite database are stored in the named `docupilot_data` volume.

## Optional LLM configuration

Set these variables in `.env` on the API host:

```dotenv
OPENAI_API_KEY=your_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
DOCUPILOT_LLM_TIMEOUT=45
```

The chat API key is read from the environment and is never returned by an endpoint. Do not commit `.env`. You can point `OPENAI_BASE_URL` to another OpenAI-compatible service. Use a provider endpoint you trust.

### Optional OCR for scanned PDFs

OCR is disabled by default. Install the Python extra with `pip install -e ".[ocr]"`, then install the Tesseract executable separately and make sure it is on `PATH`. Set `DOCUPILOT_OCR_ENABLED=true` and select installed language packs with `DOCUPILOT_OCR_LANGUAGES=eng` or `tur+eng`. The Docker image includes Tesseract and English/Turkish language data. OCR runs on CPU; it does not need a GPU. Only PDF pages with no selectable text are sent to OCR.

### Optional semantic retrieval

Semantic retrieval uses a separate OpenAI-compatible embeddings endpoint. Configure `DOCUPILOT_EMBEDDING_API_KEY`, `DOCUPILOT_EMBEDDING_BASE_URL`, and `DOCUPILOT_EMBEDDING_MODEL` in `.env`. The embedding key falls back to `OPENAI_API_KEY` when a separate key is not provided. After configuring it, open the Documents tab and build a semantic index for each document. BM25 works without any embedding key and is the default. Semantic and hybrid requests clearly report when they fall back to BM25.

When the key is missing or empty, `/chat/ask` returns relevant passages in `retrieval_only` mode. This is intentional: search results are not mislabeled as an AI-generated answer.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Database and index health |
| `POST` | `/documents/upload` | Upload PDF, DOCX, TXT, or Markdown |
| `GET` | `/documents` | List indexed documents |
| `GET` | `/documents/{id}` | Read document metadata |
| `GET` | `/documents/{id}/chunks?offset=0&limit=20` | Read extracted text chunks with pagination |
| `DELETE` | `/documents/{id}` | Delete a document and its index entries |
| `POST` | `/search` | Search indexed passages using BM25, semantic or hybrid retrieval |
| `GET` | `/retrieval/status` | Check embedding configuration and vector-index counts |
| `POST` | `/documents/{id}/embeddings` | Build or refresh one document's semantic index |
| `POST` | `/chat/ask` | Retrieve source-grounded passages and optionally generate an answer |
| `POST` | `/documents/compare` | Compare two documents using lexical signals |
| `GET` | `/reports/{id}` | Retrieve a saved comparison report |
| `GET` | `/reports/{id}/export?format=html` | Download a safe HTML comparison report |
| `GET` | `/reports/{id}/export?format=pdf` | Download a PDF comparison report |

See [docs/API.md](docs/API.md) for request and response examples.

## Example API usage

Upload a document:

```bash
curl -X POST http://127.0.0.1:8000/documents/upload \
  -F "file=@sample-contract.pdf"
```

Search its indexed text:

```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"termination notice period","limit":5}'
```

Ask a question:

```bash
curl -X POST http://127.0.0.1:8000/chat/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"How much notice is required before termination?","top_k":5,"document_ids":["DOCUMENT_ID"]}'
```

The `document_ids` field is optional. Omit it to search every indexed document; provide up to 50 IDs to scope retrieval to selected documents. The optional `retrieval_mode` value is `bm25` (default), `semantic`, or `hybrid`. Semantic modes require a configured embedding API and indexed document vectors; otherwise the response explicitly reports a BM25 fallback.

## Retrieval evaluation

Run the small offline smoke benchmark (no API key required):

```bash
python scripts/evaluate_retrieval.py --mode bm25 --k 5
```

With an embedding provider configured, run semantic or hybrid evaluation:

```bash
python scripts/evaluate_retrieval.py --mode hybrid --k 5
```

The script reports Recall@K, MRR and nDCG@K against `evaluation/dataset.json`. This small dataset is a repeatable regression benchmark, not a claim of production-level retrieval quality.

## Tests and code quality

```bash
pytest -q
ruff check .
```

The test suite covers document upload, content-hash deduplication, PDF page metadata, upload validation, deletion, FTS search, scoped Q&A, paginated chunk previews, BM25 fallback, semantic vector ranking, hybrid fusion, retrieval metrics, retrieval-only answers, no-match behavior, document comparison, configuration validation, and report persistence. Tests use temporary directories and do not need an LLM key.

## Data and privacy

- Uploaded files are stored under `data/uploads/` by generated UUID-based names.
- SQLite metadata and chunks are stored in `data/docupilot.db` by default.
- `.env`, uploaded documents, database files, and local runtime data are excluded from Git.
- No authentication or tenant isolation is provided in this first release. Run it only on a trusted local machine or behind an authenticated reverse proxy. Do not expose the API directly to the public internet.
- Documents may contain confidential or malicious text. Retrieved document text is treated as untrusted context in the LLM prompt, but this is not a substitute for a full security review.

## Current limitations

1. OCR is optional and requires the Tesseract executable plus its requested language data.
2. Semantic retrieval requires an OpenAI-compatible embedding API key and a per-document indexing step. Core BM25 search remains offline and free of embedding API calls.
3. Vector search currently scans the SQLite vector table in Python and is intended for small local workspaces, not large-scale multi-tenant workloads.
4. Document comparison is a transparent lexical heuristic, not a legal or semantic equivalence checker.
5. The LLM provider is optional and requires an external provider key for generated answers.
5. Authentication, multi-user workspaces, and fine-grained document permissions are not included.
6. The Streamlit interface has not yet been verified on a physical mobile device.

## Roadmap

The roadmap is milestone-based, not a promise of fixed delivery dates. Priorities may change based on security reviews, test results, and user feedback. See [ROADMAP.md](ROADMAP.md) for scope and acceptance criteria.

| Milestone | Focus | Status |
|---|---|---|
| `0.1.0` | Core ingestion, lexical retrieval, comparison, API and UI | Released |
| `0.2.0` | Scoped Q&A, paginated chunk preview, configuration validation and expanded CI | Released |
| `0.3.0` | Retrieval evaluation, optional embeddings, semantic search and hybrid ranking | Released |
| `0.4.0` | DOCX, optional OCR, source-aware citations and HTML/PDF reports | Released |
| `0.5.0` | Authentication, authorization, tenant isolation and auditability | Planned |
| `1.0.0` | Stable migrations, backup/restore, performance and security sign-off | Planned |

## Release notes

See [CHANGELOG.md](CHANGELOG.md) for changes in each release.

## License

MIT. See [LICENSE](LICENSE).
