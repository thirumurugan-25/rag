
import json
import sys
import time

from rag import answer, NOT_FOUND

path = sys.argv[1] if len(sys.argv) > 1 else "eval_questions.json"
with open(path, encoding="utf-8") as file:
    questions = json.load(file)["unanswerable"]

refused = 0
for question in questions:
    try:
        result = answer(question)
    except Exception as error:
        print(f"ERROR   {question}\n        {error}")
        continue
    text = result["answer"]
    ok = NOT_FOUND.rstrip(".").lower() in text.lower()
    refused += ok
    stage = "gate" if not result["sources"] else "gemini"
    print(f"{'REFUSED ' if ok else 'ANSWERED'} ({stage})  {question}")
    if not ok:
        print("         ->", text[:200])
    if result["sources"]:
        time.sleep(2)

print(f"\nRefused: {refused}/{len(questions)}")