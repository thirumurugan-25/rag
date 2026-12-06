import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from chunker import chunk_text
from embedder import embed_texts

DB_PATH = Path("storage/rag.db")
LOCAL_OWNER = "local"  # used when running on your own computer


@contextmanager
def db():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _add_column_if_missing(conn, table, column, definition):
    # table and column names are fixed constants in this file, never user input
    columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db():
    with db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                owner TEXT NOT NULL DEFAULT 'local')"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                text TEXT NOT NULL,
                embedding BLOB NOT NULL)"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                owner TEXT NOT NULL DEFAULT 'local')"""
        )
        # upgrade databases created before owners existed
        _add_column_if_missing(conn, "documents", "owner", "TEXT NOT NULL DEFAULT 'local'")
        _add_column_if_missing(conn, "messages", "owner", "TEXT NOT NULL DEFAULT 'local'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents(owner)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_owner ON messages(owner)")


init_db()


def add_document(name, text, owner=LOCAL_OWNER, max_documents=None, max_chunks=None):
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("The document has no text.")
    with db() as conn:
        exists = conn.execute(
            "SELECT 1 FROM documents WHERE name = ? AND owner = ?", (name, owner)
        ).fetchone()
        doc_count, chunk_count = conn.execute(
            """SELECT COUNT(DISTINCT d.id), COUNT(c.id)
               FROM documents d LEFT JOIN chunks c ON c.doc_id = d.id
               WHERE d.owner = ?""",
            (owner,),
        ).fetchone()
    if exists:
        raise ValueError(
            f'"{name}" is already stored. Delete it first to upload a new version.'
        )
    if max_documents is not None and doc_count >= max_documents:
        raise ValueError(
            f"You can keep at most {max_documents} documents. Delete one first."
        )
    if max_chunks is not None and chunk_count + len(chunks) > max_chunks:
        raise ValueError(
            "That document is too long for the space you have left. "
            "Delete a document or upload a shorter one."
        )
    vectors = embed_texts(chunks)
    with db() as conn:
        cursor = conn.execute(
            "INSERT INTO documents (name, created_at, owner) VALUES (?, ?, ?)",
            (name, datetime.now().isoformat(timespec="seconds"), owner),
        )
        doc_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO chunks (doc_id, position, text, embedding) VALUES (?, ?, ?, ?)",
            [
                (doc_id, i, chunk, vector.astype("float32").tobytes())
                for i, (chunk, vector) in enumerate(zip(chunks, vectors))
            ],
        )
    return doc_id, len(chunks)


def list_documents(owner=LOCAL_OWNER):
    with db() as conn:
        rows = conn.execute(
            """SELECT d.id, d.name, d.created_at, COUNT(c.id)
               FROM documents d LEFT JOIN chunks c ON c.doc_id = d.id
               WHERE d.owner = ?
               GROUP BY d.id ORDER BY d.id""",
            (owner,),
        ).fetchall()
    return [
        {"id": r[0], "name": r[1], "created_at": r[2], "chunks": r[3]} for r in rows
    ]


def delete_document(doc_id, owner=LOCAL_OWNER):
    with db() as conn:
        cursor = conn.execute(
            "DELETE FROM documents WHERE id = ? AND owner = ?", (doc_id, owner)
        )
        return cursor.rowcount > 0


def load_all(owner=LOCAL_OWNER):
    with db() as conn:
        rows = conn.execute(
            """SELECT d.name, c.text, c.embedding
               FROM chunks c JOIN documents d ON d.id = c.doc_id
               WHERE d.owner = ?
               ORDER BY c.id""",
            (owner,),
        ).fetchall()
    if not rows:
        return [], np.zeros((0, 384), dtype="float32")
    chunks = [{"source": r[0], "text": r[1]} for r in rows]
    vectors = np.vstack([np.frombuffer(r[2], dtype="float32") for r in rows])
    return chunks, vectors


def add_message(role, content, sources=None, owner=LOCAL_OWNER):
    with db() as conn:
        conn.execute(
            "INSERT INTO messages (role, content, sources, created_at, owner) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                role,
                content,
                json.dumps(sources or []),
                datetime.now().isoformat(timespec="seconds"),
                owner,
            ),
        )


def list_messages(limit=100, owner=LOCAL_OWNER):
    with db() as conn:
        rows = conn.execute(
            """SELECT role, content, sources FROM
               (SELECT * FROM messages WHERE owner = ? ORDER BY id DESC LIMIT ?)
               ORDER BY id""",
            (owner, limit),
        ).fetchall()
    return [
        {"role": r[0], "content": r[1], "sources": json.loads(r[2])} for r in rows
    ]


def clear_messages(owner=LOCAL_OWNER):
    with db() as conn:
        conn.execute("DELETE FROM messages WHERE owner = ?", (owner,))


def purge_older_than(hours):
    """Delete visitors' documents and messages older than this. Never touches LOCAL_OWNER."""
    cutoff = (datetime.now() - timedelta(hours=hours)).isoformat(timespec="seconds")
    with db() as conn:
        cursor = conn.execute(
            "DELETE FROM documents WHERE owner != ? AND created_at < ?",
            (LOCAL_OWNER, cutoff),
        )
        conn.execute(
            "DELETE FROM messages WHERE owner != ? AND created_at < ?",
            (LOCAL_OWNER, cutoff),
        )
        return cursor.rowcount


if __name__ == "__main__":
    for document in list_documents():
        print(document)
    chunks, vectors = load_all()
    print("Loaded", len(chunks), "chunks, vectors shape", vectors.shape)

    add_message("user", "test question")
    add_message("assistant", "test answer", [{"source": "x.txt", "text": "t", "score": 0.5}])
    print(list_messages())
    clear_messages()
    print("After clear:", list_messages())