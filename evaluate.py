import json
import sys

from search import search

path = sys.argv[1] if len(sys.argv) > 1 else "eval_questions.json"
with open(path, encoding="utf-8") as file:
    data = json.load(file)


def run(hybrid):
    ranks = []
    for item in data["answerable"]:
        results = search(item["question"], hybrid=hybrid)
        rank = None
        for position, r in enumerate(results, start=1):
            if r["relevant"] and all(k.lower() in r["text"].lower() for k in item["keywords"]):
                rank = position
                break
        ranks.append(rank)
        if rank != 1:
            print(f"  rank {rank or 'NONE'}: {item['question']}")

    refused = 0
    for question in data["unanswerable"]:
        kept = [r for r in search(question, hybrid=hybrid) if r["relevant"]]
        refused += not kept
        if kept:
            print(f"  passed through to Gemini: {question}")
    return ranks, refused


total_a = len(data["answerable"])
total_u = len(data["unanswerable"])
for name, hybrid in [("VECTOR ONLY", False), ("HYBRID", True)]:
    print(f"\n=== {name} ===")
    ranks, refused = run(hybrid)
    hit3 = sum(1 for r in ranks if r)
    hit1 = sum(1 for r in ranks if r == 1)
    mrr = sum(1 / r for r in ranks if r) / total_a
    print(f"  Hit@3 (right chunk in top 3): {hit3}/{total_a} = {hit3 / total_a:.0%}")
    print(f"  Hit@1 (right chunk first):    {hit1}/{total_a} = {hit1 / total_a:.0%}")
    print(f"  MRR:                          {mrr:.2f}")
    print(f"  Stopped by gate:              {refused}/{total_u} = {refused / total_u:.0%}")