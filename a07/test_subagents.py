"""Offline: scripted agents. Checks separation of contexts, narrow tools, output checks and what may run together."""
import itertools, json, sys, threading
from pathlib import Path
from types import SimpleNamespace as NS

import subagents
from cli_backend import transcript
from logs import CASES, lines_of

checks, output, ids = [], [], itertools.count()
TESTS = list(CASES)


def say(line):
    print(line)
    output.append(line)


def check(name, ok):
    checks.append(bool(ok))
    say(f"  {'PASS' if ok else 'FAIL'}: {name}")


def reply(*calls):
    return NS(content=[NS(type="tool_use", id=f"t{next(ids)}", name=n, input=a) for n, a in calls])


def result(test, cause=None):
    lines = lines_of(test)
    number = next(i for i, l in enumerate(lines, 1) if l == CASES[test][1][0])
    return ("submit_result", {"cause": cause or CASES[test][0], "line": number, "quote": lines[number - 1],
                              "explanation": "e", "confidence": "high"})


def test_of(messages):
    return messages[0]["content"].split()[1]


REPORT = ("submit_report", {"groups": [{"root_cause": "db pool", "tests": ["test_checkout", "test_orders"]},
                                       {"root_cause": "locator", "tests": ["test_login"]},
                                       {"root_cause": "cart", "tests": ["test_total"]}], "first_action": "db"})


def delegate(agent, task):
    return ("delegate", {"agent": agent, "task": task})


seen = {"main": [], "log_reader": [], "reporter": []}
together = threading.Barrier(4, timeout=5)  # passes only if four readers are running at the same moment
order = []


def reader(messages, max_tokens, timeout):
    seen["log_reader"].append(transcript(messages))
    if len(messages) == 1:
        together.wait()
        return reply(("search_log", {"text": "ERROR"}))
    order.append("reader done")
    return reply(result(test_of(messages)))


def reporter(messages, max_tokens, timeout):
    seen["reporter"].append(transcript(messages))
    order.append("reporter start")
    return reply(REPORT)


def scripted(*turns):
    queue = list(turns)

    def model(messages, max_tokens, timeout):
        seen["main"].append(transcript(messages))
        return queue.pop(0) if queue else reply()

    return model


say("== delegation")
everything_at_once = reply(*[delegate("log_reader", t) for t in TESTS], delegate("reporter", "all"))
run = subagents.Run({"main": scripted(everything_at_once, reply(("finish", {"summary": "done"}))),
                     "log_reader": reader, "reporter": reporter}, log=say)
summary = run.main()
check("finished with four results", summary == "done" and sorted(run.results) == sorted(TESTS))
check("the four readers ran at the same time", not together.broken)
check("reporter started only after all four were done", order.index("reporter start") == 4)
check("main never saw a log line", not any("/static/chunk-" in t for t in seen["main"]))
check("reporter never saw a log", not any("/static/chunk-" in t for t in seen["reporter"]))
check("a reader only knows its own test",
      all(sum(name in t for name in TESTS) == 1 for t in seen["log_reader"]))
check("each tool list is narrow", all(len(spec["tools"]) <= 3 for spec in subagents.AGENTS.values()))

say("== limits on each agent")


def one_reader(*turns):
    queue = list(turns)
    run = subagents.Run({"log_reader": lambda *a: queue.pop(0) if queue else reply()}, log=lambda line: None)
    try:
        return run, run.log_reader("test_total")
    except RuntimeError as error:
        return run, str(error)


_, out = one_reader(reply(delegate("log_reader", "test_login")), reply(result("test_total")))
check("a reader cannot delegate", out["cause"] == "app_bug")
bad = ("submit_result", {**result("test_total")[1], "quote": "made up"})
_, out = one_reader(reply(bad))
check("an invented quote is not accepted", "did not finish" in out)
_, out = one_reader(reply(("submit_result", {**result("test_total")[1], "cause": "gremlins"})))
check("a cause outside the output format is not accepted", "did not finish" in out)

say("== dependencies and failures")
run = subagents.Run({"main": None, "log_reader": None, "reporter": None}, log=lambda line: None)
[(text, failed)] = run.delegate_batch(reply(delegate("reporter", "all")).content)
check("reporter is refused while results are missing", failed and "missing" in text)


def flaky(messages, max_tokens, timeout):
    if test_of(messages) == "test_login":
        raise RuntimeError("model down")
    return reply(result(test_of(messages)))


run = subagents.Run({"log_reader": flaky}, log=lambda line: None)
answers = run.delegate_batch(reply(*[delegate("log_reader", t) for t in TESTS]).content)
check("one failing reader leaves the other three", len(run.results) == 3 and [f for _, f in answers].count(True) == 1)
run = subagents.Run({"log_reader": flaky}, log=lambda line: None)
answers = run.delegate_batch(reply(delegate("log_reader", "test_total"), delegate("log_reader", "test_total")).content)
check("the same job is not run twice", [f for _, f in answers] == [False, True])

say(f"RESULT: {sum(checks)}/{len(checks)} passed")
Path(__file__).with_name("test_run.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
