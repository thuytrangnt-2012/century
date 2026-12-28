"""Trace one run of the a01 QA agent and classify what went wrong, from the trace alone."""
import json, sys, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from agent import Agent  # noqa: E402

# what a person expects for each test of the a01 suite
EXPECTED = {"test_login": {"locator_outdated"}, "test_discount": {"app_bug"},
            "test_products": {"api_error"}, "test_stock": {"network_timeout", "flaky"}}


class Trace:
    def __init__(self, label, meta, clock=time.monotonic):
        self.id, self.clock = uuid.uuid4().hex[:8], clock
        self.events = []
        self.add("start", label=label, **meta)

    def add(self, kind, **data):
        self.events.append({"trace_id": self.id, "seq": len(self.events) + 1, "kind": kind, **data})

    def save(self, folder=HERE):
        path = Path(folder) / f"trace-{self.events[0]['label']}-{self.id}.jsonl"
        path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.events), encoding="utf-8")
        return path


def traced_model(trace, model):
    def call(messages, max_tokens, timeout):
        started = trace.clock()
        ms = lambda: int((trace.clock() - started) * 1000)
        try:
            reply = model(messages, max_tokens, timeout)
        except Exception as error:
            trace.add("model", latency_ms=ms(), error=type(error).__name__)
            raise
        u = reply.usage
        trace.add("model", latency_ms=ms(), stop_reason=reply.stop_reason,
                  input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                  cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                  cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0)
        return reply

    return call


class TracedAgent(Agent):
    def __init__(self, trace, model, runner, limits, log=print, clock=time.monotonic):
        super().__init__(traced_model(trace, model), runner, limits, log, clock)
        self.trace = trace

    def run_tool(self, name, args):
        started = self.trace.clock()

        def record(**extra):
            self.trace.add("tool", name=name, args={k: str(v)[:200] for k, v in args.items()},
                           latency_ms=int((self.trace.clock() - started) * 1000), **extra)

        try:
            output = super().run_tool(name, args)
        except Exception as error:
            record(ok=False, error=f"{type(error).__name__}: {error}"[:200])
            raise
        record(ok=True, output_chars=len(output))
        return output

    def stop(self, reason, detail=""):
        detail = detail.split(": Command ")[0]  # a timeout message carries the whole command and local paths
        report = super().stop(reason, detail)
        self.trace.add("stop", reason=reason, detail=detail[:200], turns=report["turns"], tokens=report["tokens"],
                       token_limit=self.limits.max_tokens, seconds=report["seconds"],
                       verdicts={t: v["cause"] for t, v in report["verdicts"].items()},
                       without_verdict=report["without_verdict"])
        return report


def classify(events):
    """[(category, what happened)] for one trace. An empty list means nothing was found."""
    found, seen, looked = [], set(), set()
    for e in events:
        if e["kind"] == "tool" and e["ok"]:
            test = e["args"].get("test")
            if e["name"] != "submit_verdict":
                looked.add(test)
            elif test not in looked:
                found.append(("verdict_without_evidence", f"{test} judged before any tool looked at it"))
        if e["kind"] == "model" and "error" in e:
            category = "model_timeout" if "Timeout" in e["error"] else "api_error"
            found.append((category, f"model call failed with {e['error']} after {e['latency_ms']} ms"))
        elif e["kind"] == "tool":
            if not e["ok"]:
                found.append(("tool_rejected", f"{e['name']}: {e['error']}"))
            key = (e["name"], json.dumps(e["args"], sort_keys=True))
            if key in seen and e["name"] != "retry_test":
                found.append(("repeated_call", f"{e['name']} asked twice with {key[1]}"))
            seen.add(key)
        elif e["kind"] == "stop":
            if e["reason"] != "completed":
                found.append((f"stopped_{e['reason']}",
                              f"stopped after {e['turns']} turns; without verdict: {e['without_verdict']}"))
            if e["tokens"] > e["token_limit"]:
                found.append(("budget_overrun", f"used {e['tokens']} tokens with a limit of {e['token_limit']}"))
            for test, cause in e["verdicts"].items():
                if cause not in EXPECTED.get(test, set()):
                    found.append(("wrong_verdict", f"{test} judged {cause}, expected {sorted(EXPECTED.get(test, []))}"))
    return found


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]
