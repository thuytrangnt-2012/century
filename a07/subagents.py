"""A main agent that can only delegate. Each subagent gets its own fresh context, few tools and a fixed output.

python subagents.py          run with the real model; writes delegation.log and result.json
"""
import json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from cli_backend import cli_model, transcript  # noqa: E402

from logs import CASES, lines_of  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
AGENTS = json.loads((HERE / "agents.json").read_text(encoding="utf-8"))
TEXT, NUMBER = {"type": "string"}, {"type": "integer"}


def schema(name, description, **properties):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": properties, "required": list(properties),
                             "additionalProperties": False}}


def enum(values):
    return {"type": "string", "enum": values}


OUT = AGENTS["log_reader"]["output"]
SCHEMAS = {s["name"]: s for s in [
    schema("delegate", "Hand one job to a subagent. agent is log_reader (task = a test name) or reporter (task = all).",
           agent=enum(["log_reader", "reporter"]), task=TEXT),
    schema("finish", "End with a short summary for the user.", summary=TEXT),
    schema("search_log", "Lines of your log that contain the text, with line numbers (at most 20).", text=TEXT),
    schema("read_lines", "Lines start..end of your log (at most 30).", start=NUMBER, end=NUMBER),
    schema("submit_result", "Return your finding.", cause=enum(OUT["cause"]), line=NUMBER, quote=TEXT,
           explanation=TEXT, confidence=enum(OUT["confidence"])),
    schema("submit_report", "Return the grouped report.",
           groups={"type": "array", "items": {"type": "object", "required": ["root_cause", "tests"], "properties": {
               "root_cause": TEXT, "tests": {"type": "array", "items": TEXT}}}},
           first_action=TEXT),
]}


def tools_of(agent):
    return [SCHEMAS[n] for n in AGENTS[agent]["tools"]]


