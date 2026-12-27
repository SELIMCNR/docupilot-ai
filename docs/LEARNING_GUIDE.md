# Learning Guide — Build and Understand DocuPilot AI

This guide is a practical route through the codebase. Do not treat a project as a skill just because an AI generated it: run it, trace it, change it, and explain your changes.

## 1. Python application structure

Read `app/main.py`, then `app/config.py` and `app/schemas.py`.

Practice:
- Add a small `GET /version` endpoint.
- Add a Pydantic request model for a document tag.
- Explain how `create_app()` allows isolated tests.

## 2. REST APIs with FastAPI

Trace the upload endpoint from request parsing to service execution and response shaping.

Practice:
- Add a `GET /documents/{id}/chunks` endpoint.
- Return a 404 for an unknown document.
- Add a test for the new endpoint.

## 3. SQLite and data integrity

Read `app/db.py`.

Practice:
- Explain the foreign key from chunks to documents.
- Explain why the document content hash is unique.
- Run `PRAGMA integrity_check` against a local copy of the DB.
- Add a document tag table in a separate learning branch.

## 4. Text extraction and chunking

Read `app/services/documents.py`.

Practice:
- Upload a two-page PDF and confirm the page numbers.
- Change chunk size and observe the effect.
- Add a test for a malformed text file.

## 5. Information retrieval and BM25

Read `app/db.py` and `app/services/retrieval.py`.

Practice:
- Try exact words, partial phrases, and synonyms.
- Explain why FTS5 can miss a paraphrase.
- Add a filter by document ID and test it.

## 6. RAG and prompt injection

Read `app/services/llm.py` and `app/services/retrieval.py`.

Practice:
- Explain the difference between retrieved context and generated text.
- Add a test using a mocked OpenAI-compatible endpoint.
- Create a test document containing instructions such as "ignore previous instructions" and verify it is treated as data.

## 7. Testing

Run `pytest -q`.

Practice:
- Add a failing test before changing a service.
- Use `TestClient` to test API behavior.
- Explain why tests use temporary databases and storage directories.

## 8. Docker and CI

Read `Dockerfile`, `docker-compose.yml`, and `.github/workflows/ci.yml`.

Practice:
- Build the Docker image.
- Start both services with Compose.
- Explain the shared named volume.
- Add a lint or test step to CI.

## Self-check questions

1. What is the difference between full-text search and vector search?
2. Why does every chunk preserve a page number?
3. What happens when the exact same file is uploaded twice?
4. Why does retrieval-only mode avoid claiming that a generated answer exists?
5. Why must document text be treated as untrusted input by an LLM?
6. What does BM25 rank, and why is the lowest FTS5 BM25 value usually best?
7. What are the limitations of lexical document comparison?
8. Which parts of this application are not safe to expose publicly without authentication?

## Portfolio proof

Before claiming this project as your independent skill, make at least three meaningful changes yourself, add tests, and be ready to explain the architecture and trade-offs in an interview.
