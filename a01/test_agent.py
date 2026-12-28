"""Offline tests of the loop: a scripted stand-in replaces the model, Playwright runs for real.

These prove the limits and stop reasons. They say nothing about how good the model's judgement is.
"""
import itertools, json, sys
from types import SimpleNamespace as NS

from playwright.sync_api import sync_playwright

import suite
from agent import SYSTEM, TOOLS, Agent, Limits
from cli_backend import cli_model

checks, lines, ids = [], [], itertools.count()


def log(line):
    print(line)
    lines.append(line)


def check(name, ok):
    checks.append(ok)
    log(f"  {'PASS' if ok else 'FAIL'}: {name}")


def reply(*calls, stop="tool_use", tokens=1000):
    content = [NS(type="tool_use", id=f"t{next(ids)}", name=n, input=a) for n, a in calls]
    return NS(content=content, stop_reason=stop, usage=NS(input_tokens=tokens, output_tokens=0))


def scripted(*replies):
    """Return the replies in order, then repeat the last one. Keeps what the loop sent back."""
    queue, seen = list(replies), []

    def model(messages, max_tokens, timeout):
        seen.append(messages[-1]["content"])
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return item

    model.seen = seen
    return model


def verdict(test, cause):
    return ("submit_verdict", {"test": test, "cause": cause, "evidence": "scripted", "next_step": "scripted"})


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def fresh(model, clock=None, **limits):
            suite.ATTEMPTS.clear()
            first = [suite.run_test(browser, n) for n in suite.TESTS]
            extra = {"clock": clock} if clock else {}
            agent = Agent(model, lambda n: suite.run_test(browser, n), Limits(**limits), log, **extra)
            return agent, first

        def case(title, model, **options):
            log(f"== {title}")
            agent, first = fresh(model, **options)
            return agent.run(first), agent, first

        report, agent, first = case("observed results", scripted(
            reply(("retry_test", {"test": "test_stock"}), ("retry_test", {"test": "test_login"})),
            reply(verdict("test_stock", "flaky"), verdict("test_login", "locator_outdated"),
                  verdict("test_discount", "app_bug"), verdict("test_products", "api_error"))))
        check("first run: 4 tests fail, 1 passes", [r["status"] for r in first].count("failed") == 4)
        check("retry shows test_stock passes the second time", agent.results["test_stock"]["status"] == "passed")
        check("retry shows test_login still fails", agent.results["test_login"]["status"] == "failed")
        check("stops with completed", report["stop_reason"] == "completed" and not report["without_verdict"])

        loop = [reply(("get_failure_details", {"test": t})) for t in ("test_login", "test_discount", "test_products")]
        report, *_ = case("turn limit", scripted(*loop), max_turns=2)
        check("stops with max_turns after exactly 2 calls", report["stop_reason"] == "max_turns" and report["turns"] == 2)
        check("unfinished tests are listed", len(report["without_verdict"]) == 4)

        report, *_ = case("token budget", scripted(reply(("get_test_source", {"test": "test_login"}), tokens=600)),
                          max_tokens=1000)
        check("stops with token_budget", report["stop_reason"] == "token_budget" and report["turns"] == 2)

        ticks = itertools.count(0, 40)
        report, *_ = case("time budget (fake clock)", scripted(reply(("get_test_source", {"test": "test_login"}))),
                          clock=lambda: next(ticks), max_seconds=100)
        check("stops with time_budget", report["stop_reason"] == "time_budget")

        report, *_ = case("same call repeated", scripted(reply(("get_test_source", {"test": "test_login"}))))
        check("stops with no_progress", report["stop_reason"] == "no_progress")

        for title, item, expected in (("cut-off reply", reply(stop="max_tokens"), "max_tokens"),
                                      ("refusal", reply(stop="refusal"), "refusal"),
                                      ("unknown stop reason", reply(stop="something_new"), "unexpected_stop_reason"),
                                      ("API failure", ConnectionError("network down"), "api_error"),
                                      ("ends without verdicts", reply(stop="end_turn"), "gave_up")):
            report, *_ = case(title, scripted(item))
            check(f"stops with {expected}", report["stop_reason"] == expected)

        model = scripted(reply(("delete_test", {"test": "test_login"}), ("retry_test", {"test": "nope"}),
                               verdict("test_login", "because")), reply(stop="refusal"))
        case("bad tool calls", model)
        check("each bad call returns is_error to the model",
              len(model.seen[1]) == 3 and all(a["is_error"] for a in model.seen[1]))

        model = scripted(reply(("retry_test", {"test": "test_login"})), reply(("retry_test", {"test": "test_login"})),
                         reply(("retry_test", {"test": "test_login"})), reply(stop="refusal"))
        _, agent, _ = case("retry limit", model)
        check("third retry is rejected", agent.retries["test_login"] == 2 and model.seen[3][0]["is_error"])
        def fake_cli(*outputs):
            queue, commands = list(outputs), []

            def run(command, **kwargs):
                commands.append((command, kwargs))
                return NS(stdout=json.dumps(queue.pop(0)), stderr="", returncode=0)

            return cli_model(SYSTEM, TOOLS, run=run, exe="cli"), commands

        def ok(calls, usage={"input_tokens": 100, "output_tokens": 20}):
            return {"subtype": "success", "is_error": False, "stop_reason": "end_turn", "usage": usage,
                    "structured_output": {"calls": calls}}

        verdicts = [{"name": "submit_verdict", "input": dict(verdict(t, "unknown")[1])}
                    for t in ("test_login", "test_discount", "test_products", "test_stock")]
        model, commands = fake_cli(ok(verdicts))
        report, *_ = case("subscription backend (fake CLI output)", model)
        command, kwargs = commands[0]
        check("CLI backend completes and counts tokens", report["stop_reason"] == "completed" and report["tokens"] == 120)
        check("CLI is called with its tools off and no API key",
              command[command.index("--tools") + 1] == "" and "ANTHROPIC_API_KEY" not in kwargs["env"])
        report, *_ = case("CLI not logged in", fake_cli({"subtype": "success", "is_error": True, "result": "login"})[0])
        check("CLI error stops with api_error", report["stop_reason"] == "api_error")
        report, *_ = case("CLI without usage", fake_cli(ok([], usage={}))[0])
        check("missing usage is an error, not zero tokens", report["stop_reason"] == "api_error")
        browser.close()

    log(f"RESULT: {sum(checks)}/{len(checks)} passed")
    with open("test_run.log", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    sys.exit(0 if all(checks) else 1)


main()
