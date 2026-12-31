"""The database of saved pools: resumes, their files, their text and their embeddings.

All SQL is here. A pool belongs to nobody in particular: whoever can reach the server can open it.
"""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
import time
from collections.abc import Collection, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE pools (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL,
    -- Goes up whenever a ranking of the pool could change.
    version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE resumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pool_id TEXT NOT NULL REFERENCES pools(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    text TEXT,     -- empty until the file has been read
    problem TEXT,  -- why the file cannot be ranked
    UNIQUE (pool_id, sha256)
);
CREATE INDEX unread_resumes ON resumes(id) WHERE text IS NULL AND problem IS NULL;
-- Apart from the resumes, so that reading those does not load the files.
CREATE TABLE files (
    resume_id INTEGER PRIMARY KEY REFERENCES resumes(id) ON DELETE CASCADE,
    content BLOB NOT NULL
);
CREATE TABLE vectors (
    resume_id INTEGER PRIMARY KEY REFERENCES resumes(id) ON DELETE CASCADE,
    model_id TEXT NOT NULL,
    parts INTEGER NOT NULL,
    data BLOB NOT NULL  -- float32, one row per part of the resume
);
"""
EMBEDDED = "EXISTS (SELECT 1 FROM vectors v WHERE v.resume_id = r.id AND v.model_id = :model)"
READY = f"r.text IS NOT NULL AND (:model IS NULL OR {EMBEDDED})"


class PoolNotFoundError(LookupError):
    def __init__(self) -> None:
        super().__init__("This pool does not exist. It may have been deleted or expired.")


@dataclass(frozen=True)
class Pool:
    id: str
    name: str
    created_at: float
    expires_at: float | None
    version: int
    total: int
    ready: int
    failed: int

    @property
    def waiting(self) -> int:
        return self.total - self.ready - self.failed


@dataclass(frozen=True)
class StoredResume:
    id: int
    name: str
    size: int
    problem: str | None = None


@dataclass(frozen=True)
class IndexedResume:
    """What a ranking needs of one resume."""

    id: int
    name: str
    size: int
    text: str
    vectors: np.ndarray | None


class PoolStore:
    """Every call opens its own connection, so all threads can use one store."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Kept open: SQLite tidies up its log files whenever the last connection closes.
        self._keeper = self._open()
        # Readers and one writer can work at the same time.
        self._keeper.execute("PRAGMA journal_mode = WAL")
        self._create_tables()

    def close(self) -> None:
        self._keeper.close()

    def _open(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA synchronous = NORMAL")
        # Overwrite deleted resumes instead of only marking their space as free.
        connection.execute("PRAGMA secure_delete = ON")
        return connection

    @contextmanager
    def _connection(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        """One transaction, undone if the block fails."""
        connection = self._open()
        try:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _create_tables(self) -> None:
        with self._connection(write=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in SCHEMA.split(";\n"):
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION:
                raise RuntimeError(
                    f"{self.path} was made by another version of this program (format {version}, "
                    f"expected {SCHEMA_VERSION}). Move it away to start with an empty database."
                )

    # Pools

    def create_pool(self, name: str, days: float | None) -> str:
        """``days`` until the pool is deleted, or None to keep it."""
        # The command line would take an ID that starts with "-" for an option.
        while (pool_id := secrets.token_urlsafe(12)).startswith("-"):
            pass
        now = time.time()
        with self._connection(write=True) as db:
            db.execute(
                "INSERT INTO pools (id, name, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (pool_id, name, now, None if days is None else now + days * 86400),
            )
        return pool_id

    def pools(self, model_id: str | None) -> list[Pool]:
        return self._pools("1", {"model": model_id})

    def pool(self, pool_id: str, model_id: str | None) -> Pool:
        pools = self._pools("p.id = :pool", {"model": model_id, "pool": pool_id})
        if not pools:
            raise PoolNotFoundError
        return pools[0]

    def _pools(self, condition: str, values: dict) -> list[Pool]:
        with self._connection() as db:
            rows = db.execute(
                f"""SELECT p.*, COUNT(r.id) AS total, COUNT(r.problem) AS failed,
                    COALESCE(SUM({READY}), 0) AS ready
                FROM pools p LEFT JOIN resumes r ON r.pool_id = p.id
                WHERE {condition} AND (p.expires_at IS NULL OR p.expires_at > :now)
                GROUP BY p.id ORDER BY p.created_at DESC""",
                {**values, "now": time.time()},
            ).fetchall()
        return [Pool(**dict(row)) for row in rows]

    def version(self, pool_id: str) -> int:
        with self._connection() as db:
            row = db.execute(
                "SELECT version FROM pools WHERE id = ? AND (expires_at IS NULL OR expires_at > ?)",
                (pool_id, time.time()),
            ).fetchone()
        if row is None:
            raise PoolNotFoundError
        return row["version"]

    def delete_pool(self, pool_id: str) -> None:
        with self._connection(write=True) as db:
            deleted = db.execute("DELETE FROM pools WHERE id = ?", (pool_id,)).rowcount
        if not deleted:
            raise PoolNotFoundError
        self._empty_log()

    def delete_expired(self) -> int:
        with self._connection(write=True) as db:
            deleted = db.execute("DELETE FROM pools WHERE expires_at <= ?", (time.time(),)).rowcount
        if deleted:
            self._empty_log()
        return deleted

    def _empty_log(self) -> None:
        """Deleted text can also be in the write-ahead log."""
        self._keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # Resumes

    def add_files(self, pool_id: str, files: Sequence[tuple[str, bytes]]) -> int:
        """Save ``(name, content)`` files to be read later. Returns how many are new.

        A file that is already in the pool is skipped, unless it could not be read before.
        """
        added = 0
        with self._connection(write=True) as db:
            if not db.execute("SELECT 1 FROM pools WHERE id = ?", (pool_id,)).fetchone():
                raise PoolNotFoundError
            for name, content in files:
                key = (pool_id, hashlib.sha256(content).hexdigest())
                db.execute(
                    "DELETE FROM resumes WHERE pool_id = ? AND sha256 = ? AND problem IS NOT NULL",
                    key,
                )
                cursor = db.execute(
                    "INSERT OR IGNORE INTO resumes (pool_id, sha256, name, size) "
                    "VALUES (?, ?, ?, ?)",
                    (*key, name, len(content)),
                )
                if cursor.rowcount:
                    db.execute("INSERT INTO files VALUES (?, ?)", (cursor.lastrowid, content))
                    added += 1
        return added

    def resumes(
        self, pool_id: str, limit: int, offset: int = 0, failed: bool = False
    ) -> list[StoredResume]:
        """Resumes in the order they were added, optionally only those that cannot be ranked."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT id, name, size, problem FROM resumes WHERE pool_id = ? "
                "AND (problem IS NOT NULL OR NOT ?) ORDER BY id LIMIT ? OFFSET ?",
                (pool_id, failed, limit, offset),
            ).fetchall()
        return [StoredResume(**dict(row)) for row in rows]

    def text(self, pool_id: str, resume_id: int) -> str | None:
        return self._one("SELECT text FROM resumes r WHERE", pool_id, resume_id)["text"]

    def file(self, pool_id: str, resume_id: int) -> tuple[str, bytes]:
        row = self._one(
            "SELECT name, content FROM resumes r JOIN files f ON f.resume_id = r.id WHERE",
            pool_id,
            resume_id,
        )
        return row["name"], row["content"]

    def _one(self, select: str, pool_id: str, resume_id: int) -> sqlite3.Row:
        with self._connection() as db:
            row = db.execute(
                f"{select} r.pool_id = ? AND r.id = ?", (pool_id, resume_id)
            ).fetchone()
        if row is None:
            raise LookupError("This resume does not exist. Its pool may have been deleted.")
        return row

    def delete_resume(self, pool_id: str, resume_id: int) -> None:
        self._one("SELECT id FROM resumes r WHERE", pool_id, resume_id)
        with self._connection(write=True) as db:
            db.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
            db.execute("UPDATE pools SET version = version + 1 WHERE id = ?", (pool_id,))
        self._empty_log()

    # Work that is still to do. It is found from the data, so it continues after a restart.

    def unread(self, limit: int) -> list[tuple[int, str, bytes]]:
        """The next ``(id, name, content)`` files without text."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT r.id, r.name, f.content FROM resumes r JOIN files f ON f.resume_id = r.id "
                "WHERE r.text IS NULL AND r.problem IS NULL ORDER BY r.id LIMIT ?",
                (limit,),
            ).fetchall()
        return [tuple(row) for row in rows]

    def save_texts(self, results: Sequence[tuple[int, str | None, str | None]]) -> None:
        """Save ``(id, text, problem)``. Resumes that were deleted in the meantime are ignored."""
        with self._connection(write=True) as db:
            db.executemany(
                "UPDATE resumes SET text = ?, problem = ? WHERE id = ?",
                [(text, problem, resume_id) for resume_id, text, problem in results],
            )
            self._raise_versions(db, [resume_id for resume_id, _, _ in results])

    def unembedded(self, model_id: str, limit: int) -> list[tuple[int, str]]:
        """The next ``(id, text)`` resumes without an embedding of this model."""
        with self._connection() as db:
            rows = db.execute(
                f"SELECT r.id, r.text FROM resumes r WHERE r.text IS NOT NULL AND NOT {EMBEDDED} "
                "ORDER BY r.id LIMIT :limit",
                {"model": model_id, "limit": limit},
            ).fetchall()
        return [tuple(row) for row in rows]

    def save_vectors(self, model_id: str, vectors: Sequence[tuple[int, np.ndarray]]) -> None:
        with self._connection(write=True) as db:
            db.executemany(
                "INSERT OR REPLACE INTO vectors (resume_id, model_id, parts, data) "
                "SELECT id, ?, ?, ? FROM resumes WHERE id = ?",
                [
                    (model_id, len(parts), parts.astype(np.float32).tobytes(), resume_id)
                    for resume_id, parts in vectors
                ],
            )
            self._raise_versions(db, [resume_id for resume_id, _ in vectors])

    def _raise_versions(self, db: sqlite3.Connection, resume_ids: Sequence[int]) -> None:
        marks = ",".join("?" * len(resume_ids))
        db.execute(
            "UPDATE pools SET version = version + 1 WHERE id IN "
            f"(SELECT pool_id FROM resumes WHERE id IN ({marks}))",
            resume_ids,
        )

    # Ranking

    def snapshot(
        self, pool_id: str, model_id: str | None, known: Collection[int] = ()
    ) -> tuple[int, set[int], list[IndexedResume]]:
        """The version of a pool, the IDs of all its ready resumes, and those not in ``known``."""
        values = {"pool": pool_id, "model": model_id}
        with self._connection() as db:
            pool = db.execute("SELECT version FROM pools WHERE id = ?", (pool_id,)).fetchone()
            if pool is None:
                raise PoolNotFoundError
            ids = {
                row["id"]
                for row in db.execute(
                    f"SELECT r.id FROM resumes r WHERE r.pool_id = :pool AND {READY}", values
                )
            }
            known = set(known)
            new = []
            if ids - known:
                rows = db.execute(
                    f"""SELECT r.id, r.name, r.size, r.text, v.parts, v.data FROM resumes r
                    LEFT JOIN vectors v ON v.resume_id = r.id AND v.model_id = :model
                    WHERE r.pool_id = :pool AND r.id > :after AND {READY} ORDER BY r.id""",
                    {**values, "after": min(ids - known) - 1},
                )
                for row in rows:
                    if row["id"] in known:
                        continue
                    vectors = None
                    if row["data"] is not None:
                        vectors = np.frombuffer(row["data"], np.float32).reshape(row["parts"], -1)
                    new.append(
                        IndexedResume(row["id"], row["name"], row["size"], row["text"], vectors)
                    )
        return pool["version"], ids, new
