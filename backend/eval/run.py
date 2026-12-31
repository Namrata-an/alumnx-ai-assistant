"""Asks the real assistant all the questions and checks the key facts. Costs about Rs 2.

Usage, with the database running:  python backend/eval/run.py
"""
import json
import sys
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

from app import agent, db, knowledge

db.start()
knowledge.sync()
questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
passed = total_cost = 0
for item in questions:
    # A random ID means no saved history, so every question stands alone.
    answer, turn = agent.reply(uuid4(), item["ask"])
    missing = [text for text in item.get("expect", []) if text.lower() not in answer.lower()]
    leaked = [text for text in item.get("reject", []) if text.lower() in answer.lower()]
    ok = not missing and not leaked
    passed += ok
    total_cost += sum(call["cost_usd"] for call in turn.usage.calls)
    print(f"{'PASS' if ok else 'FAIL'}  {item['ask']}")
    if not ok:
        print(f"      missing {missing}, should not contain {leaked}\n      reply: {answer}")
print(f"\n{passed} of {len(questions)} passed. Cost: ${total_cost:.4f}")
db.pool.close()
