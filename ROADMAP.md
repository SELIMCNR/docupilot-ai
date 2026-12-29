# DocuPilot AI — Product Roadmap

This roadmap describes the intended direction of the project. Milestones are outcome-based and do not carry fixed delivery dates. A milestone is considered complete only when its acceptance criteria are implemented, tested, documented, and reflected in a tagged release.

## Product direction

Build a local-first document intelligence workspace that can ingest business documents, retrieve relevant passages, answer questions with traceable evidence, and help users compare documents without overstating what the system knows. Reliability, transparent limitations, and privacy-conscious defaults take priority over adding AI features for their own sake.

## Released

### v0.1.0 — Core document intelligence

- PDF, TXT, and Markdown ingestion with page metadata.
- SQLite FTS5 full-text indexing with BM25 ranking.
- Retrieval-only Q&A with source excerpts when no LLM is configured.
- Optional OpenAI-compatible chat-completions integration.
- Lexical document comparison and persisted reports.
- FastAPI backend, Streamlit UI, Docker Compose, and initial test suite.

### v0.2.0 — Controlled retrieval and document inspection

- Restrict search and Q&A to a user-selected set of document IDs.
- Paginated endpoint for extracted text chunks.
- UI controls for scoped search/Q&A and extracted-text previews.
- Validate chunking and provider timeout settings at startup.
- Avoid exposing the absolute database path in the public health response.
- Expand regression tests and run CI on Python 3.11, 3.12, and 3.13.

## Released

### v0.3.0 — Retrieval quality and hybrid search

- Versioned offline evaluation dataset with expected source documents.
- Recall@K, MRR and nDCG@K evaluation metrics and CLI report.
- Optional OpenAI-compatible embedding provider and SQLite vector storage.
- Semantic cosine-similarity retrieval and hybrid BM25 + vector ranking with Reciprocal Rank Fusion.
- Per-document embedding build/refresh API and Streamlit controls.
- Explicit BM25 fallback when embeddings are not configured or not indexed.
- Python 3.11, 3.12 and 3.13 CI includes the offline retrieval evaluation.

## Planned

### v0.4.0 — Retrieval quality and document workflows

**Goals**
- Make retrieval quality measurable before adding more complex AI behavior.
- Keep the lexical BM25 path fully usable without paid APIs.
- Add an optional, pluggable embedding provider rather than requiring a hosted service.

**Planned work**
- Optional cross-encoder reranking with explicit latency and cost reporting.
- Better multilingual and mixed-language evaluation coverage.
- Tests for repeated chunks, large workspaces, ranking stability, and embedding model migrations.

**Acceptance criteria**
- Reranking can be disabled independently of BM25 and vector retrieval.
- Quality and latency changes are measured against the versioned baseline.
- Every returned passage retains document ID, filename, and page number.

### v0.4.0 — Document formats and analysis workflow

**Goals**
- Support more real-world source documents and make analysis output easier to share.

**Planned work**
- DOCX extraction with paragraph/page limitations clearly documented.
- Optional OCR adapter for scanned PDFs, with language-pack and runtime requirements documented.
- Structured document metadata and lightweight tags/collections.
- Exportable HTML and PDF comparison reports with source references.
- Improved preview experience and chunk-level source navigation.

**Acceptance criteria**
- Each enabled format has valid, malformed, empty, and size-limit tests.
- OCR is optional and the non-OCR installation remains lightweight.
- Exported reports include methodology and limitations, not just generated conclusions.

### v0.5.0 — Secure team deployment

**Goals**
- Establish the security boundary before introducing multi-user workflows.

**Planned work**
- Authentication and role-based authorization.
- Per-user or per-workspace document isolation.
- Audit events for upload, view, export, and deletion.
- Configurable retention and complete deletion behavior.
- Request limits, safer deployment defaults, and security-focused integration tests.

**Acceptance criteria**
- A user cannot list, search, preview, compare, or delete another user's documents.
- Authorization is enforced in the API, not only in the UI.
- Security-sensitive settings and deployment requirements are documented.
- No default configuration exposes an unauthenticated shared workspace.

### v1.0.0 — Stable local-first release

**Goals**
- Provide a predictable and maintainable release suitable for wider adoption.

**Planned work**
- Explicit database schema migrations and upgrade/downgrade guidance.
- Backup and restore procedures tested against real sample workspaces.
- Performance benchmarks for ingestion, retrieval, and comparison.
- Observability for latency, errors, and indexing health without logging document contents or secrets.
- Accessibility and usability review of the Streamlit workflow.
- Security review, deployment guide, and complete release documentation.

**Acceptance criteria**
- Fresh install and upgrade paths are tested.
- Backup/restore is verified with documents and search index consistency.
- CI covers supported Python versions and core regression tests.
- Known limitations, operational requirements, and security posture are explicit.

## How to contribute

Issues and pull requests are welcome. Please include a clear use case, a test for behavior changes, and documentation updates where appropriate. For large changes, open an issue first so the scope and acceptance criteria can be discussed. Do not submit real confidential documents, API keys, or personal data in issues or tests.

## Non-goals for the early releases

- Claiming legal advice or guaranteeing semantic equivalence between contracts.
- Requiring a paid LLM or embedding API for core upload/search functionality.
- Exposing a multi-user service without authentication and authorization.
- Treating model-generated text as verified evidence without source references.
