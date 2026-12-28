# Changelog

All notable project changes are documented here.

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
