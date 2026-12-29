"""Trace how the harness finds, selects and loads a skill, and where each failure shows up in the log.

Each case is one headless run of the harness CLI in a throwaway folder. Writes trace.log and results.json.
The three questions are answered from the event stream only, never from what the model says about itself.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
EXE = shutil.which("claude") or str(Path.home() / ".local/bin/claude.exe")
MODEL = "claude-sonnet-5-6"
NAME = "review-code-checklist"
SKILL = HERE / "skill" / NAME
MARK_BODY = "Read the whole diff before commenting"   # only in the body of SKILL.md
MARK_EXTRA = "off-by-one, error handling"             # only in references/checklist.md
REVIEW = 'Review this diff:\n+ def get_user(id):\n+     return db.query("SELECT * FROM users WHERE id = " + id)'
OTHER = "In two sentences, what is a closure in Python?"

# id, what is set up, request, tools, deny rules, expected (found, selected, loaded, extra file read)
CASES = [
    ("S0", "không có skill (mốc so sánh)", REVIEW, "Skill,Read", [], (False, False, False, False)),
    ("S1", "skill đúng, yêu cầu khớp mô tả", REVIEW, "Skill,Read", [], (True, True, True, True)),
    ("S2", "skill đúng, yêu cầu không liên quan", OTHER, "Skill,Read", [], (True, False, False, False)),
    ("F1", "lỗi: đặt skill sai thư mục", REVIEW, "Skill,Read", [], (False, False, False, False)),
    ("F2", "lỗi: mô tả quá mơ hồ", REVIEW, "Skill,Read", [], (True, False, False, False)),
    ("F3", "lỗi: thiếu file references/checklist.md", REVIEW, "Skill,Read", [], (True, True, True, False)),
    ("F4", "lỗi: quyền cấm dùng skill", REVIEW, "Skill,Read", [f"Skill({NAME})"], (True, True, False, False)),
]


def sandbox(case_id):
    d = Path(tempfile.mkdtemp(prefix="h02-"))
    settings = d / ".claude" / "settings.json"
    settings.parent.mkdir()
    if case_id != "S0":
        place = d / ("skills" if case_id == "F1" else ".claude/skills") / NAME
        shutil.copytree(SKILL, place)
        if case_id == "F2":
            text = (place / "SKILL.md").read_text(encoding="utf-8").splitlines()
            text = ["description: Internal helper notes." if x.startswith("description:") else x for x in text]
            (place / "SKILL.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        if case_id == "F3":
            (place / "references" / "checklist.md").unlink()
    return d, settings


def flat(content):
    if isinstance(content, str):
        return content
    return "\n".join(x.get("text", "") or flat(x.get("content", "")) for x in content or [] if isinstance(x, dict))


def run(case):
    case_id, title, request, tools, deny, expected = case
    d, settings = sandbox(case_id)
    settings.write_text(json.dumps({"permissions": {"allow": ["Read(./**)", "Skill"], "deny": deny}}), encoding="utf-8")
    command = [EXE, "-p", "--output-format", "stream-json", "--verbose", "--model", MODEL, "--tools", tools,
               "--setting-sources", "project", "--settings", str(settings), "--strict-mcp-config",
               "--permission-mode", "default", "--no-session-persistence", "--max-turns", "6"]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    done = subprocess.run(command, input=request, capture_output=True, text=True, encoding="utf-8",
                          timeout=240, cwd=d, env=env)
    events = [json.loads(x) for x in done.stdout.splitlines() if x.startswith("{")]
    if "--raw" in sys.argv:
        for e in events:
            print(json.dumps(e, ensure_ascii=False)[:600])
    listed, calls, results, injected, context, end, answer = [], [], {}, "", {}, "no result", ""
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "init":
            listed = e.get("skills", [])
        if e.get("type") == "result":
            end, answer = e.get("subtype"), e.get("result") or ""
        message = e.get("message") if isinstance(e.get("message"), dict) else {}
        usage = message.get("usage")
        if usage:
            context[message.get("id")] = sum(usage.get(k, 0) or 0 for k in
                          ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        content = message.get("content")
        if e.get("type") == "user" and isinstance(content, str):
            injected += content
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                calls.append({"id": block["id"], "tool": block["name"], "input": block["input"]})
            elif block.get("type") == "tool_result":
                results[block["tool_use_id"]] = {"error": bool(block.get("is_error")),
                                                 "text": flat(block.get("content"))}
            elif block.get("type") == "text" and e.get("type") == "user":
                injected += block["text"]
    found = NAME in listed
    skill_calls = [c for c in calls if c["tool"] == "Skill" and c["input"].get("skill") == NAME]
    selected = bool(skill_calls)
    everything = injected + "".join(r["text"] for r in results.values())
    loaded = MARK_BODY in everything
    extra = MARK_EXTRA in everything
    steps = [{"tool": c["tool"], "input": c["input"], "error": results.get(c["id"], {}).get("error"),
              "result": results.get(c["id"], {}).get("text", "")[:160]} for c in calls]
    record = {"id": case_id, "title": title, "found": found, "selected": selected, "loaded": loaded,
              "extra_file_read": extra, "context_tokens_per_call": list(context.values()), "answer": answer, "steps": steps, "end": end,
              "passed": (found, selected, loaded, extra) == expected}
    text = json.dumps(record, ensure_ascii=False).replace("\\\\", "/")
    for form in (str(d), str(d).replace("\\", "/")):
        text = text.replace(form, "<sandbox>")
    shutil.rmtree(d, ignore_errors=True)
    return json.loads(text)


def yn(v):
    return "có" if v else "KHÔNG"


def show(r):
    lines = [f"== {r['id']} {r['title']} | {'PASS' if r['passed'] else 'FAIL'}",
             f"   [1] tìm thấy (có trong danh sách skill lúc khởi động): {yn(r['found'])}",
             f"   [2] được chọn (model gọi tool Skill): {yn(r['selected'])}",
             f"   [3] được nạp (nội dung SKILL.md vào ngữ cảnh): {yn(r['loaded'])}",
             f"       file phụ references/checklist.md được đọc: {yn(r['extra_file_read'])}"]
    for s in r["steps"]:
        state = "LỖI" if s["error"] else "ok"
        lines.append(f"       {s['tool']} {json.dumps(s['input'], ensure_ascii=False)[:120]} -> {state}: {s['result'][:110]!r}")
    lines.append(f"   ngữ cảnh mỗi lần gọi model (token): {r['context_tokens_per_call']}; kết thúc: {r['end']}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    records, lines = [], [f"model {MODEL}"]
    for case in CASES:
        if only and case[0] not in only:
            continue
        records.append(run(case))
        lines.append(show(records[-1]))
        print(lines[-1], flush=True)
    lines.append(f"{sum(r['passed'] for r in records)}/{len(records)} đúng mong đợi")
    print(lines[-1])
    if not only:
        (HERE / "trace.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
        (HERE / "results.json").write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
