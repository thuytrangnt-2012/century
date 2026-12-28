"""Offline: every approach stays in the budget, the split is parallel, failures fall back."""
import sys
from pathlib import Path

import evaluate as e
from incidents import CASES, SYSTEMS, logs

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


case = CASES[0]
everything = {s: logs(case, s) for s in SYSTEMS}


def total(shown):
    return e.size([x for v in shown.values() for x in v])


check("the logs do not fit the budget", total(everything) > e.BUDGET)
check("the budget is under 70% of the logs, so one agent cannot read them", all(e.BUDGET < 0.7 * e.size([x for s in SYSTEMS for x in logs(c, s)]) for c in CASES))
check("three workers can read their whole logs within the budget", all(sum(sorted(e.size(logs(c, s)) for s in SYSTEMS)[-3:]) <= e.BUDGET for c in CASES))
check("tail stays inside the budget", total(e.tail(everything, e.BUDGET)) <= e.BUDGET)
short = e.dedupe(everything, e.BUDGET)
check("dedupe stays inside the budget", total(short) <= e.BUDGET)
check("dedupe keeps every line that says why",
      all(any(line in shown for shown in short[s]) for c in CASES for s, lines in c[5].items()
          for line in lines for short in [e.dedupe({x: logs(c, x) for x in SYSTEMS}, e.BUDGET)]))
check("the same case gives the same logs", logs(case, "payments") == everything["payments"])


def fake(found="payments", plan=("orders", "payments")):
    asked = []

    def ask(who, role, brief, verify):
        asked.append(who)
        if role == "worker":
            here = who.endswith(found)
            line = everything[found][0]
            out = {"verdict": "here" if here else "not_here", "cause": "expired_certificate" if here else "none",
                   "evidence": [line] if here else [], "note": "n"}
        elif role == "planner":
            out = {"workers": list(plan), "reason": "r"}
        else:
            line = next(x for x in everything["payments"] if "certificate" in x)
            out = {"root_system": "payments", "cause": "expired_certificate", "evidence": [line]}
        verify(out)
        return out

    return ask, asked


ask, asked = fake()
lines = []
r = e.with_fallback(case, ask, lines.append)
check("a healthy run is orchestrated, with a parallel split",
      r == {"status": "orchestrated", "answer": ("payments", "expired_certificate")}
      and any("(parallel)" in x for x in lines))
ask, asked = fake()
r = e.with_fallback(case, e.broken(ask, "payments"), lambda x: None)
check("a broken worker leads to the fallback", r["status"] == "fallback" and "g1/fallback" in asked)
ask, asked = fake()
r = e.with_fallback(case, e.broken(ask, None), lambda x: None)
check("all workers broken still gives an answer", r["answer"] == ("payments", "expired_certificate"))
ask, asked = fake(found="queue")
r = e.with_fallback(case, ask, lambda x: None)
check("nobody finding the cause leads to the fallback", r.get("why") == "no worker found the cause")

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
