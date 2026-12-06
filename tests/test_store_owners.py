import sqlite3

import pytest

import store


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    store.init_db()


def test_visitors_cannot_see_or_delete_each_others_documents(temp_db):
    id_a, _ = store.add_document("notes.txt", "zebras have stripes", owner="alice")
    store.add_document("notes.txt", "lions have manes", owner="bob")  # same name is fine

    assert [d["name"] for d in store.list_documents("alice")] == ["notes.txt"]
    assert len(store.load_all("alice")[0]) == 1
    assert "zebras" in store.load_all("alice")[0][0]["text"]
    assert "lions" in store.load_all("bob")[0][0]["text"]

    assert store.delete_document(id_a, owner="bob") is False
    assert len(store.list_documents("alice")) == 1
    assert store.delete_document(id_a, owner="alice") is True


def test_document_limit(temp_db):
    store.add_document("a.txt", "one", owner="u", max_documents=2)
    store.add_document("b.txt", "two", owner="u", max_documents=2)
    with pytest.raises(ValueError):
        store.add_document("c.txt", "three", owner="u", max_documents=2)


def test_chunk_limit(temp_db):
    long_text = "word " * 200  # makes 3 chunks
    with pytest.raises(ValueError):
        store.add_document("long.txt", long_text, owner="u", max_chunks=2)
    assert store.list_documents("u") == []


def test_chat_history_is_per_visitor(temp_db):
    store.add_message("user", "hello", owner="alice")
    store.add_message("user", "hi", owner="bob")
    assert [m["content"] for m in store.list_messages(owner="alice")] == ["hello"]
    store.clear_messages(owner="alice")
    assert store.list_messages(owner="alice") == []
    assert len(store.list_messages(owner="bob")) == 1


def test_purge_removes_old_visitor_data_but_never_local_data(temp_db):
    store.add_document("visitor.txt", "old visitor text", owner="alice")
    store.add_document("mine.txt", "my own text")  # local owner
    with store.db() as conn:
        conn.execute("UPDATE documents SET created_at = '2020-01-01T00:00:00'")
    assert store.purge_older_than(24) == 1
    assert store.list_documents("alice") == []
    assert [d["name"] for d in store.list_documents()] == ["mine.txt"]


def test_old_database_without_owner_column_is_upgraded(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE documents (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "name TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "role TEXT NOT NULL, content TEXT NOT NULL, "
        "sources TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL)"
    )
    conn.execute("INSERT INTO documents (name, created_at) VALUES ('old.txt', '2026-01-01T00:00:00')")
    conn.commit()
    conn.close()

    monkeypatch.setattr(store, "DB_PATH", path)
    store.init_db()
    assert [d["name"] for d in store.list_documents()] == ["old.txt"]