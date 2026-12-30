"""Offline checks: no model, no network."""
import json, tempfile
from types import SimpleNamespace as NS

import anthropic, httpx2 as httpx

import effort_sweep, memory, planner, strict_tools, tool_accuracy

passed = total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


def raises(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


print("== effort sweep")
answer = {"service": "queue", "cause": "memory_leak", "evidence": ["[queue] heap 98%"]}
check("a quote that is not in the logs is not accepted", effort_sweep.audited(answer, "[queue] ok") is None)
check("a quoted log line is accepted",
      effort_sweep.audited(answer, "x\n[queue] heap 98%") == {"service": "queue", "cause": "memory_leak"})
rows = [{"effort": e, "ok": ok} for e, ok in [("low", False), ("medium", True), ("high", True)]]
check("picks the lowest effort with the best accuracy", effort_sweep.choose(rows) == "medium")

print("== tool set")
names = {t["name"] for t in tool_accuracy.tools()}
check("every label is a real tool or 'none'", {e for _, e in tool_accuracy.CASES} <= names | {"none"})

print("== strict tools")
TOOL = {"name": "get_issue_status", "description": "d",
        "input_schema": {"type": "object", "properties": {"issue_id": {"type": "string"}}}}
check("strict closes the schema", strict_tools.strict(TOOL)["input_schema"]["additionalProperties"] is False)
check("forced choice is refused for claude-opus-5-5",
      raises(lambda: strict_tools.request("claude-opus-5-5", [], [TOOL], "any")))

sent = []


def server(replies):
    queue = list(replies)

    def handle(req):
        sent.append(json.loads(req.content))
        stop, content = queue.pop(0)
        return httpx.Response(200, json={"id": "m", "type": "message", "role": "assistant", "model": "x",
                                         "content": content, "stop_reason": stop, "stop_sequence": None,
                                         "usage": {"input_tokens": 1, "output_tokens": 1}})

    return anthropic.Anthropic(api_key="offline-test", http_client=httpx.Client(transport=httpx.MockTransport(handle)))


USE = [{"type": "tool_use", "id": "t1", "name": "get_issue_status", "input": {"issue_id": "QA-1"}}]
TEXT = [{"type": "text", "text": "hm"}]
ask = lambda replies, **kw: strict_tools.next_call(server(replies), "claude-sonnet-5-6",
                                                   [{"role": "user", "content": "q"}], [TOOL], **kw)
check("a valid call is returned", ask([("tool_use", USE)])[0] == "tool_use")
check("the SDK really sends auto + strict",
      sent[-1]["tool_choice"] == {"type": "auto"} and sent[-1]["tools"][0]["strict"] is True)
check("schema_enforcement_failed is discarded and retried once",
      ask([("schema_enforcement_failed", USE), ("tool_use", USE)])[0] == "tool_use")
check("a wrong input is not run",
      ask([("tool_use", [{**USE[0], "input": {"issue_id": 1}}])]) == ("bad_input", []))
before = len(sent)
check("expected tool missing: one nudge, then give up",
      ask([("end_turn", TEXT), ("end_turn", TEXT)], expect_tool=True) == ("no_tool", []) and len(sent) - before == 2)

print("== planner")
step = {"id": "1", "file": "a.json", "instruction": "x", "check": "json_has_keys", "arg": "n"}
good = lambda s, f: {**f, s.file: '{"n": 1}'}
quiet = lambda *_: None
check("a step without done_when is rejected", raises(lambda: planner.typed({"steps": [{**step, "arg": " "}]}, {})))
check("a done_when already true is rejected", raises(lambda: planner.typed({"steps": [step]}, {"a.json": '{"n":0}'})))
lost = iter([False, True])
out = planner.run("g", {}, lambda *_: {"steps": [step]},
                  lambda s, f: good(s, f) if next(lost) else f, quiet)
check("a failed step is replanned and then completes", out["status"] == "completed" and out["replans"] == 1)
out = planner.run("g", {}, lambda *_: {"steps": [step]}, lambda s, f: f, quiet)
check("replans are limited", out["status"] == "failed" and out["replans"] == planner.MAX_REPLANS)

print("== memory")
with tempfile.TemporaryDirectory() as root:
    a, b = memory.Memory(root, "an"), memory.Memory(root, "binh")
    check("save keeps source and date", a.save("env", "staging", "said so") == "saved"
          and {"source", "date"} <= set(a.load()["env"]))
    check("same key updates, does not append", a.save("env", "uat", "said so") == "updated" and len(a.load()) == 1)
    check("a password is refused", a.save("login", "password is x", "said so").startswith("refused"))
    check("another user sees nothing", b.search("env") == {})
    check("user id cannot escape the folder", raises(lambda: memory.Memory(root, "../an")))
    check("the model cannot choose the user", all("user" not in t["input"] for t in memory.TOOLS))

print(f"{passed}/{total} passed")
raise SystemExit(passed != total)
