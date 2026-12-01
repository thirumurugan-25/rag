import pytest

import store


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "test.db")
    store.init_db()


def test_same_name_cannot_be_stored_twice(temp_db):
    store.add_document("a.txt", "some text about zebras")
    with pytest.raises(ValueError):
        store.add_document("a.txt", "some text about zebras")
    assert len(store.list_documents()) == 1


def test_different_names_are_allowed(temp_db):
    store.add_document("a.txt", "text one")
    store.add_document("b.txt", "text two")
    assert len(store.list_documents()) == 2