class Run:
    def __init__(self, models, log=print, clock=time.monotonic):
        """models[agent](messages, max_tokens, timeout) -> reply."""
        self.models, self.print, self.clock = models, log, clock
        self.started, self.lock, self.results, self.report, self.main_context = clock(), threading.Lock(), {}, None, 0

    def log(self, who, text):
        with self.lock:
            self.print(f"{self.clock() - self.started:6.1f}s [{who}] {text}")

    def loop(self, agent, who, first_message, handle):
        """One agent with its own messages. handle(calls) -> (tool results, value when finished else None)."""
        messages = [{"role": "user", "content": first_message}]
        for _ in range(AGENTS[agent]["max_turns"]):
            if agent == "main":
                self.main_context = max(self.main_context, len(transcript(messages)))
            reply = self.models[agent](messages, 4000, 180)
            calls = [b for b in reply.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": reply.content})
            if not calls:
                messages.append({"role": "user", "content": "Use your tools; finish by submitting."})
                continue
            answers, value = handle(calls)
            if value is not None:
                return value
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": c.id, "content": out, "is_error": bad}
                for c, (out, bad) in zip(calls, answers)]})
        raise RuntimeError(f"{who} did not finish within {AGENTS[agent]['max_turns']} turns")

    def checked(self, agent, call):
        """Only this agent's tools, with exactly the declared arguments."""
        if call.name not in AGENTS[agent]["tools"]:
            raise ValueError(f"{call.name} is not a tool of {agent}")
        shape = SCHEMAS[call.name]["input_schema"]
        if set(call.input) != set(shape["required"]):
            raise ValueError(f"{call.name} needs exactly: {shape['required']}")
        for key, rule in shape["properties"].items():
            value, kind = call.input[key], {"string": str, "integer": int, "array": list}[rule["type"]]
            if not isinstance(value, kind) or ("enum" in rule and value not in rule["enum"]):
                raise ValueError(f"{key} has a wrong value: {value!r}")
        return call.input

    # ---------- subagents ----------
    def log_reader(self, test):
        lines, who = lines_of(test), f"log_reader {test}"

        def handle(calls):
            answers = []
            for call in calls:
                try:
                    a = self.checked("log_reader", call)
                    if call.name == "search_log":
                        hits = [f"{i}: {l}" for i, l in enumerate(lines, 1) if a["text"].lower() in l.lower()][:20]
                        out = "\n".join(hits) or "no line contains that"
                    elif call.name == "read_lines":
                        start = max(1, a["start"])
                        out = "\n".join(f"{i}: {lines[i - 1]}"
                                        for i in range(start, min(a["end"], start + 29, len(lines)) + 1))
                    else:
                        if not (1 <= a["line"] <= len(lines) and a["quote"].strip()
                                and a["quote"].strip() in lines[a["line"] - 1]):
                            raise ValueError("quote is not on that line of the log")
                        self.log(who, "submit_result accepted")
                        return [], {"test": test, **a}
                    self.log(who, f"{call.name} {json.dumps(a)} -> {len(out.splitlines())} lines")
                    answers.append((out, False))
                except ValueError as error:
                    self.log(who, f"{call.name} REJECTED: {error}")
                    answers.append((str(error), True))
            return answers, None

        brief = f"Test {test} failed. Its log has {len(lines)} lines. Find the cause."
        self.log(who, f"START with its own context: {brief!r}")
        result = self.loop("log_reader", who, brief, handle)
        self.log(who, "RETURN " + json.dumps(result))
        return result

    def reporter(self):
        def handle(calls):
            answers = []
            for call in calls:
                try:
                    a = self.checked("reporter", call)
                    named = [t for g in a["groups"] for t in g["tests"]]
                    if sorted(named) != sorted(self.results):
                        raise ValueError(f"every test exactly once: {sorted(self.results)}")
                    return [], a
                except (ValueError, KeyError, TypeError) as error:
                    self.log("reporter", f"REJECTED: {error}")
                    answers.append((str(error), True))
            return answers, None

        brief = "Results:\n" + json.dumps(list(self.results.values()))
        self.log("reporter", f"START with the {len(self.results)} results only ({len(brief)} chars, no logs)")
        result = self.loop("reporter", "reporter", brief, handle)
        self.log("reporter", "RETURN " + json.dumps(result))
        return result

    # ---------- main agent ----------
    def delegate_batch(self, calls):
        """Independent jobs run together; a job that needs others' results runs after them."""
        answers, independent, waiting = {}, [], []
        for index, call in enumerate(calls):
            try:
                a = self.checked("main", call)
                if a["agent"] == "log_reader":
                    if a["task"] not in CASES:
                        raise ValueError(f"unknown test. Tests: {', '.join(CASES)}")
                    if a["task"] in self.results or a["task"] in (t for _, t in independent):
                        raise ValueError(f"{a['task']} is already delegated")
                    independent.append((index, a["task"]))
                else:
                    waiting.append(index)
            except ValueError as error:
                answers[index] = (str(error), True)
        if independent:
            self.log("main", f"DELEGATE {len(independent)} independent log_reader jobs in parallel: "
                     + ", ".join(t for _, t in independent))
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures = [(i, t, pool.submit(self.log_reader, t)) for i, t in independent]
                for index, test, future in futures:
                    try:
                        self.results[test] = future.result()
                        answers[index] = (json.dumps(self.results[test]), False)
                    except Exception as error:  # one failed subagent does not take the others down
                        self.log("main", f"{test} failed: {error}")
                        answers[index] = (f"subagent failed: {error}", True)
        for index in waiting:
            missing = [t for t in CASES if t not in self.results]
            if missing:
                self.log("main", f"reporter refused: it needs results for {', '.join(missing)}")
                answers[index] = (f"reporter needs every result first; missing: {', '.join(missing)}", True)
                continue
            self.log("main", "DELEGATE reporter (depends on all log_reader results, so it runs after them)")
            try:
                self.report = self.report or self.reporter()
                answers[index] = (json.dumps(self.report), False)
            except Exception as error:
                answers[index] = (f"subagent failed: {error}", True)
        return [answers[i] for i in range(len(calls))]

    def main(self):
        def handle(calls):
            for call in calls:
                if call.name == "finish" and self.report and len(calls) == 1:
                    return [], self.checked("main", call)["summary"]
            delegations = [c for c in calls if c.name == "delegate"]
            done = dict(zip((c.id for c in delegations), self.delegate_batch(delegations)))
            return [done.get(c.id, ("finish comes alone, after the reporter has returned", True)) for c in calls], None

        brief = "These tests failed: " + ", ".join(CASES) + ". Find out why and what to fix first."
        self.log("main", f"task: {brief}")
        summary = self.loop("main", "main", brief, handle)
        self.log("main", f"FINISH {summary}")
        return summary


def main():
    models = {name: cli_model(spec["system"], tools_of(name), MODEL) for name, spec in AGENTS.items()}
    lines = []

    def log(line):
        print(line, flush=True)
        lines.append(line)

    run = Run(models, log)
    try:
        summary = run.main()
    finally:
        (HERE / "delegation.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    correct = {t: r["cause"] == CASES[t][0] for t, r in run.results.items()}
    total = sum(len("\n".join(lines_of(t))) for t in CASES)
    log(f"correct causes: {sum(correct.values())}/{len(CASES)} | logs: {total} chars | "
        f"largest context of the main agent: {run.main_context} chars")
    (HERE / "delegation.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "result.json").write_text(json.dumps(
        {"model": MODEL, "results": run.results, "report": run.report, "summary": summary, "correct": correct},
        indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
