import sys
import time

from sentence_transformers import CrossEncoder

from search import search

question, phrase = sys.argv[1], sys.argv[2].lower()

t = time.time()
model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
print("model loaded in", round(time.time() - t, 1), "s")

candidates = search(question, top_k=15, hybrid=True)
print("answer chunk among the 15 candidates:",
      any(phrase in c["text"].lower() for c in candidates))

t = time.time()
scores = model.predict([(question, c["text"]) for c in candidates])
print("scored", len(candidates), "chunks in", round(time.time() - t, 2), "s\n")

order = sorted(range(len(candidates)), key=lambda i: -scores[i])
for new_rank, i in enumerate(order, 1):
    mark = "   <== has the answer" if phrase in candidates[i]["text"].lower() else ""
    print(new_rank, "(was", i + 1, ")", round(float(scores[i]), 2), candidates[i]["text"][:55], mark)
