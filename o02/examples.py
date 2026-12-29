"""Concrete examples: each kind of error, and the result returned in each way a run can end.

python examples.py    no model needed: the model's calls are scripted, the retry and budget code is the real one
"""
from pathlib import Path
from types import SimpleNamespace as NS

import agent
from policy import Budget, Executor
from service import Shop

out = []


def say(line=""):
    print(line)
    out.append(line)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def executor(faults):
    clock = Clock()
    return Executor(Shop(faults), Budget(30, 1000, 100, clock), lambda line: say("    " + line), base=0.5,
                    sleep=clock.sleep, rand=lambda: 0.0)


def refund(order, amount):
    return ("refund", {"order_id": order, "amount": amount})


ERRORS = [
    ("TRANSIENT", "503: the service is briefly unavailable", {"get_order:O1": ["503"]},
     ("get_order", {"order_id": "O1"})),
    ("TRANSIENT", "429: too many requests, the server says wait 1s", {"notify:O1": ["429"]},
     ("notify", {"order_id": "O1"})),
    ("TRANSIENT", "timeout after the money moved: the reply is lost", {"refund:O2": ["lost"]}, refund("O2", 45)),
    ("PERMANENT", "the order does not exist", {}, ("get_order", {"order_id": "O3"})),
    ("PERMANENT", "wrong refund amount", {}, refund("O1", 999)),
    ("NOT YET", "emailing a customer before the refund", {}, ("notify", {"order_id": "O4"})),
    ("PERMANENT", "a tool that does not exist", {}, ("delete_order", {"order_id": "O1"})),
]

ORDERS = ("O1", 30), ("O2", 45), ("O4", 20)
HAPPY = [[refund(o, n), ("notify", {"order_id": o})] for o, n in ORDERS]
# name, what happens, faults, tool-call limit, token limit, time limit in seconds, max turns
ENDINGS = [
    ("all done", "nothing fails, the task lists only the three real orders", {}, 30, 1000, 100, 8),
    ("one order impossible", "O3 does not exist", {}, 30, 1000, 100, 8),
    ("refund service down", "every refund returns 503", {"refund:*": ["503"] * 30}, 30, 1000, 100, 8),
    ("one refund never confirmed", "O2 refund returns 503 three times", {"refund:O2": ["503"] * 3}, 30, 1000, 100, 8),
    ("tool-call budget", "only 4 tool calls allowed", {}, 4, 1000, 100, 8),
    ("token budget", "only 25 tokens allowed, each model call costs 20", {}, 30, 25, 100, 8),
    ("time budget", "the server asks to wait 1s again and again, 0.5s left", {"refund:O1": ["429"] * 9}, 30, 1000, 0.5, 8),
    ("model down", "the model fails after its first answer", {}, 30, 1000, 100, 8),
    ("turn limit", "only 1 turn allowed", {}, 30, 1000, 100, 1),
]


def scripted(turns, then_fail):
    queue = list(turns)

    def model(messages, max_tokens, timeout):
        if not queue and then_fail:
            raise RuntimeError("overloaded")
        turn = queue.pop(0) if queue else []
        content = [NS(type="tool_use", id=str(i), name=n, input=a) for i, (n, a) in enumerate(turn)]
        return NS(content=content, usage=NS(input_tokens=10, output_tokens=10, cache_creation_input_tokens=0,
                                            cache_read_input_tokens=0))
    return model


say("=== PART 1: transient and permanent errors ===")
for kind, what, faults, (name, args) in ERRORS:
    say(f"\n[{kind}] {what}")
    ex = executor(faults)
    if what.startswith("429"):
        ex.service.run("refund", {"order_id": "O1", "amount": 30}, "refund:O1")  # refunded earlier
    result = ex.call(name, args)
    say(f"    returned to the model: {result}")

say("\n=== PART 2: the best result and its status, in each way a run can end ===")
for title, what, faults, calls, tokens, seconds, turns in ENDINGS:
    clock, shop = Clock(), Shop(faults)
    script = list(HAPPY)
    every_order = list(agent.ORDERS)
    if title == "all done":
        agent.ORDERS = ["O1", "O2", "O4"]
    else:
        script[0] = [("get_order", {"order_id": "O3"})] + script[0]
    if title == "model down":
        script = script[:1]
    r = agent.run(scripted(script, title == "model down"), shop, Budget(calls, tokens, seconds, clock),
                  lambda line: None, max_turns=turns, sleep=clock.sleep, rand=lambda: 0.0)
    agent.ORDERS = every_order
    say(f"\n[{title}] {what}")
    say(f"    status = {r['status']}")
    for order, info in r["orders"].items():
        errors = f"  errors: {', '.join(info['errors'])}" if info["errors"] else ""
        say(f"    {order}: {info['state']:<15} refunded={info['refunded']} notified={info['notified']} "
            f"still to do: {info['still_to_do']}{errors}")

Path(__file__).with_name("examples.log").write_text("\n".join(out) + "\n", encoding="utf-8")
