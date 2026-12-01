import numpy as np

from embedder import embed_texts
from lexical import KeywordIndex
from store import load_all

MIN_SCORE = 0.10             # a chunk is relevant if its cosine similarity is at least this ...
MIN_COVERAGE = 1.0           # ... or it contains every keyword of the question
MIN_KEYWORD_COVERAGE = 0.5   # a chunk only gets a keyword vote if it has at least half of the question's keywords
RRF_K = 60

chunks, chunk_vectors = load_all()
keyword_index = KeywordIndex(chunks)


def reload():
    global chunks, chunk_vectors, keyword_index
    chunks, chunk_vectors = load_all()
    keyword_index = KeywordIndex(chunks)


def _ranks(scores):
    """Rank of each item, 1 = best."""
    order = np.argsort(scores)[::-1]
    ranks = np.empty(len(scores), dtype=int)
    ranks[order] = np.arange(1, len(scores) + 1)
    return ranks


def search(question, top_k=3, hybrid=True):
    if len(chunks) == 0:
        return []
    question_vector = embed_texts([question])[0]
    vector_scores = chunk_vectors @ question_vector

    if hybrid:
        bm25_scores = np.array(keyword_index.scores(question))
        coverage = np.array(keyword_index.coverage(question))
        fused = 1.0 / (RRF_K + _ranks(vector_scores))
        has_keywords = (bm25_scores > 0) & (coverage >= MIN_KEYWORD_COVERAGE)
        fused = fused + np.where(
            has_keywords, 1.0 / (RRF_K + _ranks(bm25_scores)), 0.0
        )
        order = np.argsort(fused)[::-1][:top_k]
    else:
        coverage = np.zeros(len(chunks))
        order = np.argsort(vector_scores)[::-1][:top_k]

    return [
        {
            "source": chunks[i]["source"],
            "text": chunks[i]["text"],
            "score": float(vector_scores[i]),
            "coverage": float(coverage[i]),
            "relevant": bool(
                vector_scores[i] >= MIN_SCORE
                or (hybrid and coverage[i] >= MIN_COVERAGE)
            ),
        }
        for i in order
    ]


def retrieve(question, top_k=3, hybrid=True):
    return [r for r in search(question, top_k, hybrid) if r["relevant"]]


if __name__ == "__main__":
    question = input("Ask a question: ")
    results = retrieve(question)
    if not results:
        print("I could not find that in the documents.")
    for r in results:
        print(f"\n{r['source']}  vector {r['score']:.2f}  coverage {r['coverage']:.2f}")
        print(r["text"][:100])
