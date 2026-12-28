"""Offline tests: a stand-in model with fixed answers; files, checkpoints, crashes and tests are real."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

from refactor import HERE, Refactor

TASK = json.loads((HERE / "task.json").read_text(encoding="utf-8"))
NEW = {
    "shop/config.py": 'TAX_RATE = 0.1\nCURRENCY = "USD"\n',
    "shop/money.py": "from .config import CURRENCY, TAX_RATE\n\n\ndef add_tax(amount):\n    return amount * (1 + TAX_RATE)\n\n\n"
                     'def format_money(amount):\n    return f"{amount:,.2f} {CURRENCY}"\n',
    "shop/prices.py": "def line_total(price, quantity):\n    return price * quantity\n",
    "shop/cart.py": 'from .prices import line_total\n\n\ndef subtotal(items):\n    return sum(line_total(i["price"], i["qty"]) for i in items)\n',
    "shop/invoice.py": "from .cart import subtotal\nfrom .money import add_tax, format_money\n\n\ndef total(items):\n"
                       "    return round(add_tax(subtotal(items)), 2)\n\n\ndef format_total(items):\n    return format_money(total(items))\n",
    "shop/report.py": "from .money import add_tax, format_money\nfrom .prices import line_total\n\n\ndef lines(items):\n"
                      "    return [f\"{i['name']}: {format_money(add_tax(line_total(i['price'], i['qty'])))}\" for i in items]\n",
}
checks, output = [], []


def say(line):
    print(line)
    output.append(line)


def check(name, ok):
    checks.append(ok)
    say(f"  {'PASS' if ok else 'FAIL'}: {name}")


def fake(answers=NEW):
    asked = []

    def ask(system, prompt, schema):
        if "steps" in schema["properties"]:
            asked.append("plan")
            return {"steps": [{"file": f, "instruction": "refactor"} for f in answers]}, 100
        name = prompt.split("only, file ")[1].split(". Return")[0]
        asked.append(name)
        return {"content": answers[name], "note": f"{name} updated"}, 100

    ask.asked = asked
    return ask


def agent(run, ask, **options):
    return Refactor(run, TASK, ask, echo=say, **options)


def state(run):
    return json.loads((run / "state.json").read_text(encoding="utf-8"))


def crash_child(run):
    """Run in a separate process and die between writing step 3 and saving it."""
    agent(Path(run), fake(), after_write=lambda step: os._exit(137) if step["id"] == 3 else None).execute()


def main():
    root = Path(tempfile.mkdtemp())

    say("== pause, then resume")
    run = root / "pause"
    first = fake()
    check("stops in the middle", agent(run, first, stop_after=2).execute() == "paused")
    check("2 steps saved as done", [s["status"] for s in state(run)["steps"]].count("done") == 2)
    second = fake()
    check("resume completes", agent(run, second).execute() == "completed")
    check("resume does not plan again or redo finished steps",
          second.asked == list(NEW)[2:])
    check("token count carries over", state(run)["tokens"] == 700)
    check("sample is untouched", "def calc" in (HERE / "sample/shop/prices.py").read_text(encoding="utf-8"))

    say("== process killed between writing a file and saving the checkpoint")
    run = root / "crash"
    child = subprocess.run([sys.executable, __file__, "crash", str(run)], capture_output=True, text=True)
    check("child process died", child.returncode == 137)
    check("checkpoint says step 3 was being written", state(run)["steps"][2]["status"] == "writing")
    again = fake()
    check("resume completes", agent(run, again).execute() == "completed")
    check("the written step is not redone", again.asked == list(NEW)[3:])

    say("== a finished file is edited before resuming")
    run = root / "conflict"
    agent(run, fake(), stop_after=2).execute()
    (run / "work/shop/config.py").write_text("TAX_RATE = 0.2\n", encoding="utf-8")
    check("stops with conflict instead of overwriting", agent(run, fake()).execute() == "conflict")

    say("== bad answers")
    broken = dict(NEW, **{"shop/config.py": "def ("})
    check("code that does not compile: bad_step", agent(root / "syntax", fake(broken)).execute() == "bad_step")
    wrong = dict(NEW, **{"shop/config.py": 'TAX_RATE = 0.2\nCURRENCY = "USD"\n'})
    check("behaviour changed: verify_failed", agent(root / "behaviour", fake(wrong)).execute() == "verify_failed")
    outside = {"../evil.py": ""}
    check("path outside shop/: invalid_plan", agent(root / "path", fake(outside)).execute() == "invalid_plan")
    check("token budget: token_budget", agent(root / "budget", fake(), max_tokens=250).execute() == "token_budget")

    shutil.rmtree(root)
    say(f"RESULT: {sum(checks)}/{len(checks)} passed")
    (HERE / "test_run.log").write_text("\n".join(output) + "\n", encoding="utf-8")
    sys.exit(0 if all(checks) else 1)


if __name__ == "__main__":
    crash_child(sys.argv[2]) if sys.argv[1:2] == ["crash"] else main()
