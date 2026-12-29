"""What a worker catches, shown case by case.

python worker_faults.py           no model needed: scripted workers, real handling code
python worker_faults.py --live    also one real run of incident c6 with two workers made to time out
"""
import subprocess, sys
from pathlib import Path

import aggregate as a
from cases import CASES, logs

out = []


def say(line=""):
    print(line, flush=True)
    out.append(line)


case = CASES[5]  # c6
good_line = logs(case, "payments")[-1]


def finding(text, line):
    return {"text": text, "log_line": line}


def scripted(*replies):
    """The payments worker answers with these in turn; every other worker finds nothing."""
    queue = list(replies)

    def ask(who, role, brief, check):
        if not who.endswith("/payments"):
            return {"findings": []}
        while queue:
            reply = queue.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            answer = {"findings": reply}
            try:
                check(answer)
                return answer
            except ValueError:
                continue
        raise RuntimeError("nothing acceptable")

    return ask


good = [finding("payments logged a line", good_line)]
timeout = subprocess.TimeoutExpired("model", 240)
SCENARIOS = [
    ("timeout once, then fine", [timeout, good]),
    ("timeout every time", [timeout, subprocess.TimeoutExpired("model", 240)]),
    ("model service error, then fine", [RuntimeError("overloaded"), good]),
    ("unexpected bug in the reply", [KeyError("findings")]),
    ("invented log line, then corrected", [[finding("disk is full", "10:00 ERROR made up")], good]),
    ("invented number, then corrected", [[finding("9999 users failed", good_line)], good]),
    ("too many findings, then corrected", [good * 4, good]),
]

say("=== scripted worker faults (payments worker; the other four answer normally) ===")
for title, replies in SCENARIOS:
    say(f"\n[{title}]")
    _, findings, missing = a.gather(case, scripted(*replies), say, sleep=lambda s: None)
    say(f"  -> kept {len(findings)} finding(s), missing: {missing or 'none'}")

if "--live" in sys.argv:
    say("\n=== live run of c6: payments times out once, queue times out every time (injected) ===")
    usage, calls = [], {}
    real = a.live_ask(usage)

    def faulty(who, role, brief, check):
        calls[who] = calls.get(who, 0) + 1
        if who.endswith("/queue") or (who.endswith("/payments") and calls[who] == 1):
            raise subprocess.TimeoutExpired("model", 240)
        return real(who, role, brief, check)

    header, findings, missing = a.gather(case, faulty, say)
    write, grade = a.writers("c6", header, faulty)
    result = a.refine(findings, write, grade, say)
    say(f"RESULT status={result['status']} revisions={result['revisions']} missing={missing}")
    say(a.text_of(result["final"]))
    say(f"Not covered: no report from {', '.join(missing) or 'none'}")

Path(__file__).with_name("faults.log").write_text("\n".join(out) + "\n", encoding="utf-8")
