"""Live check against your real model: python -m edith.check"""
import sys
import time

from edith.config.settings import load_settings
from edith.core.engine import Engine

CASES = [("What is today's date and time right now?", None),
         ("How much RAM am I using?", "system_status"),
         ("What is the weather in Chennai right now?", "weather"),
         ("What is the latest news about ISRO?", "news"),
         ("What is 12 plus 30?", None)]

model = sys.argv[1] if len(sys.argv) > 1 else load_settings().model
print(f"Model: {model}")
for question, expected in CASES:
    engine = Engine(model)
    start = time.perf_counter()
    answer = engine.reply(question)
    ok = expected is None or expected in engine.used
    print(f"\n[{'PASS' if ok else 'FAIL'}] {question}  ({time.perf_counter() - start:.1f}s, tools: {engine.used})\n{answer}")
