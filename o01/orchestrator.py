"""Incident triage. Route to one worker first; only if that worker says the cause is elsewhere,
an orchestrator picks more workers (never more than MAX_WORKERS in total) and combines what they find.

python orchestrator.py    live evaluation (subscription CLI)
"""
import json, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from cases import CASES, CAUSES, DEPENDENCIES, SYSTEMS, logs  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
MAX_WORKERS = 3  # per incident, the routed worker included
TRIES = 3

TEXT = {"type": "string"}
LINES = {"type": "array", "items": TEXT}
SYSTEM = {"type": "string", "enum": SYSTEMS}


def tool(name, props):
    return {"name": name, "description": name, "input_schema": {
        "type": "object", "properties": props, "required": list(props), "additionalProperties": False}}


ROLES = {
    "worker": (tool("report", {"verdict": {"type": "string", "enum": ["here", "not_here"]},
                               "cause": {"type": "string", "enum": CAUSES + ["none"]},
                               "evidence": LINES, "note": TEXT}),
               "You inspect the logs of ONE service. Say 'here' only if the root cause starts in this service; a "
               "service that only suffers from another one is 'not_here' (cause none). Quote log lines exactly."),
    "planner": (tool("plan", {"workers": {"type": "array", "items": SYSTEM}, "reason": TEXT}),
                "You are the orchestrator. Choose which other services to inspect next. Choose as few as you need."),
    "single": (tool("diagnose", {"root_system": SYSTEM, "cause": {"type": "string", "enum": CAUSES},
                                 "evidence": LINES}),
               "Find the service where the incident starts and its cause. Quote log lines exactly."),
}
ROLES["combine"] = (ROLES["single"][0], "You are the orchestrator. Combine the workers' reports into one diagnosis. "
                    "Quote evidence lines exactly as the workers quoted them.")


def quoted(evidence, allowed):
    if not evidence or any(line not in allowed for line in evidence):
        raise ValueError("every evidence line must be copied exactly from the logs you were given")


def check_report(system, case):
    def check(out):
        if out["verdict"] == "here":
            if out["cause"] not in CAUSES:
                raise ValueError("'here' needs a cause")
            quoted(out["evidence"], logs(case, system))
    return check


def check_plan(done, room):
    def check(out):
        names = out["workers"]
        if not names or len(names) != len(set(names)) or set(names) & set(done):
            raise ValueError(f"name at least one service, no repeats, not already inspected: {done}")
        if len(names) > room:
            raise ValueError(f"at most {room} more workers")
    return check


def check_diagnosis(case, systems):
    def check(out):
        if out["root_system"] not in systems:
            raise ValueError(f"you only inspected {systems}")
        quoted(out["evidence"], logs(case, out["root_system"]))
    return check


def header(case):
    return f"Alert from {case[1]}: {case[2]}\nDependencies: {DEPENDENCIES}\n"


def block(case, system):
    return f"--- logs of {system} ---\n" + "\n".join(logs(case, system)) + "\n"


