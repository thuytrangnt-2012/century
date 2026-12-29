"""An agent refunds double charges while the tools fail, under a budget.

python agent.py    live run of three scenarios (subscription CLI)
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from policy import Budget, Executor  # noqa: E402
from service import OVERCHARGE, Shop  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
ORDERS = ["O1", "O2", "O3", "O4"]
TASK = (f"Customers were charged twice on orders {', '.join(ORDERS)}. For each order: look it up, refund exactly the "
        "overcharged amount, then notify the customer. Retries are handled for you; do not repeat a call that "
        "failed. You may ask for several calls at once. When nothing is left to do, return no calls.")
SYSTEM = "You are a careful support agent."


def tool(name, props):
    return {"name": name, "description": name, "input_schema": {
        "type": "object", "properties": props, "required": list(props), "additionalProperties": False}}


ORDER = {"order_id": {"type": "string"}}
TOOLS = [tool("get_order", ORDER), tool("refund", {**ORDER, "amount": {"type": "integer"}}), tool("notify", ORDER)]

SCENARIOS = {
    "recover": ({"get_order:O1": ["503", "503"], "refund:O2": ["lost"], "notify:O4": ["429"]}, 30),
    "outage": ({"refund:*": ["503"] * 30}, 30),
    "tight_budget": ({"get_order:O1": ["503"]}, 6),
}


def ask_model(model, messages, budget, log, sleep, tries=3):
    """The model is a dependency too: the same bounded retry applies to it."""
    for attempt in range(1, tries + 1):
        try:
            reply = model(messages, 4000, 180)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            text = str(error).lower()
            if any(word in text for word in ("login", "authentic", "not found", "permission")):
                log(f"model: PERMANENT error, no retry: {type(error).__name__}")
                return None
            log(f"model attempt {attempt}/{tries}: TRANSIENT {type(error).__name__}")
            if attempt < tries:
                sleep(2 ** (attempt - 1))
            continue
        u = reply.usage
        budget.tokens += u.input_tokens + u.output_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens
        return reply
    return None


def report(shop, executor, stopped):
    """Built from what really happened, never from what the model says."""
    refunded, emailed = [o for o, _ in shop.refunds], shop.emails
    orders = {}
    for o in ORDERS:
        failed = [f"{k.split(':')[0]}: {v}" for k, v in executor.permanent.items() if k.endswith(f":{o}")]
        failed += [f"{k.split(':')[0]}: {v}" for k, v in executor.unconfirmed.items() if k.endswith(f":{o}")]
        state = "done" if o in refunded and o in emailed else "cannot_be_done" if o not in OVERCHARGE else "pending"
        step = "nothing" if state != "pending" else "notify the customer" if o in refunded else "refund, then notify"
        orders[o] = {"state": state, "refunded": refunded.count(o), "notified": emailed.count(o), "errors": failed,
                     "still_to_do": step}
    pending = [o for o, r in orders.items() if r["state"] == "pending"]
    if stopped:
        status = stopped
    elif pending:
        status = "incomplete"
    elif any(r["state"] == "cannot_be_done" for r in orders.values()):
        status = "done_with_failures"
    else:
        status = "done"
    return {"status": status, "pending": pending, "orders": orders, "tool_calls": executor.budget.calls,
            "tokens": executor.budget.tokens}


def run(model, shop, budget, log, max_turns=8, **retry):
    executor = Executor(shop, budget, log, **retry)
    messages = [{"role": "user", "content": TASK}]
    stopped = None
    for _ in range(max_turns):
        reason = budget.exhausted()
        if reason:
            stopped = "budget_exhausted"
            log(f"stop: budget exhausted: {reason}")
            break
        reply = ask_model(model, messages, budget, log, executor.sleep)
        if reply is None:
            stopped = "model_unavailable"
            break
        calls = [c for c in reply.content if c.type == "tool_use"]
        if not calls:
            break
        messages.append({"role": "assistant", "content": reply.content})
        results = []
        for call in calls:
            result = executor.call(call.name, call.input)
            if result.get("kind") == "budget":
                stopped = "budget_exhausted"
            results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(result),
                            "is_error": not result["ok"]})
        messages.append({"role": "user", "content": results})
        if stopped:
            break
    else:
        stopped = "turn_limit"
    return report(shop, executor, stopped)


def main():
    from cli_backend import cli_model
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    lines, reports = [], {}

    def log(line):
        print(line, flush=True)
        lines.append(line)

    log(f"model={MODEL}")
    for name, (faults, max_calls) in SCENARIOS.items():
        log(f"\n=== {name} (max {max_calls} tool calls) ===")
        shop, budget = Shop(faults), Budget(max_calls, 200_000, 420)
        reports[name] = run(cli_model(SYSTEM, TOOLS, MODEL, exe=exe), shop, budget, log)
        r = reports[name]
        log(f"RESULT status={r['status']} pending={r['pending']} refunds={shop.refunds} "
            f"tool_calls={r['tool_calls']} tokens={r['tokens']}")
    (HERE / "run.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "results.json").write_text(json.dumps(reports, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
