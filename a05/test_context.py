"""Offline: a scripted model that records exactly what it was shown."""
import itertools, shutil, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS

import context
from cli_backend import transcript

checks, output, ids = [], [], itertools.count()


def say(line):
    print(line)
    output.append(line)


def check(name, ok):
    checks.append(bool(ok))
    say(f"  {'PASS' if ok else 'FAIL'}: {name}")


def agent(seen):
    """Loads the evidence if it cannot see it, then gives the accepted cause."""
    def model(messages, max_tokens, timeout):
        text = transcript(messages)
        seen.append(text)
        current = text.rsplit("Now triage ", 1)[1].split(".")[0]
        task = next(t for t in context.TASKS if t["test"] == current)
        if f"/static/{current}/" not in text:
            name, args = "get_failure_details", {"test": current}
        else:
            name, args = "submit_verdict", {"test": current, "cause": task["accept"][0], "evidence": "e",
                                            "next_step": "n"}
        return NS(content=[NS(type="tool_use", id=f"t{next(ids)}", name=name, input=args)], stop_reason="tool_use",
                  usage=NS(input_tokens=len(text) // 4, output_tokens=1))

    return model


def evidence_of(text):
    return [t["test"] for t in context.TASKS if f"/static/{t['test']}/" in text]


tmp = Path(tempfile.mkdtemp())
file = tmp / "decisions.jsonl"
names = [t["test"] for t in context.TASKS]
runs = {}
for variant in "ABC":
    seen = []
    decisions, finished = context.run(variant, agent(seen), file, log=lambda line: None)
    runs[variant] = (seen, decisions, finished)

say("== what each variant shows the model")
check("8 tasks", len(names) == 8)
check("all variants reach the same 8 correct verdicts",
      all(f and sum(d["correct"] for d in ds.values()) == 8 for _, ds, f in runs.values()))
check("A: all evidence is there from the first call", evidence_of(runs["A"][0][0]) == names)
check("B: nothing is loaded before it is asked for", evidence_of(runs["B"][0][0]) == [])
check("B: old tool results pile up", len(evidence_of(runs["B"][0][-1])) == 8)
check("C: never more than the current test's evidence", max(len(evidence_of(t)) for t in runs["C"][0]) == 1)
check("C: the last call still knows the earlier decisions", all(f"{n}: " in runs["C"][0][-1] for n in names[:-1]))
largest = {v: max(map(len, runs[v][0])) for v in "ABC"}
say(f"  largest context in chars: {largest}")
total = {v: sum(map(len, runs[v][0])) for v in "ABC"}
say(f"  total chars sent: {total}")
check("total sent: C is far below A and B", total["C"] * 3 < min(total["A"], total["B"]))
check("on demand alone does not pay: B sends more than A (one extra call per test)", total["B"] > total["A"])
check("largest call: only C stays small (B ends as large as A)",
      largest["C"] * 5 < min(largest["A"], largest["B"]))

say("== decisions live in the file")
file.unlink()
seen = []
_, finished = context.run("C", agent(seen), file, stop_after=3, log=lambda line: None)
check("stopped after 3 with 3 lines in the file", not finished and len(context.read_decisions(file)) == 3)
seen = []
decisions, finished = context.run("C", agent(seen), file, log=say)
check("a new process continues at test 4", finished and f"Now triage {names[3]}." in seen[0])
check("and reads the 3 earlier decisions from the file", all(f"{n}: " in seen[0] for n in names[:3]))


def wrong_target(messages, max_tokens, timeout):
    args = {"test": names[1], "cause": "flaky", "evidence": "e", "next_step": "n"}
    return NS(content=[NS(type="tool_use", id=f"t{next(ids)}", name="submit_verdict", input=args)],
              stop_reason="tool_use", usage=NS(input_tokens=1, output_tokens=1))


file.unlink()
context.run("C", wrong_target, file, stop_after=1, log=lambda line: None)
check("a verdict for another test is not written", context.read_decisions(file) == {})

shutil.rmtree(tmp, ignore_errors=True)
say(f"RESULT: {sum(checks)}/{len(checks)} passed")
Path(__file__).with_name("test_run.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
