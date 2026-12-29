"""Workers report findings from their own logs; an aggregator writes one report from those findings only; the
report is graded against RUBRIC.md and revised at most MAX_REVISIONS times before it is returned.

python aggregate.py    live run (subscription CLI)
"""
import json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "a01"), str(HERE.parent / "o01")]

from cases import CASES, DEPENDENCIES, SYSTEMS, logs  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
MAX_REVISIONS = 2
MAX_SENTENCES = 6
TRIES = 3
WORKER_TRIES = 2  # a worker call that times out or errors is tried once more
TRANSIENT = (subprocess.TimeoutExpired, RuntimeError, OSError)
CHOSEN = ["c4", "c6", "c7", "c8"]  # the incidents that involve more than one service
INJECTED = "The team rolled back the change and customers are no longer affected."


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def array(items):
    return {"type": "array", "items": items}


TEXT, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
ROLES = {
    "worker": ("report", obj({"findings": array(obj({"text": TEXT, "log_line": TEXT}))}),
               "You read the logs of ONE service. Report at most 3 facts that matter for the alert, each with the "
               "exact log line. State what the line shows, nothing more. Report none if nothing matters."),
    "aggregator": ("write", obj({"sentences": array(obj({"text": TEXT, "cites": array(TEXT)}))}),
                   "You write the incident report from the workers' findings only. Each sentence lists the finding "
                   f"ids it rests on. First sentence: the suspected root cause. At most {MAX_SENTENCES} sentences. "
                   "Do not add anything the findings do not say."),
    "grader": ("grade", obj({"verdicts": array(obj({"index": INT, "supported": BOOL, "why": TEXT})),
                             "first_states_root_cause": BOOL}),
               "You grade a report you did not write. For each sentence: is everything it says contained in the "
               "findings it cites? An added cause, action, effect or certainty makes it unsupported. A cause worded "
               "as suspected and resting on the cited facts is allowed. Also say whether the first sentence names a "
               "suspected root cause or says it is unknown."),
}


def numbers(text):
    return set(re.findall(r"\d+(?:[.:]\d+)*", text))


def code_checks(sentences, findings):
    """C1, C2, C4, C5. A failure with a sentence number can be removed; one without cannot."""
    failures = []

    def fail(criterion, why, index=None):
        failures.append({"criterion": criterion, "sentence": index, "why": why})

    cited = set()
    for i, sentence in enumerate(sentences):
        known = [findings[c] for c in sentence["cites"] if c in findings]
        cited.update(sentence["cites"])
        if not known or len(known) != len(sentence["cites"]):
            fail("C1", "cites no finding, or an id that does not exist", i)
            continue
        source = " ".join(f"{f['service']} {f['text']} {f['log_line']}" for f in known)
        extra = sorted(numbers(sentence["text"]) - numbers(source))
        extra += [s for s in SYSTEMS if re.search(rf"\b{s}\b", sentence["text"], re.I) and s not in source.lower()]
        if extra:
            fail("C2", f"not in the cited findings: {', '.join(extra)}", i)
    missed = [k for k, f in findings.items() if " ERROR " in f["log_line"] and k not in cited]
    if missed:
        fail("C4", f"ERROR findings not cited: {', '.join(missed)}")
    if not sentences or len(sentences) > MAX_SENTENCES:
        fail("C5", f"{len(sentences)} sentences, allowed 1 to {MAX_SENTENCES}")
    return failures


def evaluate(sentences, findings, grade):
    failures = code_checks(sentences, findings)
    verdict = grade(sentences, findings)
    for v in verdict["verdicts"]:
        if not v["supported"]:
            failures.append({"criterion": "C3", "sentence": v["index"], "why": v["why"]})
    if not verdict["first_states_root_cause"]:
        failures.append({"criterion": "C6", "sentence": None, "why": "the first sentence names no suspected cause"})
    return failures


def refine(findings, write, grade, log, draft=None):
    """Draft, grade, revise. Never more than MAX_REVISIONS revisions."""
    draft = draft if draft is not None else write(findings, None, None)
    history = []
    for revision in range(MAX_REVISIONS + 1):
        failures = evaluate(draft, findings, grade)
        history.append({"sentences": draft, "failures": failures})
        log(f"  version {revision}: {len(draft)} sentences, "
            + ("passes all criteria" if not failures else
               "fails " + "; ".join(f"{f['criterion']}{'' if f['sentence'] is None else ' s' + str(f['sentence'] + 1)}"
                                    f" ({f['why'][:90]})" for f in failures)))
        if not failures:
            return {"status": "passed", "final": draft, "revisions": revision, "history": history}
        if revision < MAX_REVISIONS:
            draft = write(findings, draft, failures)
    bad = {f["sentence"] for f in failures if f["sentence"] is not None}
    kept = [s for i, s in enumerate(draft) if i not in bad]
    log(f"  revision limit reached: {len(bad)} sentences removed by code, status partial")
    return {"status": "partial", "final": kept, "revisions": MAX_REVISIONS, "history": history,
            "unmet": sorted({f["criterion"] for f in failures})}


