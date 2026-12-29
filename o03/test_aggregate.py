"""Offline: unsupported ideas do not survive, the revision loop stops, a failed worker is named."""
import sys
from pathlib import Path

import aggregate as a
from cases import CASES

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


FINDINGS = {
    "payments-1": {"service": "payments", "text": "deploy 7.4.0 finished", "log_line": "10:02 INFO deploy 7.4.0 finished"},
    "payments-2": {"service": "payments", "text": "NullPointerException in ChargeHandler",
                   "log_line": "10:03 ERROR NullPointerException in ChargeHandler.apply"},
}
good = [{"text": "Suspected cause: deploy 7.4.0 in payments.", "cites": ["payments-1", "payments-2"]}]


def failed(sentences):
    return [f["criterion"] for f in a.code_checks(sentences, FINDINGS)]


def grader(*unsupported):
    def grade(sentences, findings):
        return {"verdicts": [{"index": i, "supported": s["text"] not in unsupported, "why": "added"}
                             for i, s in enumerate(sentences)], "first_states_root_cause": True}
    return grade


check("a supported report passes the code checks", failed(good) == [])
check("a sentence without a source fails", "C1" in failed(good + [{"text": "All fine.", "cites": []}]))
check("an id that does not exist fails", "C1" in failed([{"text": "x", "cites": ["queue-1"]}]))
check("an invented number fails", "C2" in failed([{"text": "4000 users failed.", "cites": ["payments-2"]}]))
check("a service the findings never mention fails",
      "C2" in failed([{"text": "The database broke.", "cites": ["payments-2"]}]))
check("an ERROR finding left out fails", "C4" in failed([{"text": "deploy 7.4.0", "cites": ["payments-1"]}]))
check("too many sentences fails", "C5" in failed(good * 7))

extra = {"text": "It was rolled back.", "cites": ["payments-1"]}
writes = []


def fixing(findings, previous, failures):
    writes.append(failures)
    return good + [extra] if failures is None else good


result = a.refine(FINDINGS, fixing, grader(extra["text"]), lambda line: None)
check("a failed draft is revised with the reasons", result["status"] == "passed" and result["revisions"] == 1
      and writes[1][0]["criterion"] == "C3")

writes.clear()


def stubborn(findings, previous, failures):
    writes.append(failures)
    return good + [extra]


result = a.refine(FINDINGS, stubborn, grader(extra["text"]), lambda line: None)
check("revision stops at the limit", len(writes) == a.MAX_REVISIONS + 1)
check("what still fails is removed and the status says so",
      result["status"] == "partial" and result["final"] == good and result["unmet"] == ["C3"])

case = CASES[5]


def ask(who, role, brief, verify):
    system = who.split("/")[1]
    if system == "payments":
        raise RuntimeError("timeout")
    out = {"findings": []}
    verify(out)
    return out


header, findings, missing = a.gather(case, ask, lambda line: None)
check("a failed worker is named in the result", missing == ["payments"])


def invented(who, role, brief, verify):
    out = {"findings": [{"text": "disk full", "log_line": "10:00 ERROR made up"}]}
    verify(out)
    return out


header, findings, missing = a.gather(case, invented, lambda line: None)
check("a worker's invented log line never becomes a finding", findings == {} and len(missing) == 5)

import subprocess  # noqa: E402


def times_out(who, role, brief, verify):
    if who.endswith("/payments"):
        raise subprocess.TimeoutExpired("model", 1)
    out = {"findings": []}
    verify(out)
    return out


waits = []
header, findings, missing = a.gather(case, times_out, lambda line: None, sleep=waits.append)
check("a timed-out worker is caught, retried once and named", missing == ["payments"] and waits == [1])


def buggy(who, role, brief, verify):
    if who.endswith("/payments"):
        raise KeyError("findings")
    out = {"findings": []}
    verify(out)
    return out


waits = []
header, findings, missing = a.gather(case, buggy, lambda line: None, sleep=waits.append)
check("an unexpected error is caught and not retried", missing == ["payments"] and waits == [])

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
