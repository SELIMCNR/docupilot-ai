from __future__ import annotations

import sqlite3

from app.db import Database


def test_existing_database_migrates_source_location_and_rebuilds_fts(tmp_path):
    path = tmp_path / "legacy.sqlite"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE documents (
            id TEXT PRIMARY KEY, filename TEXT NOT NULL, media_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL UNIQUE, stored_path TEXT NOT NULL,
            page_count INTEGER NOT NULL, uploaded_at TEXT NOT NULL, extracted_chars INTEGER NOT NULL
        );
        CREATE TABLE chunks (
            id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            page_number INTEGER NOT NULL, chunk_index INTEGER NOT NULL, content TEXT NOT NULL,
            created_at TEXT NOT NULL, UNIQUE(document_id, page_number, chunk_index)
        );
        CREATE INDEX idx_chunks_document ON chunks(document_id);
        CREATE TABLE reports (
            id TEXT PRIMARY KEY, report_type TEXT NOT NULL, title TEXT NOT NULL,
            payload_json TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE VIRTUAL TABLE chunks_fts USING fts5(
            content, chunk_id UNINDEXED, document_id UNINDEXED,
            filename UNINDEXED, page_number UNINDEXED,
            tokenize='unicode61 remove_diacritics 2'
        );
        INSERT INTO documents VALUES (
            'legacy-id', 'legacy.txt', 'text/plain', 12, 'legacy-hash',
            '/tmp/legacy.txt', 1, '2026-01-01T00:00:00+00:00', 12
        );
        INSERT INTO chunks VALUES (
            'legacy-chunk', 'legacy-id', 1, 0, 'legacy searchable content',
            '2026-01-01T00:00:00+00:00'
        );
        INSERT INTO chunks VALUES (
            'legacy-page-two', 'legacy-id', 2, 0, 'second page searchable content',
            '2026-01-01T00:00:00+00:00'
        );
        INSERT INTO chunks_fts VALUES ('legacy searchable content', 'legacy-chunk', 'legacy-id', 'legacy.txt', '1');
        INSERT INTO chunks_fts VALUES ('second page searchable content', 'legacy-page-two', 'legacy-id', 'legacy.txt', '2');
        """
    )
    connection.commit()
    connection.close()

    db = Database(path)
    db.initialize()
    results = db.search_chunks("legacy searchable", 5)
    assert len(results) == 1
    assert results[0]["source_location"] == "Page 1"
    chunks = db.get_document_chunks("legacy-id")
    assert chunks[0]["source_location"] == "Page 1"
    assert chunks[1]["source_location"] == "Page 2"
    page_two = db.search_chunks("second page searchable", 5)
    assert page_two[0]["source_location"] == "Page 2"

    # Initialisation is idempotent and does not lose the existing index.
    db.initialize()
    assert db.search_chunks("legacy searchable", 5)[0]["chunk_id"] == "legacy-chunk"
