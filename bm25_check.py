import json

import numpy as np

from lexical import KeywordIndex
from search import chunks, search

index = KeywordIndex(chunks)

with open("eval_questions.json", encoding="utf-8") as file:
    data = json.load(file)


def best_bm25(question):
    scores = index.scores(question)
    i = int(np.argmax(scores))
    return float(scores[i]), chunks[i]["text"]


print(f"{'vector':>6} {'bm25':>6}  question")
print("ANSWERABLE")
for item in data["answerable"]:
    vector = search(item["question"])[0]["score"]
    bm25, text = best_bm25(item["question"])
    hit = all(k.lower() in text.lower() for k in item["keywords"])
    print(f"{vector:6.2f} {bm25:6.2f}  {'hit ' if hit else 'MISS'} {item['question']}")

print("UNANSWERABLE")
for question in data["unanswerable"]:
    vector = search(question)[0]["score"]
    bm25, _ = best_bm25(question)
    print(f"{vector:6.2f} {bm25:6.2f}       {question}")