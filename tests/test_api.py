import pytest
from fastapi.testclient import TestClient

import api
import search
import store
from ratelimit import RateLimiter


def upload(client, name, text):
    return client.post("/documents", files={"file": (name, text.encode(), "text/plain")})


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "t.db")
    store.init_db()
    monkeypatch.setattr(api, "MULTI_USER", True)
    monkeypatch.setattr(
        api, "answer", lambda question, owner=None: {"answer": f"echo {question}", "sources": []}
    )
    monkeypatch.setattr(api, "visitor_limiter", RateLimiter(2, 60))
    monkeypatch.setattr(api, "server_limiter", RateLimiter(100, 60))
    search.clear_cache()
    yield lambda: TestClient(api.app, base_url="https://testserver")
    search.clear_cache()


def test_visitors_only_see_their_own_documents(make_client):
    a, b = make_client(), make_client()
    assert upload(a, "zoo.txt", "Zebras have stripes and live in Africa.").status_code == 200
    assert [d["name"] for d in a.get("/documents").json()] == ["zoo.txt"]
    assert b.get("/documents").json() == []


def test_a_visitor_cannot_delete_someone_elses_document(make_client):
    a, b = make_client(), make_client()
    doc_id = upload(a, "zoo.txt", "Zebras have stripes.").json()["id"]
    b.get("/documents")  # b gets a cookie
    assert b.delete(f"/documents/{doc_id}").status_code == 404
    assert len(a.get("/documents").json()) == 1
    assert a.delete(f"/documents/{doc_id}").status_code == 200


def test_chat_history_is_private(make_client):
    a, b = make_client(), make_client()
    assert a.post("/ask", json={"question": "hello there"}).status_code == 200
    assert len(a.get("/history").json()) == 2
    assert b.get("/history").json() == []


def test_questions_per_minute_are_limited(make_client):
    a = make_client()
    assert a.post("/ask", json={"question": "one"}).status_code == 200
    assert a.post("/ask", json={"question": "two"}).status_code == 200
    assert a.post("/ask", json={"question": "three"}).status_code == 429


def test_a_forged_cookie_cannot_read_the_local_documents(make_client):
    store.add_document("secret.txt", "secret local text")  # belongs to the local owner
    client = make_client()
    client.cookies.set("sid", "local")
    response = client.get("/documents")
    assert response.json() == []
    assert "sid=" in response.headers.get("set-cookie", "")  # a fresh session was issued


def test_empty_and_overlong_questions_are_rejected(make_client):
    a = make_client()
    assert a.post("/ask", json={"question": "   "}).status_code == 400
    assert a.post("/ask", json={"question": "x" * 1001}).status_code == 400


def test_document_limit_per_visitor(make_client, monkeypatch):
    monkeypatch.setattr(api, "MAX_DOCUMENTS_PER_VISITOR", 2)
    a = make_client()
    assert upload(a, "1.txt", "first text").status_code == 200
    assert upload(a, "2.txt", "second text").status_code == 200
    assert upload(a, "3.txt", "third text").status_code == 400


def test_local_mode_uses_the_local_owner_and_sets_no_cookie(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "t.db")
    store.init_db()
    monkeypatch.setattr(api, "MULTI_USER", False)
    client = TestClient(api.app)
    assert upload(client, "mine.txt", "my own notes").status_code == 200
    assert [d["name"] for d in store.list_documents()] == ["mine.txt"]
    assert "sid" not in client.cookies
    monkeypatch.undo()
    search.reload()  # put the real local index back