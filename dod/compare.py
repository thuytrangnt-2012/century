"""W02 and the multi-agent item: quality and cost of the W02 workflow (two reviewers + judge) against one reviewer,
on the same six labelled changes, same model. One trial each."""
import json
import sys
import time
from pathlib import Path

from call import ask

sys.path.insert(0, str(Path(__file__).parent.parent / "w02"))
import workflow  # noqa: E402
from cases import CASES  # noqa: E402

SINGLE = ("You review a code change for correctness, test coverage and security. severity: high = wrong result, crash, "
          "or an attacker can read or change data; medium = an important case has no test, or weakens a protection; "
          "low = minor. " + workflow.COMMON)


def verdict_of(findings):
    levels = {f["severity"] for f in findings}
    return "block" if "high" in levels else "changes_requested" if "medium" in levels else "approve"


def found(code, lines, must):
    text = code.splitlines()
    return sum(any(0 < n <= len(text) and m in text[n - 1] for n in lines) for m in must)


def main():
    rows = []
    for cid, title, must, verdicts, code in CASES:
        for arm in ("single", "workflow"):
            metas = []

            def call(name, system, prompt, schema, timeout, arm=arm):
                answer, meta = ask(system, prompt, schema, f"compare-{arm}",
                                   effort="medium" if name == "judge" else "low", timeout=timeout)
                metas.append(meta)
                return answer, meta["output_tokens"]

            began = time.time()
            if arm == "single":
                numbered = "\n".join(f"{i}: {x}" for i, x in enumerate(code.splitlines(), 1))
                answer, _ = call("single", SINGLE, numbered, workflow.FINDINGS_SCHEMA, 180)
                grounded = [(f, workflow.ground(code.splitlines(), f)) for f in answer["findings"]]
                grounded = [(f, n) for f, n in grounded if n]
                verdict, lines = verdict_of([f for f, _ in grounded]), [n for _, n in grounded]
                count = len(grounded)
            else:
                result = workflow.review(cid, code, call, log=lambda _: None)
                confirmed = [d for d in result["defects"] if d["status"] == "confirmed"]
                verdict = result["verdict"]
                lines = [m["line"] for d in confirmed for m in d["members"]]
                count = len(confirmed)
            rows.append({"case": cid, "arm": arm, "verdict": verdict, "verdict_ok": verdict in verdicts,
                         "planted": len(must), "found": found(code, lines, must), "findings": count,
                         "calls": len(metas), "tokens": sum(m["input_tokens"] + m["output_tokens"] for m in metas),
                         "cost_usd": round(sum(m["cost_usd"] for m in metas), 5),
                         "seconds": round(time.time() - began, 1)})
            print(rows[-1], flush=True)
    summary = {}
    for arm in ("single", "workflow"):
        part = [r for r in rows if r["arm"] == arm]
        summary[arm] = {k: round(sum(r[k] for r in part), 4) for k in
                        ("verdict_ok", "found", "planted", "findings", "calls", "tokens", "cost_usd", "seconds")}
    Path(__file__).with_name("compare.json").write_text(
        json.dumps({"rows": rows, "summary": summary}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
