# Changelog

All notable project changes are documented here.

## [0.4.0] — 2026-12-30

### Added
- DOCX ingestion for paragraphs and table rows using python-docx.
- Source-location metadata for PDF pages, DOCX paragraphs/table rows, and text files.
- Optional CPU-based OCR for scanned PDF pages with Tesseract; disabled by default.
- Downloadable HTML and PDF exports for saved comparison reports.
- Streamlit links for report downloads.
- SQLite migration that preserves old chunk records and rebuilds FTS5 with source-location metadata.

### Changed
- Search results and Q&A citations now display source locations.
- API/package version updated to `0.4.0`.
- Docker image installs Tesseract and English/Turkish language data.

### Tests
- Added DOCX paragraph/table extraction, malformed DOCX, legacy database migration, HTML escaping, and PDF report export tests.

## [0.3.0] — 2026-12-29

### Added
- Optional OpenAI-compatible embedding provider with batched vector generation.
- SQLite chunk embedding storage with document deletion cascade.
- Semantic cosine-similarity search and hybrid BM25 + vector ranking via Reciprocal Rank Fusion.
- Per-document semantic indexing endpoint and retrieval status endpoint.
- Search and Q&A retrieval mode selection with explicit BM25 fallback diagnostics.
- Versioned retrieval benchmark dataset and Recall@K, MRR, and nDCG@K metrics.
- Offline evaluation CLI and CI benchmark step.

### Changed
- API/package version updated to `0.3.0`.
- BM25 remains the default retrieval mode and does not require an embedding API key.

### Limitations
- Vector search currently scores stored vectors in Python and is intended for modest local datasets.
- Semantic/hybrid modes require an embedding API key and explicit document indexing.
- Cross-encoder reranking is deferred to a later milestone.

## [0.2.0] — 2026-12-28

### Added
- Optional `document_ids` filtering for question answering.
- Paginated `GET /documents/{document_id}/chunks` endpoint for extracted-text inspection.
- Streamlit controls to scope Q&A and search to selected documents.
- Extracted text preview for each stored document.
- Runtime validation for chunk size, overlap, top-K defaults, upload size, PDF page limits, and LLM timeout.
- Product roadmap and release changelog.

### Changed
- The health endpoint no longer returns the absolute SQLite database path.
- API and package version updated to `0.2.0`.
- CI now tests Python 3.11, 3.12, and 3.13.

### Tests
- Added regression coverage for scoped Q&A, chunk pagination, invalid settings, and health response privacy.

## [0.1.0] — 2026-12-27

### Added
- PDF, TXT, and Markdown ingestion with page-aware text extraction.
- SQLite FTS5 full-text search with BM25 ranking.
- Retrieval-only Q&A and optional OpenAI-compatible LLM answers.
- Heuristic document comparison and saved reports.
- FastAPI API, Streamlit interface, Docker Compose setup, and initial tests.
