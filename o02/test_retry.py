"""Offline, with a fake clock: what is retried, how long it waits, and that nothing happens twice."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import agent
from policy import Budget, Executor
from service import Shop

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def make(faults=None, calls=30, seconds=100, use_keys=True):
    clock, shop, log = Clock(), Shop(faults, use_keys), []
    budget = Budget(calls, 1000, seconds, clock)
    return Executor(shop, budget, log.append, base=1.0, sleep=clock.sleep, rand=lambda: 0.0), shop, log


ex, shop, _ = make({"get_order:O1": ["503", "503"]})
check("a transient error is retried until it works", ex.call("get_order", {"order_id": "O1"})["ok"])
check("the wait doubles each time", ex.delays == [1.0, 2.0])

ex, shop, _ = make({"get_order:O1": ["503"] * 9})
result = ex.call("get_order", {"order_id": "O1"})
check("retry stops after three tries", result["kind"] == "transient" and ex.budget.calls == 3)

ex, shop, _ = make({"get_order:O1": ["429"]})
ex.base = 0.1
ex.call("get_order", {"order_id": "O1"})
check("the server's retry-after is respected", ex.delays == [1.0])

ex, shop, _ = make()
result = ex.call("get_order", {"order_id": "O3"})
ex.call("get_order", {"order_id": "O3"})
check("a permanent error is sent once, even if asked again", result["kind"] == "permanent" and ex.budget.calls == 1)

ex, shop, _ = make()
early = ex.call("notify", {"order_id": "O1"})
ex.call("refund", {"order_id": "O1", "amount": 30})
check("a step refused for coming too early works after the earlier step",
      early["kind"] == "not_yet" and ex.call("notify", {"order_id": "O1"})["ok"])

ex, shop, _ = make({"refund:O2": ["lost"]})
result = ex.call("refund", {"order_id": "O2", "amount": 45})
check("a lost reply is retried and refunds once", result["ok"] and shop.refunds == [("O2", 45)])
ex.call("refund", {"order_id": "O2", "amount": 45})
check("the model asking again refunds nothing more", shop.refunds == [("O2", 45)])

ex, shop, _ = make({"refund:O2": ["lost"]}, use_keys=False)
ex.call("refund", {"order_id": "O2", "amount": 45})
check("control: without the key the same retry refunds twice", len(shop.refunds) == 2)

ex, shop, log = make({"refund:*": ["503"] * 30})
for order, amount in (("O1", 30), ("O2", 45), ("O4", 20)):
    ex.call("refund", {"order_id": order, "amount": amount})
check("the breaker stops calling a tool that is down", ex.budget.calls == 6 and "breaker open" in log[-1])

ex, shop, _ = make({"get_order:O1": ["503"] * 9}, seconds=0.5)
ex.call("get_order", {"order_id": "O1"})
check("no wait that would pass the time limit", ex.delays == [] and ex.budget.calls == 1)
ex, shop, _ = make({"get_order:O1": ["503"] * 9}, seconds=0.5)
check("running out of time is reported as a budget stop", ex.call("get_order", {"order_id": "O1"})["kind"] == "budget")

ex, shop, _ = make(calls=1)
ex.call("get_order", {"order_id": "O1"})
check("an empty budget sends nothing", ex.call("get_order", {"order_id": "O2"})["kind"] == "budget")


def scripted(*turns):
    """A stand-in model that plays fixed tool calls."""
    queue = list(turns)

    def model(messages, max_tokens, timeout):
        turn = queue.pop(0) if queue else []
        if turn == "error":
            raise RuntimeError("overloaded")
        content = [NS(type="tool_use", id=str(i), name=n, input=a) for i, (n, a) in enumerate(turn)]
        return NS(content=content, usage=NS(input_tokens=10, output_tokens=10, cache_creation_input_tokens=0,
                                            cache_read_input_tokens=0))
    return model


first = [("refund", {"order_id": "O1", "amount": 30}), ("notify", {"order_id": "O1"}),
         ("refund", {"order_id": "O2", "amount": 45})]
shop, clock = Shop(), Clock()
result = agent.run(scripted(first), shop, Budget(2, 1000, 100, clock), lambda line: None, sleep=clock.sleep)
check("out of budget returns the work done and says so",
      result["status"] == "budget_exhausted" and result["orders"]["O1"]["state"] == "done"
      and result["pending"] == ["O2", "O4"])
shop, clock = Shop(), Clock()
result = agent.run(scripted("error", first), shop, Budget(30, 1000, 100, clock), lambda line: None, sleep=clock.sleep)
check("a failed model call is retried", result["orders"]["O1"]["state"] == "done")
shop, clock = Shop(), Clock()
result = agent.run(scripted("error", "error", "error"), shop, Budget(30, 1000, 100, clock), lambda line: None,
                   sleep=clock.sleep)
check("a model that stays down ends with a status, not a crash", result["status"] == "model_unavailable")
shop, clock = Shop(), Clock()
result = agent.run(scripted(first), shop, Budget(30, 10, 100, clock), lambda line: None, sleep=clock.sleep)
check("the token budget stops the next model call", result["status"] == "budget_exhausted")

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
