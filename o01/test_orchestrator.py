"""Offline: routing comes first, the worker limit cannot be exceeded, made-up evidence is refused."""
import sys
from pathlib import Path

import orchestrator as o
from cases import CASES, SYSTEMS, logs

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


def refused(fn, value):
    try:
        fn(value)
        return False
    except ValueError:
        return True


def fake(first_verdict, plan, found=None):
    """A stand-in model: records who was asked and runs the real checks on what it answers."""
    asked = []

    def ask(who, role, brief, verify):
        asked.append(who)
        cid, part = who.split("/")
        case = next(c for c in CASES if c[0] == cid)
        if role == "worker":
            here = first_verdict == "here" or part == found
            out = {"verdict": "here" if here else "not_here", "cause": case[4] if here else "none",
                   "evidence": [logs(case, part)[0]] if here else [], "note": "n"}
        elif role == "planner":
            out = {"workers": plan.pop(0) if plan and isinstance(plan[0], list) else plan, "reason": "r"}
        else:
            out = {"root_system": case[1], "cause": case[4], "evidence": [logs(case, case[1])[0]]}
        verify(out)
        return out

    return ask, asked


case = CASES[3]  # alert from gateway
ask, asked = fake("here", [])
answers, used = o.run_case(case, ask, lambda line: None)
check("a cause found by the routed worker starts no orchestrator",
      used == ["gateway"] and "c4/planner" not in asked)

ask, asked = fake("not_here", ["orders", "database"])
lines = []
answers, used = o.run_case(case, ask, lines.append)
check("otherwise the work is split over the planned workers", used == ["gateway", "orders", "database"])
check("the split is written to the log", "c4 split: orchestrator -> worker[orders], worker[database]" in lines)

ask, asked = fake("not_here", ["orders", "database", "payments", "queue"])
answers, used = o.run_case(case, ask, lambda line: None)
started = [w for w in asked if w.split("/")[1] in SYSTEMS]
check("a plan over the limit starts no extra worker", len(used) <= o.MAX_WORKERS and started == ["c4/gateway"])

ask, asked = fake("not_here", [["orders"], ["database"]], found="database")
answers, used = o.run_case(case, ask, lambda line: None)
check("a second split happens while the cause is not found and there is room",
      used == ["gateway", "orders", "database"] and answers["route_then_orchestrate"][0] == "gateway")
ask, asked = fake("not_here", [["orders"], ["queue"], ["database"]])
answers, used = o.run_case(case, ask, lambda line: None)
check("splitting stops at the limit and admits the cause is unknown",
      len(used) == o.MAX_WORKERS and "c4/combine" not in asked
      and answers["route_then_orchestrate"] == ("unknown", "unknown"))

check("plan: too many workers", refused(o.check_plan(["gateway"], 2), {"workers": ["orders", "queue", "database"]}))
check("plan: same worker twice", refused(o.check_plan(["gateway"], 2), {"workers": ["orders", "orders"]}))
check("plan: already inspected", refused(o.check_plan(["gateway"], 2), {"workers": ["gateway"]}))
check("report: invented log line", refused(o.check_report("database", case),
      {"verdict": "here", "cause": "slow_query", "evidence": ["10:00 ERROR made up"], "note": ""}))
check("report: line from another service", refused(o.check_report("orders", case),
      {"verdict": "here", "cause": "slow_query", "evidence": [case[5]["database"][0]], "note": ""}))
check("diagnosis: a service nobody inspected", refused(o.check_diagnosis(case, ["gateway"]),
      {"root_system": "database", "cause": "slow_query", "evidence": case[5]["database"]}))
check("every case has a true cause written in its logs", all(c[5].get(c[3]) for c in CASES))

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
