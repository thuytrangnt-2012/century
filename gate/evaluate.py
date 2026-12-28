"""One agent against an orchestrator on logs too big to read whole. Rules: PROTOCOL.md.

python evaluate.py    live run (subscription CLI)
"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "a01"), str(HERE.parent / "o01")]

import orchestrator as o01  # noqa: E402  (roles, planner check and the live model call)
from incidents import CASES, SYSTEMS, logs  # noqa: E402  (this folder's incidents)

BUDGET = 9_000  # tokens of log text per incident, for every approach
WORKERS = 3
ARMS = ("tail", "dedupe", "orchestrator")


def size(lines):
    return sum(len(line) + 1 for line in lines) // 4


def tail(per_system, budget):
    """The newest lines of all services that fit."""
    newest = sorted(((line, s) for s, lines in per_system.items() for line in lines), reverse=True)
    kept, used = {s: [] for s in per_system}, 0
    for line, system in newest:
        used += len(line) + 1
        if used // 4 > budget:
            break
        kept[system].insert(0, line)
    return kept


def template(line):
    return re.sub(r"\d+", "#", line.split(" ", 1)[1])


def dedupe(per_system, budget):
    """Lines that differ only in numbers become one line with a count."""
    out = {}
    for system, lines in per_system.items():
        groups = {}
        for line in lines:
            groups.setdefault(template(line), []).append(line)
        out[system] = sorted(f"{g[-1]}" + (f"  [x{len(g)} similar]" if len(g) > 1 else "") for g in groups.values())
    return out if size([x for v in out.values() for x in v]) <= budget else tail(out, budget)


def clean(line):
    return re.sub(r"\s+\[x\d+ similar\]$", "", line)


def header(case):
    return f"Alert from {case[1]}: {case[2]}\nDependencies: {o01.DEPENDENCIES}\n"


def block(system, lines):
    return f"--- logs of {system} ---\n" + "\n".join(lines) + "\n"


def check_quote(evidence, allowed):
    if not evidence or any(clean(e) not in allowed for e in evidence):
        raise ValueError("every evidence line must be copied exactly from the logs, without the [x.. similar] mark")


def single(case, ask, arm, shown):
    real = {s: set(logs(case, s)) for s in SYSTEMS}

    def check(out):
        check_quote(out["evidence"], real[out["root_system"]])

    brief = header(case) + "".join(block(s, shown[s]) for s in SYSTEMS)
    try:
        out = ask(f"{case[0]}/{arm}", "single", brief, check)
        return out["root_system"], out["cause"]
    except (ValueError, RuntimeError, OSError):
        return "unknown", "unknown"


def orchestrate(case, ask, log):
    """Returns (answer, why it could not be trusted). Workers read whole logs, within the same budget."""
    cid, source = case[0], case[1]
    spent = []

    def worker(system):
        lines = logs(case, system)
        if sum(spent) + size(lines) > BUDGET:
            log(f"{cid} worker[{system}]: not started, budget")
            return None
        spent.append(size(lines))

        def check(out):
            if out["verdict"] == "here":
                if out["cause"] == "none":
                    raise ValueError("'here' needs a cause")
                check_quote(out["evidence"], set(lines))

        try:
            report = ask(f"{cid}/orch-{system}", "worker", header(case) + block(system, lines), check)
        except (ValueError, RuntimeError, OSError) as error:
            log(f"{cid} worker[{system}]: FAILED {type(error).__name__}")
            return None
        log(f"{cid} worker[{system}]: {report['verdict']} {report['cause']}")
        return report

    reports = {source: worker(source)}
    note = reports[source]["note"] if reports[source] else "no report"
    brief = header(case) + f"Already inspected:\n- {source}: {note}\nServices: {SYSTEMS}\n" \
        f"Name exactly {WORKERS - 1} more services; they are inspected at the same time."
    try:
        chosen = ask(f"{cid}/orch-planner", "planner", brief, o01.check_plan([source], WORKERS - 1))["workers"]
    except (ValueError, RuntimeError, OSError):
        return ("unknown", "unknown"), "planner failed"
    log(f"{cid} split: orchestrator -> {', '.join(f'worker[{s}]' for s in chosen)} (parallel)")
    for system in chosen:
        if sum(spent) + size(logs(case, system)) > BUDGET:
            log(f"{cid} worker[{system}]: over budget")
    with ThreadPoolExecutor(WORKERS) as pool:
        reports.update(zip(chosen, pool.map(worker, chosen)))
    if any(r is None for r in reports.values()):
        return ("unknown", "unknown"), "a worker gave no report"
    if not any(r["verdict"] == "here" for r in reports.values()):
        return ("unknown", "unknown"), "no worker found the cause"

    def check(out):
        if out["root_system"] not in reports:
            raise ValueError(f"you only inspected {list(reports)}")
        check_quote(out["evidence"], set(logs(case, out["root_system"])))

    try:
        out = ask(f"{cid}/orch-combine", "combine",
                  header(case) + "Worker reports:\n" + json.dumps(reports, indent=1), check)
    except (ValueError, RuntimeError, OSError):
        return ("unknown", "unknown"), "combine failed"
    return (out["root_system"], out["cause"]), None


def with_fallback(case, ask, log):
    """The system as it would be shipped: if the orchestrator cannot be trusted, use the simple way."""
    answer, problem = orchestrate(case, ask, log)
    if problem is None:
        return {"status": "orchestrated", "answer": answer}
    log(f"{case[0]} FALLBACK ({problem}) -> one agent on de-duplicated logs")
    everything = {s: logs(case, s) for s in SYSTEMS}
    return {"status": "fallback", "why": problem,
            "answer": single(case, ask, "fallback", dedupe(everything, BUDGET))}


def evaluate(case, ask, log):
    everything = {s: logs(case, s) for s in SYSTEMS}
    answer, problem = orchestrate(case, ask, log)
    if problem:
        log(f"{case[0]} orchestrator gives no answer: {problem}")
    return {"tail": single(case, ask, "tail", tail(everything, BUDGET)),
            "dedupe": single(case, ask, "dedupe", dedupe(everything, BUDGET)),
            "orchestrator": answer}


def broken(ask, system):
    """Fault injection: the worker of one service (or every worker, system=None) times out."""
    def wrapped(who, role, brief, check):
        if role == "worker" and (system is None or who.endswith("-" + system)):
            raise RuntimeError("injected timeout")
        return ask(who, role, brief, check)
    return wrapped


def main():
    usage, out = [], []
    ask = o01.live_ask(usage)

    def one(case):
        lines = []
        answers = evaluate(case, ask, lines.append)
        print(f"{case[0]} done", flush=True)
        return lines, answers

    with ThreadPoolExecutor(3) as pool:
        done = list(pool.map(one, CASES))

    sizes = [size([x for s in SYSTEMS for x in logs(c, s)]) for c in CASES]
    out.append(f"model={o01.MODEL} log budget={BUDGET} tokens, full logs per incident={min(sizes)}-{max(sizes)}")
    totals, results = {a: [0, 0] for a in ARMS}, {}
    prefixes = {"tail": "/tail", "dedupe": "/dedupe", "orchestrator": "/orch-"}
    calls = {a: sum(prefixes[a] in who for who, _ in usage) for a in ARMS}
    for case, (lines, answers) in zip(CASES, done):
        truth, marks = (case[3], case[4]), []
        out += lines
        for arm in ARMS:
            prefix = {"tail": "tail", "dedupe": "dedupe", "orchestrator": "orch-"}[arm]
            totals[arm][1] += sum(n for who, n in usage
                                  if who.startswith(f"{case[0]}/{prefix}"))
            totals[arm][0] += answers[arm] == truth
            marks.append(f"{arm}={'OK' if answers[arm] == truth else 'WRONG ' + '/'.join(answers[arm])}")
        out.append(f"{case[0]} truth={'/'.join(truth)} | " + " | ".join(marks))
        results[case[0]] = {"truth": truth, **answers}
    out.append("")
    out += [f"TOTAL {arm}: {right}/{len(CASES)} correct, {spent} real tokens, {calls[arm]} model calls" for arm, (right, spent) in totals.items()]
    won = totals["orchestrator"][0] > max(totals["tail"][0], totals["dedupe"][0])
    out.append(f"GATE orchestrator beats the simpler ways: {'YES' if won else 'NO'}")

    out.append("\n=== injected faults ===")
    for case, system in ((CASES[0], "payments"), (CASES[1], None)):
        before = len(out)
        r = with_fallback(case, broken(ask, system), out.append)
        results[f"{case[0]}-fault"] = r
        right = r["answer"] == (case[3], case[4])
        out.append(f"{case[0]} with broken {system or 'all workers'}: status={r['status']} "
                   f"answer={'/'.join(r['answer'])} {'OK' if right else 'WRONG'}")

    print("\n".join(out))
    (HERE / "run.log").write_text("\n".join(out) + "\n", encoding="utf-8")
    (HERE / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
