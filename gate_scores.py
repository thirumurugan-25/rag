import json
import sys

from search import chunks, search

for fname in sys.argv[1:]:
    data = json.load(open(fname, encoding="utf-8"))
    right, wrong = [], []

    for item in data["answerable"]:
        kws = item["keywords"]
        kws = [kws] if isinstance(kws, str) else kws
        kws = [k.lower() for k in kws]
        results = search(item["question"], top_k=len(chunks), hybrid=False)
        scores = [r["score"] for r in results if any(k in r["text"].lower() for k in kws)]
        right.append((max(scores) if scores else 0.0, item["question"]))

    for q in data["unanswerable"]:
        top = search(q, top_k=1, hybrid=False)
        wrong.append((top[0]["score"] if top else 0.0, q))

    print(f"\n=== {fname} ===")
    print("Correct questions, LOWEST 5 scores of the right chunk:")
    for s, q in sorted(right)[:5]:
        print(f"  {s:.2f}  {q}")
    print("Out-of-scope questions, HIGHEST 5 best-match scores:")
    for s, q in sorted(wrong, reverse=True)[:5]:
        print(f"  {s:.2f}  {q}")
