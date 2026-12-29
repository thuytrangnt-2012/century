"""Offline checks of the scoring itself. Writes checks.log."""
from pathlib import Path

import evaluate as ev

passed = total = 0
lines = []


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    lines.append(("PASS " if ok else "FAIL ") + name)
    print(lines[-1])


s = ev.retrieval_scores([1, 2, 4, None])
check("recall@k counts only golds within k", (s["recall@1"], s["recall@2"], s["recall@4"]) == (0.25, 0.5, 0.75))
check("MRR averages 1/rank, a miss is 0", abs(s["mrr@4"] - (1 + 0.5 + 0.25) / 4) < 1e-9)
passages = [{"source": "a.md", "text": "mã 60s"}, {"source": "b.md", "text": "mã 60s"}]
check("the right text in the wrong document does not count", ev.rank_of_gold(passages, "b.md", "60s") == 2)
check("a missing passage gives no rank", ev.rank_of_gold(passages, "c.md", "60s") is None)
check("every label points at a real chunk", len(ev.evaluate_retrieval(ev.rag.load_chunks())) == len(ev.ANSWERABLE))


def answer(*pairs):
    return lambda items: {"verdicts": [{"n": n, "supported": v} for n, v in pairs]}


items = [("a", ["x"]), ("b", ["y"])]
check("verdicts are matched by number, not by order", ev.judged(items, answer((2, False), (1, True))) == [True, False])
for name, bad in (("a skipped sentence", answer((1, True))), ("a repeated number", answer((1, True), (1, True)))):
    try:
        ev.judged(items, bad)
        check(f"{name} stops the run", False)
    except RuntimeError:
        check(f"{name} stops the run", True)

lines.append(f"{passed}/{total} passed")
print(lines[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
raise SystemExit(passed != total)
