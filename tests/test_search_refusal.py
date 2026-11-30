import pytest

import search
import store

DOC = (
    "A deadlock occurs when two or more transactions each wait for a lock held by another, "
    "so none of them can continue. The database detects a deadlock and resolves it by rolling "
    "back one of the transactions, called the victim. "
    "A foreign key is a column in one table that refers to the primary key of another table."
)


@pytest.fixture
def temp_index(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    store.init_db()
    doc_id, _ = store.add_document("test_notes.txt", DOC)
    search.reload()
    yield doc_id
    # monkeypatch restores the real DB_PATH after the test; reload so the
    # search module is not left pointing at the temporary data
    monkeypatch.undo()
    search.reload()


def relevant(question):
    return [r for r in search.search(question, top_k=3) if r["relevant"]]


def test_answerable_question_finds_the_right_chunk(temp_index):
    results = relevant("What is a deadlock?")
    assert results
    assert "victim" in results[0]["text"]
    assert results[0]["source"] == "test_notes.txt"


def test_unrelated_question_is_refused_by_the_gate(temp_index):
    assert relevant("How do I cook biryani?") == []
    assert relevant("Who won the cricket world cup?") == []


def test_deleted_document_is_no_longer_found(temp_index):
    store.delete_document(temp_index)
    search.reload()
    assert relevant("What is a deadlock?") == []