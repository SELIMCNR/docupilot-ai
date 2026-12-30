"""SQLite persistence and FTS5 indexing."""
from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    sha256 TEXT NOT NULL UNIQUE,
                    stored_path TEXT NOT NULL,
                    page_count INTEGER NOT NULL,
                    uploaded_at TEXT NOT NULL,
                    extracted_chars INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    page_number INTEGER NOT NULL,
                    source_location TEXT NOT NULL DEFAULT 'Page 1',
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(document_id, page_number, chunk_index)
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);

                CREATE TABLE IF NOT EXISTS chunk_embeddings (
                    chunk_id TEXT PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
                    model TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    vector_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_model ON chunk_embeddings(model);

                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    report_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            chunk_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chunks)")}
            if "source_location" not in chunk_columns:
                conn.execute("ALTER TABLE chunks ADD COLUMN source_location TEXT NOT NULL DEFAULT 'Page 1'")
                conn.execute(
                    "UPDATE chunks SET source_location = 'Page ' || page_number WHERE page_number > 1"
                )

            fts_columns = {row["name"] for row in conn.execute("PRAGMA table_info(chunks_fts)")}
            rebuild_fts = bool(fts_columns) and "source_location" not in fts_columns
            if rebuild_fts:
                conn.execute("DROP TABLE chunks_fts")
            try:
                conn.execute(
                    """CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                        content, chunk_id UNINDEXED, document_id UNINDEXED,
                        filename UNINDEXED, page_number UNINDEXED, source_location UNINDEXED,
                        tokenize='unicode61 remove_diacritics 2'
                    )"""
                )
                if rebuild_fts:
                    conn.execute(
                        """INSERT INTO chunks_fts
                           (content, chunk_id, document_id, filename, page_number, source_location)
                           SELECT c.content, c.id, c.document_id, d.filename,
                                  CAST(c.page_number AS TEXT), c.source_location
                           FROM chunks c JOIN documents d ON d.id=c.document_id"""
                    )
            except sqlite3.OperationalError as exc:
                raise RuntimeError("SQLite FTS5 is required. Use a Python build with FTS5 enabled.") from exc

    def health(self) -> dict[str, Any]:
        with self.connect() as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            document_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return {
            "status": "ok" if integrity == "ok" else "degraded",
            "database": str(self.path.resolve()),
            "integrity": integrity,
            "documents": document_count,
            "chunks": chunk_count,
        }

    def list_documents(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id=d.id) AS chunk_count
                   FROM documents d ORDER BY uploaded_at DESC"""
            ).fetchall()
        return [dict(row) for row in rows]

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id=d.id) AS chunk_count
                   FROM documents d WHERE d.id=?""",
                (document_id,),
            ).fetchone()
        return dict(row) if row else None

    def add_document(self, document: dict[str, Any], chunks: list[dict[str, Any]]) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO documents
                   (id, filename, media_type, size_bytes, sha256, stored_path, page_count, uploaded_at, extracted_chars)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    document["id"], document["filename"], document["media_type"], document["size_bytes"],
                    document["sha256"], document["stored_path"], document["page_count"],
                    document["uploaded_at"], document["extracted_chars"],
                ),
            )
            for chunk in chunks:
                conn.execute(
                    """INSERT INTO chunks
                       (id, document_id, page_number, source_location, chunk_index, content, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        chunk["id"], document["id"], chunk["page_number"], chunk["source_location"],
                        chunk["chunk_index"], chunk["content"], document["uploaded_at"],
                    ),
                )
                conn.execute(
                    """INSERT INTO chunks_fts
                       (content, chunk_id, document_id, filename, page_number, source_location)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        chunk["content"], chunk["id"], document["id"], document["filename"],
                        str(chunk["page_number"]), chunk["source_location"],
                    ),
                )

    def find_by_hash(self, sha256: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE sha256=?", (sha256,)).fetchone()
        return dict(row) if row else None

    def delete_document(self, document_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
            if not row:
                return None
            chunk_ids = conn.execute("SELECT id FROM chunks WHERE document_id=?", (document_id,)).fetchall()
            for chunk in chunk_ids:
                conn.execute("DELETE FROM chunks_fts WHERE chunk_id=?", (chunk["id"],))
            conn.execute("DELETE FROM documents WHERE id=?", (document_id,))
        return dict(row)

    def search_chunks(self, query: str, limit: int, document_ids: list[str] | None = None) -> list[dict[str, Any]]:
        terms = [term for term in re.findall(r"[\w-]+", query, flags=re.UNICODE) if len(term) > 1]
        if not terms:
            return []
        match_query = " OR ".join(f'"{term.replace(chr(34), "")}"' for term in terms[:20])
        with self.connect() as conn:
            params: list[Any] = [match_query]
            sql = """SELECT f.chunk_id, f.document_id, f.filename,
                            CAST(f.page_number AS INTEGER) AS page_number,
                            f.source_location, f.content, bm25(chunks_fts) AS rank
                     FROM chunks_fts f WHERE chunks_fts MATCH ?"""
            if document_ids:
                placeholders = ",".join("?" for _ in document_ids)
                sql += f" AND f.document_id IN ({placeholders})"
                params.extend(document_ids)
            sql += " ORDER BY rank LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def get_document_chunks(
        self, document_id: str, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100:
            raise ValueError("Chunk page size must be between 1 and 100.")
        if offset < 0:
            raise ValueError("Chunk offset cannot be negative.")
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT id, document_id, page_number, source_location, chunk_index, content
                   FROM chunks WHERE document_id=?
                   ORDER BY page_number, chunk_index LIMIT ? OFFSET ?""",
                (document_id, limit, offset),
            ).fetchall()
        return [dict(row) for row in rows]

    def upsert_chunk_embeddings(self, embeddings: list[tuple[str, str, list[float]]]) -> int:
        if not embeddings:
            return 0
        with self.connect() as conn:
            for chunk_id, model, vector in embeddings:
                conn.execute(
                    """INSERT INTO chunk_embeddings (chunk_id, model, dimensions, vector_json, created_at)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(chunk_id) DO UPDATE SET
                           model=excluded.model, dimensions=excluded.dimensions,
                           vector_json=excluded.vector_json, created_at=excluded.created_at""",
                    (chunk_id, model, len(vector), json.dumps(vector, separators=(",", ":")), utc_now()),
                )
        return len(embeddings)

    def get_embedding_stats(self) -> dict[str, int]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            embedded = conn.execute("SELECT COUNT(*) FROM chunk_embeddings").fetchone()[0]
        return {"total_chunks": total, "embedded_chunks": embedded, "missing_embeddings": total - embedded}

    def count_embeddings(self, document_ids: list[str] | None = None, model: str | None = None) -> int:
        sql = """SELECT COUNT(*) FROM chunk_embeddings e JOIN chunks c ON c.id=e.chunk_id"""
        params: list[Any] = []
        conditions = []
        if model:
            conditions.append("e.model=?")
            params.append(model)
        if document_ids:
            placeholders = ",".join("?" for _ in document_ids)
            conditions.append(f"c.document_id IN ({placeholders})")
            params.extend(document_ids)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        with self.connect() as conn:
            return int(conn.execute(sql, params).fetchone()[0])

    def search_similar_chunks(
        self, query_vector: list[float], limit: int,
        document_ids: list[str] | None = None, model: str | None = None
    ) -> list[dict[str, Any]]:
        from app.services.embeddings import cosine_similarity
        if not query_vector:
            return []
        sql = """SELECT c.id AS chunk_id, c.document_id, d.filename, c.page_number,
                        c.source_location, c.content, e.vector_json
                 FROM chunk_embeddings e
                 JOIN chunks c ON c.id=e.chunk_id
                 JOIN documents d ON d.id=c.document_id"""
        params: list[Any] = []
        conditions = []
        if model:
            conditions.append("e.model=?")
            params.append(model)
        if document_ids:
            placeholders = ",".join("?" for _ in document_ids)
            conditions.append(f"c.document_id IN ({placeholders})")
            params.extend(document_ids)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        results = []
        for row in rows:
            try:
                vector = json.loads(row["vector_json"])
                if len(vector) != len(query_vector):
                    continue
                score = cosine_similarity(query_vector, vector)
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            item = dict(row)
            item.pop("vector_json", None)
            item["rank"] = score
            results.append(item)
        results.sort(key=lambda item: item["rank"], reverse=True)
        return results[:max(1, min(limit, 100))]

    def save_report(self, report_id: str, report_type: str, title: str, payload: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO reports (id, report_type, title, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (report_id, report_type, title, json.dumps(payload, ensure_ascii=False), utc_now()),
            )

    def get_report(self, report_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result["payload"] = json.loads(result.pop("payload_json"))
        return result
