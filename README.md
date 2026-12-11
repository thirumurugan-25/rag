# RAG Document Q&A

A full-stack chatbot that answers questions **only from documents you upload** (.txt, .md, .pdf), cites the passages it used, and **refuses** when the answer is not in the documents.

Built from scratch to study one problem in depth: making retrieval-augmented generation (RAG) accurate, and *measuring* whether each change actually helps.

## Features

- **Hybrid search**: keyword search (BM25) and meaning-based search (embeddings) merged with Reciprocal Rank Fusion, so typos, exact terms and paraphrases are all handled.
- **Two-layer refusal**: a cheap relevance gate rejects clearly unrelated questions before any API call; a strict prompt makes the model refuse topic-related questions the documents don't answer.
- **Citations**: every answer lists the source passages with file name and score.
- **Full stack**: FastAPI backend, SQLite database (documents, chunks, embeddings, chat history), plain HTML/CSS/JS frontend served by the same app.
- **Evaluated**: scripts measure retrieval quality, refusal behaviour and answer correctness. Unit tests cover chunking, keyword search and refusal.

## How it works

```
Upload ──► Extract text ──► Chunk (80 words, 20 overlap) ──► Embed ──► SQLite
                                                                         │
Question ──► Vector search ─┐                                            │
                            ├─► Fuse (RRF) ──► Relevance gate ──► Top 3 chunks
Question ──► BM25 keywords ─┘                       │ (no relevant chunk: refuse)
                                                    ▼
                                    Prompt + Gemini ──► Answer with [1] [2] citations
```

| File | Role |
|------|------|
| `loader.py` | Reads .txt / .md / .pdf |
| `chunker.py` | Splits text into overlapping word chunks |
| `embedder.py` | Embeds text with `all-MiniLM-L6-v2` (384 dimensions, normalised) |
| `lexical.py` | Tokeniser, BM25 scores, keyword coverage |
| `store.py` | SQLite storage (documents, chunks, chat messages) |
| `search.py` | Hybrid search and relevance gate |
| `llm.py` | Gemini API call |
| `rag.py` | Prompt building and answering |
| `api.py` | FastAPI endpoints and static file serving |
| `static/index.html` | Chat interface |
| `evaluate.py`, `eval_*.py`, `eval_*.json` | Evaluation scripts and test questions |
| `tests/` | pytest unit tests |

## Setup (Windows PowerShell)

Requires Python 3.12 and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a file named `.env` in the project folder:

```
GEMINI_API_KEY=your_key_here
```

Run the app (the first start downloads the embedding model, so it needs internet once):

```powershell
uvicorn api:app
```

Open http://127.0.0.1:8000, upload a document, and ask questions. A sample document is in `data/notes.txt`. Interactive API docs are at `/docs`.

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Health check |
| GET | `/documents` | List documents |
| POST | `/documents` | Upload a document (max 5 MB) |
| DELETE | `/documents/{id}` | Delete a document and its chunks |
| POST | `/ask` | Ask a question, returns answer and sources |
| GET / DELETE | `/history` | Read or clear chat history |

## Tests and evaluation

```powershell
python -m pytest -q          # 23 unit tests, no API key needed
python evaluate.py           # retrieval: vector-only vs hybrid
python evaluate.py eval_dbms.json
python eval_refusal.py       # whole-system refusal (calls Gemini)
python eval_answers.py       # answer correctness (calls Gemini)
```

The test questions in `eval_dbms.json` and `eval_answers.json` refer to a DBMS study-notes PDF that is not included in this repository, so upload your own document and edit the questions to match.

## Results

Measured on two documents (ML study notes, 8 chunks; DBMS notes PDF, 18 chunks) in the same index. Hit@3 = the right chunk is in the top 3; Hit@1 = it is ranked first; MRR = mean reciprocal rank.

