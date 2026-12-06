from llm import generate
from search import retrieve
from store import LOCAL_OWNER

NOT_FOUND = "I could not find that in the documents."

INSTRUCTIONS = (
    "Answer the question using ONLY the context passages below. "
    f'If the context does not contain the answer, reply exactly: "{NOT_FOUND}" '
    "Do not use outside knowledge. Be concise. "
    "Cite the passages you used like [1] or [2]."
)


def build_prompt(question, results):
    context = "\n\n".join(
        f"[{i}] {r['text']}" for i, r in enumerate(results, start=1)
    )
    return f"{INSTRUCTIONS}\n\nContext:\n{context}\n\nQuestion: {question}"


def answer(question, owner=LOCAL_OWNER):
    results = retrieve(question, owner=owner)
    if not results:
        return {"answer": NOT_FOUND, "sources": []}
    prompt = build_prompt(question, results)
    return {"answer": generate(prompt), "sources": results}


if __name__ == "__main__":
    question = input("Ask a question: ")
    result = answer(question)
    print("\nAnswer:", result["answer"])
    for i, r in enumerate(result["sources"], start=1):
        print(f"\n[{i}] {r['source']} (score {r['score']:.2f}): {r['text'][:100]}...")