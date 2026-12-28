"""Run the QA agent several times with tracing, then build the failure table.

python run.py          live runs (subscription CLI), then the report
python run.py report   rebuild runs.md and failures.md from the saved traces
"""
import shutil, sys
from pathlib import Path

from tracing import HERE, TracedAgent, Trace, classify, load

from agent import SYSTEM, TOOLS, Limits  # noqa: E402  (a01 is on the path after tracing)
from cli_backend import cli_model  # noqa: E402
import suite  # noqa: E402

SONNET, HAIKU = "claude-sonnet-5-6", "claude-haiku-5-5"
# the last three have limits set too low on purpose, to see how the agent fails
RUNS = [("normal-1", SONNET, {}), ("normal-2", SONNET, {}), ("small-model", HAIKU, {}),
        ("few-turns", SONNET, {"max_turns": 2}), ("few-tokens", SONNET, {"max_tokens": 3000}),
        ("short-time", SONNET, {"max_seconds": 3})]


def live():
    from playwright.sync_api import sync_playwright

    for old in HERE.glob("trace-*.jsonl"):
        old.unlink()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for label, model, limits in RUNS:
            suite.ATTEMPTS.clear()  # test_stock fails only on its first attempt of a run
            limits = Limits(**limits)
            trace = Trace(label, {"model": model, "max_turns": limits.max_turns, "max_tokens": limits.max_tokens,
                                  "max_seconds": limits.max_seconds})
            print(f"== {label} trace_id={trace.id} model={model}")
            first = [suite.run_test(browser, name) for name in suite.TESTS]
            exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")  # not always on PATH
            agent = TracedAgent(trace, cli_model(SYSTEM, TOOLS, model, exe=exe),
                                lambda n: suite.run_test(browser, n), limits)
            try:
                agent.run(first)
            finally:
                trace.save()
        browser.close()


def report():
    from evals import CASES

    runs = ["| trace ID | lần chạy | model | số lượt | tool | token | độ trễ model (giây) | lý do dừng |",
            "|---|---|---|---|---|---|---|---|"]
    failures = {}
    order = [label for label, _, _ in RUNS]
    for path in sorted(HERE.glob("trace-*.jsonl"), key=lambda p: order.index(load(p)[0]["label"])):
        events = load(path)
        start, stop = events[0], events[-1]
        models = [e for e in events if e["kind"] == "model"]
        tools = [e for e in events if e["kind"] == "tool"]
        runs.append(f"| [{start['trace_id']}]({path.name}) | {start['label']} | {start['model']} | {stop['turns']} "
                    f"| {len(tools)} | {stop['tokens']} | {sum(e['latency_ms'] for e in models) / 1000:.1f} "
                    f"| {stop['reason']} |")
        for category, what in classify(events):
            failures.setdefault(category, []).append((start["trace_id"], what))
    table = ["| loại lỗi | số lần | trace | ví dụ | ca đánh giá |", "|---|---|---|---|---|"]
    for category, items in sorted(failures.items()):
        ids = ", ".join(dict.fromkeys(i for i, _ in items))
        case = CASES[category].__name__ if category in CASES else "THIẾU"
        table.append(f"| {category} | {len(items)} | {ids} | {items[0][1].replace('|', '/')} | `{case}` |")
    missing = sorted(set(failures) - set(CASES))
    (HERE / "runs.md").write_text("# Các lần chạy\n\n" + "\n".join(runs) + "\n", encoding="utf-8")
    (HERE / "failures.md").write_text("# Phân loại lỗi\n\n" + "\n".join(table) + "\n", encoding="utf-8")
    print("\n".join(runs))
    print("\n".join(table))
    print(f"error types found: {len(failures)} | without an eval case: {missing or 'none'}")


if __name__ == "__main__":
    if sys.argv[1:] != ["report"]:
        live()
    report()
