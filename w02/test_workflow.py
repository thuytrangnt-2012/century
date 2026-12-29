"""Offline checks: a scripted fake model, no network. Writes checks.log."""
import subprocess
import time
from pathlib import Path

import workflow as w

passed = total = 0
out_lines = []


def say(text):
    print(text, flush=True)
    out_lines.append(text)


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    say(("PASS " if ok else "FAIL ") + name)


CODE = "def get(db, uid):\n    return db.query('SELECT ' + uid)\n    total = 0\n"


def finding(quote, severity="high", line=2):
    return {"line": line, "quote": quote, "severity": severity, "problem": f"p-{quote}-{severity}",
            "trigger": "t", "fix": "f"}


def grade(i, correct=2, trigger=2, fix=2, duplicate_of=""):
    return {"id": i, "correct": correct, "trigger": trigger, "fix": fix, "duplicate_of": duplicate_of, "reason": "r"}


def fake(tests=(), security=(), grades=(), sleep=None, fail=None):
    """sleep / fail: {call name: seconds / exception}."""
    seen = {}

    def call(name, system, prompt, schema, timeout):
        seen[name] = {"timeout": timeout, "prompt": prompt, "start": time.monotonic()}
        time.sleep((sleep or {}).get(name, 0))
        if name in (fail or {}):
            raise fail[name]
        if name == "judge":
            return {"grades": list(grades)}, 1
        return {"findings": list(tests if name == "tests" else security)}, 1

    call.seen = seen
    return call


def run(call, **timeouts):
    began = time.monotonic()
    r = w.review("T", CODE, call, {"tests": 5, "security": 5, "judge": 5} | timeouts, log=say)
    return r, time.monotonic() - began


say("== the two branches really run at the same time")
call = fake(sleep={"tests": 0.6, "security": 0.6})
r, took = run(call)
check("both done in about one branch time, not two", took < 1.0)
check("they started together", abs(call.seen["tests"]["start"] - call.seen["security"]["start"]) < 0.2)

say("== each branch has its own timeout")
call = fake(sleep={"tests": 0.6, "security": 3})
r, took = run(call, tests=2, security=0.3)
check("slow security branch is cut off at its own deadline", r["branches"]["security"]["status"] == "timeout")
check("the tests branch, slower than that deadline but within its own, still counts",
      r["branches"]["tests"]["status"] == "ok")
check("the review did not wait for the stuck branch", took < 1.5)
check("missing branch gives incomplete, never approve", r["verdict"] == "incomplete")
check("the timeout is passed down so the CLI process gets killed", call.seen["security"]["timeout"] == 0.3)

say("== a branch that raises does not take the other one down")
call = fake(tests=[finding("total = 0", "medium", 3)], grades=[grade("F1")], fail={"security": RuntimeError("boom")})
r, _ = run(call)
check("tests findings survive", len(r["defects"]) == 1)
check("still incomplete although the surviving finding is only medium", r["verdict"] == "incomplete")
call = fake(fail={"security": subprocess.TimeoutExpired("cli", 1)})
r, _ = run(call)
check("a killed CLI process is reported as timeout", r["branches"]["security"]["status"] == "timeout")

say("== merge: a quote that is not in the code is dropped before grading")
call = fake(tests=[finding("os.system(uid)")], security=[finding("'SELECT ' + uid")], grades=[grade("F1")])
r, _ = run(call)
check("fabricated finding listed as dropped", len(r["dropped"]) == 1 and r["dropped"][0]["source"] == "tests")
check("the judge never sees it", "os.system" not in call.seen["judge"]["prompt"].split("FINDINGS")[1])
check("the real one blocks", r["verdict"] == "block")

say("== merge: the same defect from both branches is joined, severity disagreement recorded")
call = fake(tests=[finding("db.query", "medium")], security=[finding("'SELECT ' + uid", "high")],
            grades=[grade("F1"), grade("F2", duplicate_of="F1")])
r, _ = run(call)
d = r["defects"]
check("one defect with two sources", len(d) == 1 and d[0]["sources"] == ["security", "tests"])
check("higher severity kept and conflict flagged", d[0]["severity"] == "high" and d[0]["severity_conflict"])
call = fake(tests=[finding("db.query", "medium")], security=[finding("'SELECT ' + uid", "high")],
            grades=[grade("F1", duplicate_of="F2"), grade("F2", duplicate_of="F1")])
r, _ = run(call)
check("two findings pointing at each other still join into one", len(r["defects"]) == 1)
call = fake(tests=[finding("db.query", "medium")], security=[finding("'SELECT ' + uid", "high")],
            grades=[grade("F1", correct=0, duplicate_of="F2"), grade("F2")])  # F1 = security, the high one
r, _ = run(call)
check("a wrong report cannot raise the severity of a confirmed one", r["verdict"] == "changes_requested")

say("== merge: the judge can overrule a branch")
r, _ = run(fake(security=[finding("db.query")], grades=[grade("F1", correct=0)]))
check("rejected finding does not block", r["verdict"] == "approve")
r, _ = run(fake(security=[finding("db.query")], grades=[grade("F1", correct=1)]))
check("unproven high goes to a human", r["verdict"] == "needs_human")
r, _ = run(fake(security=[finding("db.query")], grades=[grade("F1", trigger=0)]))
check("no reproducing input means not confirmed", r["verdict"] == "needs_human")

say("== merge: missing grades or a stuck judge never approve")
r, _ = run(fake(tests=[finding("total = 0", "low", 3)], grades=[]))
check("judge skipping an id gives incomplete", r["verdict"] == "incomplete")
r, _ = run(fake(tests=[finding("total = 0", "low", 3)], grades=[grade("F1")], sleep={"judge": 3}), judge=0.3)
check("judge timeout gives incomplete", r["judge_status"] == "timeout" and r["verdict"] == "incomplete")

say(f"{passed}/{total} passed")
Path(__file__).with_name("checks.log").write_text("\n".join(out_lines) + "\n", encoding="utf-8")
raise SystemExit(passed != total)
