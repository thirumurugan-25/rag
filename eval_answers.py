import json
import sys
import time

from rag import answer

path = sys.argv[1] if len(sys.argv) > 1 else "eval_answers.json"
with open(path, encoding="utf-8") as file:
    items = json.load(file)


def has(text, requirement):
    return any(option.strip() in text for option in requirement.lower().split("|"))


passed = 0
for item in items:
    try:
        result = answer(item["question"])
    except Exception as error:
        print(f"ERROR  {item['question']}\n       {error}")
        continue
    reply = result["answer"]
    text = reply.lower()
    missing = [r for r in item.get("must_include", []) if not has(text, r)]
    forbidden = [r for r in item.get("must_not_include", []) if has(text, r)]
    ok = not missing and not forbidden
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {item['question']}")
    print(f"      {reply[:160]}")
    if not ok:
        print(f"      missing: {missing}   forbidden found: {forbidden}")
    time.sleep(4)

print(f"\nPassed: {passed}/{len(items)}")