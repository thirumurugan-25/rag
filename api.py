from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import search
import store
from loader import extract_text
from rag import answer

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

app = FastAPI(title="RAG Chatbot API")


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/documents")
def documents():
    return store.list_documents()


@app.post("/documents")
def upload(file: UploadFile = File(...)):
    data = file.file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is too large (max 5 MB).")
    try:
        text = extract_text(file.filename, data)
        doc_id, count = store.add_document(file.filename, text)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    search.reload()
    return {"id": doc_id, "name": file.filename, "chunks": count}


@app.delete("/documents/{doc_id}")
def delete(doc_id: int):
    if not store.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    search.reload()
    return {"deleted": doc_id}


@app.get("/history")
def history():
    return store.list_messages()


@app.delete("/history")
def clear_history():
    store.clear_messages()
    return {"cleared": True}


@app.post("/ask")
def ask(body: Question):
    try:
        result = answer(body.question)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"The language model failed: {error}")
    sources = [
        {"source": r["source"], "text": r["text"], "score": round(r["score"], 2)}
        for r in result["sources"]
    ]
    store.add_message("user", body.question)
    store.add_message("assistant", result["answer"], sources)
    return {"answer": result["answer"], "sources": sources}


app.mount("/", StaticFiles(directory="static", html=True), name="static")