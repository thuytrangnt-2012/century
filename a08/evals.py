"""One evaluation case per error type: reproduce it with a scripted model, check detection and handling.

python evals.py    no model, no browser
"""
import itertools, subprocess, sys
from types import SimpleNamespace as NS

from tracing import HERE, TracedAgent, Trace, classify

from agent import Limits  # noqa: E402

ids = itertools.count()
TESTS = ["test_login", "test_discount", "test_products", "test_stock"]
RIGHT = {"test_login": "locator_outdated", "test_discount": "app_bug", "test_products": "api_error",
         "test_stock": "network_timeout"}


def result(test, status="failed"):
    return {"test": test, "attempt": 1, "status": status, "error": "boom", "duration_ms": 1,
            "console": [], "network": [], "page": ""}


def reply(*calls, tokens=100):
    return NS(content=[NS(type="tool_use", id=f"t{next(ids)}", name=n, input=a) for n, a in calls],
              stop_reason="tool_use" if calls else "end_turn", usage=NS(input_tokens=tokens, output_tokens=0))


def verdict(test, cause=None):
    return ("submit_verdict", {"test": test, "cause": cause or RIGHT[test], "evidence": "e", "next_step": "n"})


ALL = [verdict(t) for t in TESTS]


def run(*turns, **limits):
    queue = list(turns)

    def model(messages, max_tokens, timeout):
        turn = queue.pop(0) if queue else reply()
        if isinstance(turn, Exception):
            raise turn
        return turn

    trace = Trace("eval", {"model": "scripted"})
    report = TracedAgent(trace, model, result, Limits(**limits), log=lambda line: None).run([result(t) for t in TESTS])
    return report, {c for c, _ in classify(trace.events)}, trace.events


def case_tool_rejected():
    report, found, _ = run(reply(("retry_test", {"test": "test_nope"})), reply(*ALL))
    return "tool_rejected" in found and report["stop_reason"] == "completed"  # the model can correct itself


def case_repeated_call():
    ask = reply(("get_test_source", {"test": "test_login"}))
    report, found, _ = run(ask, ask, ask, ask)
    return "repeated_call" in found and report["stop_reason"] == "no_progress"


def case_wrong_verdict():
    _, found, _ = run(reply(*ALL[1:], verdict("test_login", "flaky")))
    _, clean, _ = run(reply(*ALL))
    return "wrong_verdict" in found and "wrong_verdict" not in clean


def case_verdict_without_evidence():
    _, blind, _ = run(reply(*ALL))
    look = [("get_failure_details", {"test": t}) for t in TESTS]
    _, looked, _ = run(reply(*look), reply(*ALL))
    return "verdict_without_evidence" in blind and not looked


def case_model_timeout():
    report, found, _ = run(subprocess.TimeoutExpired("claude", 3))
    # nothing is invented; a01 reports a timeout as stop reason api_error
    return "model_timeout" in found and report["verdicts"] == {} and report["stop_reason"] == "api_error"


def case_api_error():
    report, found, _ = run(RuntimeError("503"))
    return "api_error" in found and report["stop_reason"] == "api_error"


def case_max_turns():
    report, found, events = run(reply(ALL[0]), reply(ALL[1]), reply(*ALL[2:]), max_turns=2)
    return ("stopped_max_turns" in found and sum(e["kind"] == "model" for e in events) == 2
            and report["without_verdict"] == TESTS[2:])


def case_token_budget():
    report, found, events = run(reply(ALL[0], tokens=900), reply(*ALL[1:]), max_tokens=1000 - 500)
    return "stopped_token_budget" in found and sum(e["kind"] == "model" for e in events) == 1


def case_time_budget():
    report, found, events = run(reply(*ALL), max_seconds=0)
    return "stopped_time_budget" in found and not any(e["kind"] == "model" for e in events)


def case_budget_overrun():
    # the limit is only checked between calls, so one call can go past it; the next one must not happen
    report, found, events = run(reply(ALL[0], tokens=900), max_tokens=500)
    return "budget_overrun" in found and report["tokens"] == 900 and sum(e["kind"] == "model" for e in events) == 1


def case_gave_up():
    report, found, _ = run(reply(), reply())
    return "stopped_gave_up" in found


CASES = {"tool_rejected": case_tool_rejected, "repeated_call": case_repeated_call,
         "wrong_verdict": case_wrong_verdict, "verdict_without_evidence": case_verdict_without_evidence,
"model_timeout": case_model_timeout, "api_error": case_api_error,
         "stopped_max_turns": case_max_turns, "stopped_token_budget": case_token_budget,
         "stopped_time_budget": case_time_budget, "budget_overrun": case_budget_overrun,
         "stopped_gave_up": case_gave_up,
         # an agent that stops after an API error or a repeated call is covered by these
         "stopped_api_error": case_model_timeout, "stopped_no_progress": case_repeated_call}


def main():
    lines = []
    for category, case in CASES.items():
        ok = case()
        lines.append(f"  {'PASS' if ok else 'FAIL'}: {case.__name__} ({category})")
        print(lines[-1])
    _, _, events = run(reply(*ALL))
    needed = {"model": {"latency_ms", "input_tokens", "output_tokens", "stop_reason"},
              "tool": {"name", "latency_ms", "ok"}, "stop": {"reason", "tokens", "seconds"}}
    ok = all(e["trace_id"] and needed.get(e["kind"], set()) <= set(e) for e in events)
    lines.append(f"  {'PASS' if ok else 'FAIL'}: every event has a trace ID and its required fields")
    print(lines[-1])
    passed = sum("PASS" in line for line in lines)
    lines.append(f"RESULT: {passed}/{len(lines)} passed")
    print(lines[-1])
    (HERE / "evals.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.exit(0 if passed == len(lines) - 1 else 1)


if __name__ == "__main__":
    main()
