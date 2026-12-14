"""
SQLite storage for chunks and their vectors (ADR-002, ADR-004).
Knows nothing about which provider made the vectors: it only records
the model id and dimensions it is given.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Raised when stored data cannot be used safely (e.g. mixed models)."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    section TEXT NOT NULL,
    heading_path TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vectors (
    chunk_id TEXT PRIMARY KEY REFERENCES chunks(chunk_id) ON DELETE CASCADE,
    content_hash TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    vector BLOB NOT NULL
);
"""


class Store:
    def __init__(self, path: str = "data/store/second_brain.db"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def save_chunk(self, chunk: Dict[str, Any]) -> None:
        """Insert or update a chunk. A changed hash drops its old vector."""
        old = self.conn.execute(
            "SELECT content_hash FROM chunks WHERE chunk_id = ?", (chunk["chunk_id"],)
        ).fetchone()
        if old and old[0] != chunk["content_hash"]:
            self.conn.execute("DELETE FROM vectors WHERE chunk_id = ?", (chunk["chunk_id"],))
        self.conn.execute(
            # Upsert, not INSERT OR REPLACE: REPLACE deletes the row first, and the
            # cascade would then delete the chunk's vector too.
            """INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(chunk_id) DO UPDATE SET
                 source = excluded.source, section = excluded.section,
                 heading_path = excluded.heading_path, content = excluded.content,
                 content_hash = excluded.content_hash""",
            (
                chunk["chunk_id"],
                chunk["source"],
                chunk["section"],
                json.dumps(chunk.get("heading_path", [])),
                chunk["content"],
                chunk["content_hash"],
            ),
        )
        self.conn.commit()

    def save_vector(
        self, chunk_id: str, content_hash: str, model: str, vector: List[float]
    ) -> None:
        array = np.asarray(vector, dtype=np.float32)
        self.conn.execute(
            "INSERT OR REPLACE INTO vectors VALUES (?, ?, ?, ?, ?)",
            (chunk_id, content_hash, model, int(array.shape[0]), array.tobytes()),
        )
        self.conn.commit()

    def chunks_needing_embedding(self, model: str) -> List[Dict[str, Any]]:
        """Chunks with no vector, a stale vector, or a vector from another model."""
        rows = self.conn.execute(
            """SELECT c.chunk_id, c.source, c.section, c.heading_path, c.content, c.content_hash
               FROM chunks c LEFT JOIN vectors v ON v.chunk_id = c.chunk_id
               WHERE v.chunk_id IS NULL
                  OR v.content_hash != c.content_hash
                  OR v.embedding_model != ?
               ORDER BY c.chunk_id""",
            (model,),
        ).fetchall()
        return [self._row_to_chunk(r) for r in rows]

    def load_vectors(self, model: str) -> Tuple[List[Dict[str, Any]], np.ndarray]:
        """Return chunks and a (n, dims) matrix for one model. Fails on mixed dimensions."""
        rows = self.conn.execute(
            """SELECT c.chunk_id, c.source, c.section, c.heading_path, c.content,
                      c.content_hash, v.dimensions, v.vector
               FROM chunks c JOIN vectors v ON v.chunk_id = c.chunk_id
               WHERE v.embedding_model = ? AND v.content_hash = c.content_hash
               ORDER BY c.chunk_id""",
            (model,),
        ).fetchall()
        if not rows:
            return [], np.zeros((0, 0), dtype=np.float32)
        if len({r[6] for r in rows}) != 1:
            raise StorageError(f"Vectors for model {model!r} have different dimensions")
        matrix = np.vstack([np.frombuffer(r[7], dtype=np.float32) for r in rows])
        return [self._row_to_chunk(r[:6]) for r in rows], matrix

    def count_chunks(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    @staticmethod
    def _row_to_chunk(row: Tuple[Any, ...]) -> Dict[str, Any]:
        return {
            "chunk_id": row[0],
            "source": row[1],
            "section": row[2],
            "heading_path": json.loads(row[3]),
            "content": row[4],
            "content_hash": row[5],
        }
