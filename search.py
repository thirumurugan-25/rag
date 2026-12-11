import threading
from collections import OrderedDict

import numpy as np

from embedder import embed_texts
from lexical import KeywordIndex
from store import LOCAL_OWNER, load_all

MIN_SCORE = 0.10             # a chunk is relevant if its cosine similarity is at least this ...
MIN_COVERAGE = 1.0           # ... or it contains every keyword of the question
MIN_KEYWORD_COVERAGE = 0.5   # a chunk only gets a keyword vote if it has at least half of the question's keywords
RRF_K = 60
MAX_CACHED_VISITORS = 50     # visitor indexes kept in memory; the oldest are dropped first
NEIGHBOURS = 1               # also give the model this many chunks before and after each hit

_lock = threading.Lock()


def _load(owner):
    owner_chunks, owner_vectors = load_all(owner)
    return owner_chunks, owner_vectors, KeywordIndex(owner_chunks)


# The local index keeps its old module-level names so scripts such as gate_scores.py still work.
chunks, chunk_vectors, keyword_index = _load(LOCAL_OWNER)
_visitor_indexes = OrderedDict()


def reload(owner=LOCAL_OWNER):
    global chunks, chunk_vectors, keyword_index
    with _lock:
        if owner == LOCAL_OWNER:
            chunks, chunk_vectors, keyword_index = _load(LOCAL_OWNER)
        else:
            _visitor_indexes.pop(owner, None)


def clear_cache():
    with _lock:
        _visitor_indexes.clear()


def _index_for(owner):
    with _lock:
        if owner == LOCAL_OWNER:
            return chunks, chunk_vectors, keyword_index
        if owner in _visitor_indexes:
            _visitor_indexes.move_to_end(owner)
        else:
            _visitor_indexes[owner] = _load(owner)
            while len(_visitor_indexes) > MAX_CACHED_VISITORS:
                _visitor_indexes.popitem(last=False)
        return _visitor_indexes[owner]


def _ranks(scores):
    """Rank of each item, 1 = best."""
    order = np.argsort(scores)[::-1]
    ranks = np.empty(len(scores), dtype=int)
    ranks[order] = np.arange(1, len(scores) + 1)
    return ranks


def _with_neighbours(owner_chunks, i):
    """Text of chunk i plus its neighbours from the same document."""
    parts = []
    for j in range(i - NEIGHBOURS, i + NEIGHBOURS + 1):
        if 0 <= j < len(owner_chunks) and owner_chunks[j]["source"] == owner_chunks[i]["source"]:
            parts.append(owner_chunks[j]["text"])
    return " ".join(parts)


def search(question, top_k=3, hybrid=True, owner=LOCAL_OWNER):
    owner_chunks, owner_vectors, owner_keywords = _index_for(owner)
    if len(owner_chunks) == 0:
        return []
    question_vector = embed_texts([question])[0]
    vector_scores = owner_vectors @ question_vector

    if hybrid:
        bm25_scores = np.array(owner_keywords.scores(question))
        coverage = np.array(owner_keywords.coverage(question))
        fused = 1.0 / (RRF_K + _ranks(vector_scores))
        has_keywords = (bm25_scores > 0) & (coverage >= MIN_KEYWORD_COVERAGE)
        fused = fused + np.where(
            has_keywords, 1.0 / (RRF_K + _ranks(bm25_scores)), 0.0
        )
        order = np.argsort(fused)[::-1][:top_k]
    else:
        coverage = np.zeros(len(owner_chunks))
        order = np.argsort(vector_scores)[::-1][:top_k]

    return [
        {
            "source": owner_chunks[i]["source"],
            "text": _with_neighbours(owner_chunks, i),
            "score": float(vector_scores[i]),
            "coverage": float(coverage[i]),
            "relevant": bool(
                vector_scores[i] >= MIN_SCORE
                or (hybrid and coverage[i] >= MIN_COVERAGE)
            ),
        }
        for i in order
    ]


def retrieve(question, top_k=3, hybrid=True, owner=LOCAL_OWNER):
    return [r for r in search(question, top_k, hybrid, owner) if r["relevant"]]


def overview(owner=LOCAL_OWNER, max_chunks=10):
    """Evenly spaced chunks from across the whole of an owner's documents (for summaries)."""
    owner_chunks, _, _ = _index_for(owner)
    n = len(owner_chunks)
    if n == 0:
        return []
    if n <= max_chunks:
        picks = list(range(n))
    else:
        picks = sorted({round(k * (n - 1) / (max_chunks - 1)) for k in range(max_chunks)})
    return [
        {
            "source": owner_chunks[i]["source"],
            "text": owner_chunks[i]["text"],
            "score": 0.0,
            "coverage": 0.0,
            "relevant": True,
        }
        for i in picks
    ]


if __name__ == "__main__":
    question = input("Ask a question: ")
    results = retrieve(question)
    if not results:
        print("I could not find that in the documents.")
    for r in results:
        print(f"\n{r['source']}  vector {r['score']:.2f}  coverage {r['coverage']:.2f}")
        print(r["text"][:100])