| Test set | Mode | Hit@3 | Hit@1 | MRR |
|---|---|---|---|---|
| DBMS (22 questions) | Vector only | 100% | 86% | 0.93 |
| DBMS (22 questions) | Hybrid | 100% | 91% | 0.95 |
| ML notes (19 questions) | Vector only | 95% | 74% | 0.82 |
| ML notes (19 questions) | Hybrid | 100% | 89% | 0.94 |
| Offer letter PDF with a table (5 questions) | Vector only | 100% | 100% | 1.00 |
| Offer letter PDF with a table (5 questions) | Hybrid | 100% | 100% | 1.00 |
| Comparison PDF with a table (7 questions) | Vector only | 100% | 86% | 0.93 |
| Comparison PDF with a table (7 questions) | Hybrid | 100% | 71% | 0.86 |

- **Refusal:** all 10 out-of-scope questions were refused on each document by the whole system (gate plus Gemini). The gate alone stops only clearly unrelated questions; topic-related ones (e.g. "What is the CAP theorem?" against database notes) depend on the prompt-level refusal.
- **Answer correctness:** 13/13 single-fact questions passed required-word checks, including a trap question that checks the model adds no outside facts.

Full log with every version, failures and caveats: [RESULTS.md](RESULTS.md).

## Design decisions and what I learned

- **Why a gate and a prompt:** similarity scores for related-but-missing questions (0.37 to 0.47) overlap with correct questions (0.27 to 0.69), so no single cutoff can separate them.
- **Why hybrid:** vectors handle typos and paraphrase, BM25 handles exact terms. The gate also accepts a chunk that contains *all* the question's keywords, which rescued "what is k means" (vector score 0.19, just under the 0.20 cutoff).
- **A real failure, then a fix:** "compare different types of joints" was refused because generic words ("different", "types") gave keyword votes to irrelevant chunks. Fix: a chunk gets a keyword vote only if it contains at least half of the question's keywords. The failing questions were added to the test set.
- **No re-ranker:** all correct chunks were already in the top 3 sent to the model, and a second model would cost memory and latency.
- **Security basics:** parameterised SQL, text rendered with `textContent`, upload size limit, API key kept in `.env` and excluded from Git.

## Limitations

- Test sets are small and were written by the author, so results show the system works on these cases, not that it is generally accurate.
- Constants (0.10 score cutoff, 0.5 keyword coverage, RRF constant 60) were chosen after seeing failures and not tuned.
- Fixed-size word chunks can cut a sentence in half; sentence-aware chunking is a planned improvement.
- No OCR for scanned PDFs, and images are not understood. Tables are read row by row, which works on tables with detectable cell borders (tested on two PDFs only). Bullet symbols in some PDFs appear as "(cid:127)" in the sources.
- Answer-correctness tests cover single-passage lookups only, not questions that need several passages.
- Each question is answered independently (chat history is stored but not used as context).

## Deploy and run it publicly

The app has a public mode (`MULTI_USER=1`) so strangers can use it from a link without seeing each other's files.

### Run it

Terminal 1 (the app):

```
$env:MULTI_USER = "1"
uvicorn api:app
```

Terminal 2 (a free Cloudflare quick tunnel, no account needed):

```
cloudflared tunnel --url http://localhost:8000
```

It prints a link like `https://something-random.trycloudflare.com`. Anyone with that link can upload a PDF or text file and ask questions about it.

### What public mode does

- Each visitor gets a random session cookie and a private space. Nobody can see another visitor's documents or chat history.
- Limits per visitor: 5 documents, 600 chunks, 5 MB per upload, 1000 characters per question.
- Rate limits: 6 questions per minute per visitor and 15 per minute for the whole server (the app uses one shared Gemini API key).
- A visitor's data is deleted after 24 hours.
- Error messages are generic, so internals are not exposed.
- The API key lives in `.env`, which is never committed.

### Honest limitations

- It is only online while my PC is on and both terminals are running. The link changes every time the tunnel restarts.
- Scanned PDFs (images with no text) are not supported. There is no OCR.
- Summary questions use evenly spaced samples of the document, not the whole text.
- Test sets are small and written by me, so the accuracy numbers above are indicative, not a guarantee for every PDF.

### Always-on options

The included `Dockerfile` runs the same app on any Docker host (for example a free Oracle Cloud VM or a paid Hugging Face Space).

### Later improvements

- Neighbour expansion: each retrieved chunk is sent with the chunks before and after it, so answers that cross a chunk boundary are complete.
- Summary mode for "summarize" or "overview" questions.