"""Two agents fix the same code in parallel and disagree; one integrator settles it with tests and written rules.

python reconcile.py    live run (subscription CLI)
"""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "a01"), str(HERE.parent / "m02")]

from cli_backend import cli_model  # noqa: E402
from delegate import safe_source, tool  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
TEXT = {"type": "string"}
JOB = ("shop_api.py has 4 failing tests about discount codes and cancelling (test_shop_api.py). Make all 21 tests "
       "pass by changing shop_api.py only. Where the tests leave behaviour open, decide it by your priority.")
PROPOSERS = {
    "A": "Priority: protect the shop's money and data. Refuse anything doubtful with a ValueError.",
    "B": "Priority: be forgiving to customers and callers. Do not raise unless a test requires it, and allow "
         "whatever no test forbids.",
}
# the same actions are run on every version; a different outcome is a conflict
PROBES = {
    "same_code_twice": ["apply HALF", "apply HALF"],
    "two_codes": ["apply SAVE10", "apply HALF"],
    "code_after_pay": ["pay", "apply HALF"],
    "code_after_cancel": ["cancel", "apply HALF"],
    "cancel_paid": ["pay", "cancel"],
    "cancel_twice": ["cancel", "cancel"],
    # added after the first run, which missed that one proposal accepted lower-case codes
    "lowercase_code": ["apply half"],
    "edit_returned_order": ["edit"],
}
PROBE_CODE = """
import json, sys, shop_api
out = {}
for name, steps in json.loads(sys.argv[1]).items():
    shop_api.reset()
    order_id = shop_api.create_order({"bag": 1})["id"]
    error = ""
    for step in steps:
        action, *arg = step.split()
        try:
            {"apply": lambda: shop_api.apply_code(order_id, *arg), "pay": lambda: shop_api.pay(order_id),
             "cancel": lambda: shop_api.cancel(order_id),
             "edit": lambda: shop_api.get_order(order_id).update(total=0)}[action]()
        except Exception as e:
            error = f"{step} raised {type(e).__name__}; "
    order = shop_api.get_order(order_id)
    out[name] = f"{error}total={order['total']} status={order['status']}"
print(json.dumps(out))
"""


