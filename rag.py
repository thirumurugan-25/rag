import re

from llm import generate
from search import overview, retrieve
from store import LOCAL_OWNER

NOT_FOUND = "I could not find that in the documents."

TOP_K = 5   # how many closest chunks (plus neighbours) the model gets

INSTRUCTIONS = (
   
    "Answer the question using ONLY the context passages below. "
    f'If the context does not contain the answer, reply exactly: "{NOT_FOUND}" '
    "Do not use outside knowledge and do not invent details. "
    "Give a complete answer that covers every relevant point in the passages, "
    "including all items of any list. "
    "Format the answer in Markdown: start with a one-sentence direct answer, "
    "then use bullet points or a numbered list when there are several items or steps, "
    "and put key terms in bold. "
    "Cite the passages you used like [1] or [2]."

)

SUMMARY_INSTRUCTIONS = (
    "The passages below are samples taken at even intervals from across the whole document(s). "
    "Write a short summary of what the document(s) cover, using ONLY these passages. "
    "Do not use outside knowledge and do not invent details. "
    "Say that the summary is based on sampled passages. "
    "Cite the passages you used like [1] or [2]."
)

# Questions asking for a summary or overview use samples from the whole document
# instead of the closest chunks, because "summarize" matches no particular chunk.
SUMMARY_PATTERN = re.compile(
    r"summar|overview|\bgist\b|tl;?dr|\b(document|pdf|file|doc|notes)\s+(is\s+)?about\b",
    re.IGNORECASE,
)


def is_summary_request(question):
    return bool(SUMMARY_PATTERN.search(question))


def build_prompt(question, results, instructions=INSTRUCTIONS):
    context = "\n\n".join(
        f"[{i}] {r['text']}" for i, r in enumerate(results, start=1)
    )
    return f"{instructions}\n\nContext:\n{context}\n\nQuestion: {question}"


def answer(question, owner=LOCAL_OWNER):
    if is_summary_request(question):
        results = overview(owner=owner)
        if not results:
            return {"answer": NOT_FOUND, "sources": []}
        prompt = build_prompt(question, results, SUMMARY_INSTRUCTIONS)
        return {"answer": generate(prompt), "sources": results}

    results = retrieve(question, top_k=TOP_K, owner=owner)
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