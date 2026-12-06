import os
import re
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import search
import store
from loader import extract_text
from rag import answer
from ratelimit import RateLimiter

# On a public server, set MULTI_USER=1: every visitor then gets a private space.
MULTI_USER = os.getenv("MULTI_USER") == "1"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DOCUMENTS_PER_VISITOR = 5
MAX_CHUNKS_PER_VISITOR = 600
MAX_QUESTION_CHARS = 1000
KEEP_VISITOR_DATA_HOURS = 24
COOKIE_NAME = "sid"
SESSION_PATTERN = re.compile(r"^[A-Za-z0-9_-]{20,64}$")

visitor_limiter = RateLimiter(int(os.getenv("QUESTIONS_PER_MINUTE", "6")), window=60)
server_limiter = RateLimiter(int(os.getenv("SERVER_QUESTIONS_PER_MINUTE", "15")), window=60)


def _purge_old_visitor_data():
    if store.purge_older_than(KEEP_VISITOR_DATA_HOURS):
        search.clear_cache()


@asynccontextmanager
async def lifespan(app):
    if MULTI_USER:
        _purge_old_visitor_data()
    yield


app = FastAPI(title="RAG Chatbot API", lifespan=lifespan)


class Question(BaseModel):
    question: str


def current_owner(request: Request, response: Response):
    """Who is asking: the local owner on your own computer, otherwise the visitor's cookie."""
    if not MULTI_USER:
        return store.LOCAL_OWNER
    session = request.cookies.get(COOKIE_NAME, "")
    if not SESSION_PATTERN.match(session):  # missing, forged or malformed: start a new one
        session = secrets.token_urlsafe(24)
        response.set_cookie(
            COOKIE_NAME,
            session,
            max_age=KEEP_VISITOR_DATA_HOURS * 3600,
            httponly=True,
            secure=True,
            samesite="none",
        )
    return session


def _clean_filename(raw):
    return (raw or "").replace("\\", "/").split("/")[-1].strip()[:100]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/documents")
def documents(owner: str = Depends(current_owner)):
    return store.list_documents(owner)


@app.post("/documents")
def upload(file: UploadFile = File(...), owner: str = Depends(current_owner)):
    name = _clean_filename(file.filename)
    if not name:
        raise HTTPException(status_code=400, detail="The file has no name.")
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is too large (max 5 MB).")
    limits = {}
    if MULTI_USER:
        _purge_old_visitor_data()
        limits = {
            "max_documents": MAX_DOCUMENTS_PER_VISITOR,
            "max_chunks": MAX_CHUNKS_PER_VISITOR,
        }
    try:
        text = extract_text(name, data)
        doc_id, count = store.add_document(name, text, owner=owner, **limits)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    search.reload(owner)
    return {"id": doc_id, "name": name, "chunks": count}


@app.delete("/documents/{doc_id}")
def delete(doc_id: int, owner: str = Depends(current_owner)):
    if not store.delete_document(doc_id, owner=owner):
        raise HTTPException(status_code=404, detail="Document not found.")
    search.reload(owner)
    return {"deleted": doc_id}


@app.get("/history")
def history(owner: str = Depends(current_owner)):
    return store.list_messages(owner=owner)


@app.delete("/history")
def clear_history(owner: str = Depends(current_owner)):
    store.clear_messages(owner=owner)
    return {"cleared": True}


@app.post("/ask")
def ask(body: Question, owner: str = Depends(current_owner)):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Please type a question.")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"The question is too long (max {MAX_QUESTION_CHARS} characters).",
        )
    if MULTI_USER and not (visitor_limiter.allow(owner) and server_limiter.allow()):
        raise HTTPException(
            status_code=429,
            detail="Too many questions right now. Please wait a minute and try again.",
        )
    try:
        result = answer(question, owner=owner)
    except Exception as error:
        print("Language model error:", error)
        detail = (
            "The language model is busy or unavailable. Please try again in a minute."
            if MULTI_USER
            else f"The language model failed: {error}"
        )
        raise HTTPException(status_code=502, detail=detail)
    sources = [
        {"source": r["source"], "text": r["text"], "score": round(r["score"], 2)}
        for r in result["sources"]
    ]
    store.add_message("user", question, owner=owner)
    store.add_message("assistant", result["answer"], sources, owner=owner)
    return {"answer": result["answer"], "sources": sources}


app.mount("/", StaticFiles(directory="static", html=True), name="static")