def run_case(case, ask, log):
    """ask(who, role, brief, check) -> checked tool input. Returns the answer of each approach."""
    cid, source = case[0], case[1]

    def worker(system):
        try:
            report = ask(f"{cid}/{system}", "worker", header(case) + block(case, system), check_report(system, case))
        except (ValueError, RuntimeError, OSError) as error:
            report = {"verdict": "not_here", "cause": "none", "evidence": [], "note": f"worker failed: {error}"}
        log(f"{cid} worker[{system}]: {report['verdict']} {report['cause']}")
        return report

    def diagnose(who, role, brief, systems):
        try:
            out = ask(who, role, brief, check_diagnosis(case, systems))
            return out["root_system"], out["cause"]
        except (ValueError, RuntimeError, OSError) as error:
            log(f"{who} failed: {error}")
            return "unknown", "unknown"

    log(f"{cid} route: alert -> worker[{source}]")
    first = worker(source)
    routed = (source, first["cause"]) if first["verdict"] == "here" else ("unknown", "unknown")
    answers = {"route_only": routed}
    used = [source]
    if first["verdict"] == "here":
        answers["route_then_orchestrate"] = routed
        log(f"{cid} stop: the routed worker found the cause, no orchestrator")
    else:
        reports = {source: first}
        # keep splitting until a worker finds the cause or the limit is reached
        while len(used) < MAX_WORKERS and not any(r["verdict"] == "here" for r in reports.values()):
            room = MAX_WORKERS - len(used)
            notes = "\n".join(f"- {s}: {r['note']}" for s, r in reports.items())
            brief = header(case) + f"Already inspected:\n{notes}\nServices: {SYSTEMS}\n" \
                f"You may start at most {room} more workers."
            try:
                chosen = ask(f"{cid}/planner", "planner", brief, check_plan(used, room))["workers"]
            except (ValueError, RuntimeError, OSError) as error:
                log(f"{cid} planner failed: {error}")
                break
            log(f"{cid} split: orchestrator -> {', '.join(f'worker[{s}]' for s in chosen)}")
            with ThreadPoolExecutor(MAX_WORKERS) as pool:
                reports.update(zip(chosen, pool.map(worker, chosen)))
            used += chosen
        if any(r["verdict"] == "here" for r in reports.values()):
            brief = header(case) + "Worker reports:\n" + json.dumps(reports, indent=1)
            answers["route_then_orchestrate"] = diagnose(f"{cid}/combine", "combine", brief, used)
        else:
            log(f"{cid} stop: no worker found the cause within {MAX_WORKERS} workers")
            answers["route_then_orchestrate"] = ("unknown", "unknown")
    assert len(used) <= MAX_WORKERS
    everything = header(case) + "".join(block(case, s) for s in SYSTEMS)
    answers["single_agent"] = diagnose(f"{cid}/single", "single", everything, SYSTEMS)
    return answers, used


def live_ask(usage):
    from cli_backend import cli_model
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")

    def ask(who, role, brief, check):
        spec, system = ROLES[role]
        model = cli_model(system, [spec], MODEL, exe=exe)
        messages = [{"role": "user", "content": brief}]
        problem = "no tool call"
        for _ in range(TRIES):
            reply = model(messages, 4000, 240)
            u = reply.usage
            usage.append((who, u.input_tokens + u.output_tokens + u.cache_creation_input_tokens
                          + u.cache_read_input_tokens))
            messages.append({"role": "assistant", "content": reply.content})
            calls = [c for c in reply.content if c.type == "tool_use"]
            if not calls:
                messages.append({"role": "user", "content": "Answer with your tool."})
                continue
            try:
                check(calls[0].input)
                return calls[0].input
            except (ValueError, KeyError, TypeError) as error:
                problem = str(error)
                messages.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": calls[0].id, "content": problem, "is_error": True}]})
        raise RuntimeError(f"nothing acceptable in {TRIES} tries: {problem}")

    return ask


def tokens_of(usage, case_id, source, arm):
    def mine(who):
        cid, part = who.split("/")
        if cid != case_id:
            return False
        if arm == "route_only":
            return part == source
        return part == "single" if arm == "single_agent" else part != "single"
    return sum(n for who, n in usage if mine(who))


def main():
    usage = []
    ask = live_ask(usage)

    def one(case):
        lines = []
        answers, used = run_case(case, ask, lines.append)
        print(f"{case[0]} done", flush=True)
        return lines, answers, used

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(one, CASES))

    out, results = [f"model={MODEL} max_workers={MAX_WORKERS} cases={len(CASES)}"], []
    totals = {arm: [0, 0] for arm in ("route_only", "route_then_orchestrate", "single_agent")}
    for case, (lines, answers, used) in zip(CASES, done):
        out += lines
        truth = (case[3], case[4])
        row = {"case": case[0], "truth": truth, "workers": used, "answers": answers}
        marks = []
        for arm, answer in answers.items():
            right, spent = answer == truth, tokens_of(usage, case[0], case[1], arm)
            totals[arm][0] += right
            totals[arm][1] += spent
            marks.append(f"{arm}={'OK' if right else 'WRONG ' + '/'.join(answer)}")
        out.append(f"{case[0]} truth={'/'.join(truth)} | " + " | ".join(marks))
        results.append(row)
    out.append("")
    for arm, (right, spent) in totals.items():
        out.append(f"TOTAL {arm}: {right}/{len(CASES)} correct, {spent} tokens")
    print("\n".join(out))
    (HERE / "run.log").write_text("\n".join(out) + "\n", encoding="utf-8")
    (HERE / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
