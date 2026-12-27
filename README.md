# DocuPilot AI

An AI-powered document intelligence workspace built with Python, FastAPI, SQLite FTS5 and Streamlit.

**Download the complete source package:** [DocuPilot-AI-v0.1.0.zip](./DocuPilot-AI-v0.1.0.zip)

The ZIP contains the runnable project, application source, tests, Docker files, GitHub Actions CI, API and architecture documentation, and setup instructions.

## Features

- PDF, TXT and Markdown document ingestion.
- Page-aware PDF text extraction and citations.
- SQLite FTS5 full-text search using BM25 ranking.
- Retrieval-only Q&A when no LLM API key is configured.
- Optional OpenAI-compatible LLM provider.
- Duplicate-file detection with SHA-256.
- Heuristic document comparison and saved reports.
- FastAPI endpoints and Streamlit interface.
- Docker Compose and pytest suite.

## Run locally (Windows PowerShell)

Extract the ZIP, open a terminal in the extracted `docupilot-ai` folder, then run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
```

Start the API in one terminal:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the UI in a second terminal:

```powershell
streamlit run app/streamlit_app.py
```

Open the Streamlit app at http://localhost:8501 and API docs at http://localhost:8000/docs.

## Tests

```powershell
pytest -q
ruff check .
```

## Security and limitations

No authentication or multi-user isolation is included. Run locally or in a trusted environment; do not expose the API directly to the public internet. Scanned-PDF OCR and embedding-based semantic search are not included in v0.1.0. Document comparison is heuristic and must not be treated as legal analysis.

See the archive's `README.md`, `docs/ARCHITECTURE.md`, `docs/API.md` and `docs/LEARNING_GUIDE.md` for full project documentation.

## License

MIT. See [LICENSE](./LICENSE).
