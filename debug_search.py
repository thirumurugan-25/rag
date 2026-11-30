import sys

from search import search

question = " ".join(sys.argv[1:]) or input("Question: ")
for hybrid in (False, True):
    print("\nHYBRID" if hybrid else "\nVECTOR ONLY")
    for r in search(question, hybrid=hybrid):
        print(
            f"  vector {r['score']:.2f}  coverage {r['coverage']:.2f}  "
            f"relevant={r['relevant']}  {r['text'][:70]}"
        )