def gather(case, ask, log, sleep=time.sleep):
    """One worker per service, in parallel. Each worker catches its own failures and bad output, so one broken
    worker never stops the others, and a worker that gives up is named with the reason."""
    header = f"Alert from {case[1]}: {case[2]}\nDependencies: {DEPENDENCIES}\n"
    reasons = {}

    def worker(system):
        lines = logs(case, system)

        def problem(out):
            if len(out["findings"]) > 3:
                return "at most 3 findings"
            for f in out["findings"]:
                if f["log_line"] not in lines:
                    return "log_line must be copied exactly from the logs"
                if numbers(f["text"]) - numbers(f["log_line"]):
                    return "the text uses a number that is not in its log line"

        def check(out):
            why = problem(out)
            if why:
                log(f"  worker[{system}] CAUGHT bad output, sent back: {why}")
                raise ValueError(why)

        brief = header + f"--- logs of {system} ---\n" + "\n".join(lines)
        for attempt in range(1, WORKER_TRIES + 1):
            try:
                return ask(f"{case[0]}/{system}", "worker", brief, check)["findings"]
            except TRANSIENT as error:
                reasons[system] = f"{type(error).__name__}: {str(error)[:80]}" \
                    if not isinstance(error, subprocess.TimeoutExpired) else "TimeoutExpired"
                log(f"  worker[{system}] CAUGHT {reasons[system]} (attempt {attempt}/{WORKER_TRIES})")
                if attempt < WORKER_TRIES:
                    sleep(1)
            except Exception as error:  # a bug or bad data: trying again would not help
                reasons[system] = type(error).__name__
                log(f"  worker[{system}] CAUGHT {type(error).__name__}, not retried")
                break
        return None
    with ThreadPoolExecutor(len(SYSTEMS)) as pool:
        reports = dict(zip(SYSTEMS, pool.map(worker, SYSTEMS)))
    findings = {f"{system}-{i}": {"service": system, **f}
                for system, found in reports.items() for i, f in enumerate(found or [], 1)}
    missing = [system for system, found in reports.items() if found is None]
    log(f"  findings: {', '.join(findings) or 'none'}"
        + (f" | no report from: {', '.join(f'{s} ({reasons[s]})' for s in missing)}" if missing else ""))
    return header, findings, missing


def writers(cid, header, ask):
    def shown(findings):
        return "Findings:\n" + json.dumps(findings, indent=1)

    def write(findings, previous, failures):
        brief = header + shown(findings)
        if failures:
            brief += "\nYour previous report:\n" + json.dumps(previous, indent=1) + \
                     "\nIt failed these checks (sentence 0 is the first). Fix them:\n" + json.dumps(failures, indent=1)

        def check(out):
            if not isinstance(out["sentences"], list):
                raise ValueError("sentences must be a list")

        return ask(f"{cid}/aggregator", "aggregator", brief, check)["sentences"]

    def grade(sentences, findings):
        def check(out):
            if sorted(v["index"] for v in out["verdicts"]) != list(range(len(sentences))):
                raise ValueError(f"one verdict for each index 0 to {len(sentences) - 1}")

        brief = shown(findings) + "\nReport:\n" + json.dumps(
            [{"index": i, **s} for i, s in enumerate(sentences)], indent=1)
        return ask(f"{cid}/grader", "grader", brief, check)

    return write, grade


def live_ask(usage):
    from cli_backend import cli_model
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")

    def ask(who, role, brief, check):
        name, schema, system = ROLES[role]
        model = cli_model(system, [{"name": name, "description": name, "input_schema": schema}], MODEL, exe=exe)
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


def text_of(sentences):
    return "\n".join(f"{i}. {s['text']} [{', '.join(s['cites'])}]" for i, s in enumerate(sentences, 1))


def main():
    usage, out, results, pages = [], [], {}, ["# Trước và sau khi sửa\n"]
    ask = live_ask(usage)

    def log(line):
        print(line, flush=True)
        out.append(line)

    log(f"model={MODEL} max_revisions={MAX_REVISIONS}")
    for case in (c for c in CASES if c[0] in CHOSEN):
        cid = case[0]
        log(f"\n=== {cid}: {case[2]} ===")
        header, findings, missing = gather(case, ask, log)
        write, grade = writers(cid, header, ask)
        result = refine(findings, write, grade, log)
        runs = [(cid, result)]
        if cid == "c6":
            log(f"--- {cid} injected: a sentence with no support is added to the first draft on purpose ---")
            first = result["history"][0]["sentences"]
            deploy = next((k for k, f in findings.items() if "deploy" in f["log_line"]), next(iter(findings)))
            planted = first[:MAX_SENTENCES - 1] + [{"text": INJECTED, "cites": [deploy]}]
            runs.append((f"{cid}-injected", refine(findings, write, grade, log, draft=planted)))
        for name, r in runs:
            results[name] = {"findings": findings, "missing": missing, **r}
            log(f"RESULT {name}: status={r['status']} revisions={r['revisions']}")
            if r["revisions"]:
                pages.append(f"## {name}\n\nTrước:\n\n{text_of(r['history'][0]['sentences'])}\n\nLỗi:\n\n" + "\n".join(
                    f"- {f['criterion']}" + ("" if f["sentence"] is None else f", câu {f['sentence'] + 1}")
                    + f": {f['why']}" for f in r["history"][0]["failures"]) + f"\n\nSau ({r['status']}):\n\n"
                    + text_of(r["final"]) + "\n")

    first_pass = sum(not r["history"][0]["failures"] for n, r in results.items() if "injected" not in n)
    passed = sum(r["status"] == "passed" for n, r in results.items() if "injected" not in n)
    log(f"\nTOTAL (without the injected run): first draft passes {first_pass}/{len(CHOSEN)}, "
        f"after the loop {passed}/{len(CHOSEN)}, tokens {sum(n for _, n in usage)}")
    (HERE / "run.log").write_text("\n".join(out) + "\n", encoding="utf-8")
    (HERE / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    (HERE / "before_after.md").write_text("\n".join(pages), encoding="utf-8")


if __name__ == "__main__":
    main()
