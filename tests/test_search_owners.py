import pytest

import search
import store


@pytest.fixture
def two_visitors(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    store.init_db()
    store.add_document(
        "zoo.txt",
        "Zebras are African animals with black and white stripes. "
        "A group of zebras is called a dazzle.",
        owner="alice",
    )
    store.add_document(
        "db.txt",
        "A deadlock occurs when two transactions each wait for a lock held by the other. "
        "The database resolves it by rolling back one transaction, called the victim.",
        owner="bob",
    )
    search.clear_cache()
    yield
    search.clear_cache()


def test_each_visitor_only_searches_their_own_documents(two_visitors):
    for r in search.search("What is a deadlock?", owner="alice"):
        assert r["source"] == "zoo.txt"
        assert "deadlock" not in r["text"].lower()
    for r in search.search("What is a group of zebras called?", owner="bob"):
        assert r["source"] == "db.txt"
        assert "zebra" not in r["text"].lower()

    found = search.retrieve("What is a deadlock?", owner="bob")
    assert found
    assert "victim" in found[0]["text"]


def test_visitor_without_documents_finds_nothing(two_visitors):
    assert search.search("anything at all", owner="nobody") == []


def test_new_documents_appear_after_reload(two_visitors):
    assert search.search("What do pandas eat?", owner="carol") == []
    store.add_document("pandas.txt", "Pandas eat bamboo all day long.", owner="carol")
    search.reload("carol")
    found = search.retrieve("What do pandas eat?", owner="carol")
    assert found
    assert "bamboo" in found[0]["text"]