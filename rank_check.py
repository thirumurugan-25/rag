import sys

from search import search

question, phrase = sys.argv[1], sys.argv[2].lower()
for hybrid in (False, True):
    results = search(question, top_k=100, hybrid=hybrid)
    for rank, r in enumerate(results, 1):
        if phrase in r["text"].lower():
            mode = "HYBRID" if hybrid else "VECTOR"
            print(mode, "rank", rank, "of", len(results), "score", round(r["score"], 2),
                  "coverage", round(r["coverage"], 2), "relevant", r["relevant"])