def run_python(folder, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run([sys.executable, *args], cwd=folder, env=env, capture_output=True, text=True, timeout=30)
    return done.returncode, (done.stdout + done.stderr).replace(str(folder), ".")


def version(source, extra_tests=None):
    """A temporary folder holding one version of the code and the shared tests."""
    folder = Path(tempfile.mkdtemp())
    (folder / "shop_api.py").write_text(source, encoding="utf-8")
    shutil.copy(HERE / "test_shop_api.py", folder)
    if extra_tests is not None:
        (folder / "test_reconciled.py").write_text(extra_tests, encoding="utf-8")
    return folder


def run_tests(source, module="test_shop_api", extra_tests=None):
    code, text = run_python(version(source, extra_tests), "-m", "unittest", module, "-v")
    return code == 0, text


def probe(source):
    code, text = run_python(version(source), "-c", PROBE_CODE, json.dumps(PROBES))
    if code:
        raise ValueError("the code cannot be run: " + text[-500:])
    return json.loads(text)


def conflicts_between(a, b):
    first, second = probe(a), probe(b)
    return {name: {"A": first[name], "B": second[name]} for name in PROBES if first[name] != second[name]}


def safe_tests(source):
    safe_source(source.replace("import unittest", "").replace("import shop_api", ""))


def check_resolution(final, tests, decisions, a, b, conflicts, rules):
    """Everything the integrator claims is checked here. Empty list means accepted."""
    problems = []
    names = [d.get("conflict") for d in decisions]
    if sorted(names) != sorted(conflicts):
        problems.append(f"need exactly one decision per conflict: {sorted(conflicts)}")
    ok, output = run_tests(final)
    if not ok:
        problems.append("the shared tests fail on your code: " + output[-800:])
    outcome = probe(final)
    ok_new, output = run_tests(final, "test_reconciled", tests)
    if not ok_new:
        problems.append("your new tests fail on your own code: " + output[-800:])
    sides = {"A": a, "B": b}
    failed_on = {side: run_tests(src, "test_reconciled", tests)[1] for side, src in sides.items()}
    for d in decisions:
        name, choice, basis = d.get("conflict"), d.get("choice"), d.get("basis")
        if name not in conflicts:
            continue
        seen = conflicts[name]
        if choice in sides and outcome[name] != seen[choice]:
            problems.append(f"{name}: you chose {choice} but your code gives {outcome[name]!r}")
        if choice == "other" and outcome[name] in seen.values():
            problems.append(f"{name}: 'other' must differ from both proposals")
        evidence = str(d.get("evidence", "")).strip()
        if basis == "rule" and (len(evidence) < 20 or evidence not in rules):
            problems.append(f"{name}: evidence must be a sentence quoted exactly from RULES.md")
        if basis == "test" and f"def {evidence}(" not in (HERE / "test_shop_api.py").read_text(encoding="utf-8"):
            problems.append(f"{name}: {evidence!r} is not a shared test")
        if basis == "judgement" and not str(d.get("reason", "")).strip():
            problems.append(f"{name}: a judgement needs a reason")
        if f"def test_{name}(" not in tests:
            problems.append(f"{name}: add a test called test_{name}")
        for side in sides:
            if outcome[name] != seen[side] and not any(
                    f"{word}: test_{name} " in failed_on[side] for word in ("FAIL", "ERROR")):
                problems.append(f"test_{name} must fail on proposal {side}, which was not followed")
    return problems


class Usage:
    def __init__(self):
        self.tokens = {}

    def wrap(self, who, model):
        def call(*args):
            reply = model(*args)
            u = reply.usage
            self.tokens[who] = self.tokens.get(who, 0) + u.input_tokens + u.output_tokens \
                + u.cache_creation_input_tokens + u.cache_read_input_tokens
            return reply
        return call


def agent(who, model, brief, handle, max_turns, log):
    messages = [{"role": "user", "content": brief}]
    for turn in range(1, max_turns + 1):
        reply = model(messages, 8000, 300)
        calls = [c for c in reply.content if c.type == "tool_use"]
        messages.append({"role": "assistant", "content": reply.content})
        if not calls:
            messages.append({"role": "user", "content": "Answer with your tool."})
            continue
        answers = []
        for call in calls:
            try:
                result = handle(call)
                log(f"[{who}] turn {turn}: {call.name} accepted")
                return result
            except (ValueError, KeyError, TypeError, SyntaxError, subprocess.TimeoutExpired) as error:
                log(f"[{who}] turn {turn}: {call.name} REJECTED: {str(error)[:300]}")
                answers.append({"type": "tool_result", "tool_use_id": call.id, "content": str(error), "is_error": True})
        messages.append({"role": "user", "content": answers})
    raise RuntimeError(f"{who} produced nothing acceptable in {max_turns} turns")


PROPOSE = [tool("propose", "Your version of the whole shop_api.py and how you decided the open points.",
                {"source": TEXT, "choices": TEXT})]
DECISION = {"type": "object", "required": ["conflict", "choice", "basis", "evidence", "reason"], "properties": {
    "conflict": TEXT, "choice": {"type": "string", "enum": ["A", "B", "other"]},
    "basis": {"type": "string", "enum": ["rule", "test", "judgement"]}, "evidence": TEXT, "reason": TEXT}}
RESOLVE = [tool("resolve", "The merged shop_api.py, a unittest file, and one decision per conflict.",
                {"source": TEXT, "tests": TEXT, "decisions": {"type": "array", "items": DECISION}})]
PROPOSER_SYSTEM = "You are one of two agents proposing a change independently. You cannot see the other. {priority}"
INTEGRATOR_SYSTEM = (
    "You are the single integrator, responsible for the merged result. Settle each conflict with evidence: a rule "
    "quoted from RULES.md (basis rule), a shared test name (basis test), or if neither covers it say so (basis "
    "judgement). Do not split the difference without a reason. Write tests in test_reconciled.py style: import only "
    "unittest and shop_api, one method test_<conflict> per conflict, which must fail on each proposal you did not "
    "follow for that conflict.")


def main():
    lines, usage = [], Usage()

    def log(line):
        print(line, flush=True)
        lines.append(line)

    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    base = (HERE / "shop_api.py").read_text(encoding="utf-8")
    shared = (HERE / "test_shop_api.py").read_text(encoding="utf-8")
    rules = (HERE / "RULES.md").read_text(encoding="utf-8")
    log(f"model={MODEL}; base: {run_tests(base)[1].strip().splitlines()[-1]}")

    def propose(side):
        def handle(call):
            source = call.input["source"]
            safe_source(source)
            ok, output = run_tests(source)
            if not ok:
                raise ValueError("tests still fail: " + output[-1500:])
            return source, call.input["choices"]

        model = usage.wrap(side, cli_model(PROPOSER_SYSTEM.format(priority=PROPOSERS[side]), PROPOSE, MODEL, exe=exe))
        brief = f"{JOB}\n\n--- shop_api.py ---\n{base}\n--- test_shop_api.py ---\n{shared}"
        return agent(side, model, brief, handle, 5, log)

    with ThreadPoolExecutor(2) as pool:
        a, b = [f.result() for f in [pool.submit(propose, "A"), pool.submit(propose, "B")]]
    for side, (source, choices) in (("A", a), ("B", b)):
        (HERE / f"proposal_{side}.py").write_text(source, encoding="utf-8", newline="\n")
        (HERE / f"proposal_{side}.md").write_text(f"# Proposal {side}\n\n{PROPOSERS[side]}\n\n{choices}\n",
                                                  encoding="utf-8")
        log(f"[{side}] shared tests: {run_tests(source)[1].strip().splitlines()[-1]}")
    conflicts = conflicts_between(a[0], b[0])
    (HERE / "conflicts.json").write_text(json.dumps(conflicts, indent=2), encoding="utf-8")
    log(f"[main] {len(conflicts)} conflicts although both pass the shared tests: {', '.join(conflicts)}")
    for name, seen in conflicts.items():
        log(f"[main]   {name}: A -> {seen['A']} | B -> {seen['B']}")

    def handle(call):
        source, tests, decisions = call.input["source"], call.input["tests"], call.input["decisions"]
        safe_source(source)
        safe_tests(tests)
        problems = check_resolution(source, tests, decisions, a[0], b[0], conflicts, rules)
        if problems:
            raise ValueError("; ".join(problems))
        return source, tests, decisions

    brief = (f"--- RULES.md ---\n{rules}\n--- shared tests ---\n{shared}\n--- proposal A ({a[1]}) ---\n{a[0]}\n"
             f"--- proposal B ({b[1]}) ---\n{b[0]}\n--- conflicts (same actions, different outcome) ---\n"
             f"{json.dumps(conflicts, indent=1)}")
    model = usage.wrap("integrator", cli_model(INTEGRATOR_SYSTEM, RESOLVE, MODEL, exe=exe))
    source, tests, decisions = agent("integrator", model, brief, handle, 6, log) if conflicts else (a[0], "", [])
    (HERE / "merged").mkdir(exist_ok=True)
    (HERE / "merged" / "shop_api.py").write_text(source, encoding="utf-8", newline="\n")
    (HERE / "test_reconciled.py").write_text(tests, encoding="utf-8", newline="\n")
    (HERE / "decisions.json").write_text(json.dumps(decisions, indent=2, ensure_ascii=False), encoding="utf-8")
    for d in decisions:
        log(f"[integrator] {d['conflict']}: {d['choice']} (basis {d['basis']}) {d['evidence'][:90]}")
    log(f"[main] merged, shared tests: {run_tests(source)[1].strip().splitlines()[-1]}")
    log(f"[main] merged, new tests: {run_tests(source, 'test_reconciled', tests)[1].strip().splitlines()[-1]}")
    log(f"[main] tokens: {json.dumps(usage.tokens)} total={sum(usage.tokens.values())}")
    (HERE / "run.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
