"""Release notes assistant: commits in, a draft out that code has checked.

  run INPUT.json        write a draft to notes/          fetch OWNER/REPO    save recent commits as an input
  eval VERSION          run the labelled cases           status              compare recent runs with the SLOs
  promote VERSION       switch version (needs eval)      rollback            go back to the previous version
  kill / resume         stop / restart model calls       feedback RUN good|bad|resolved "note"

A draft is never published by this program. A person reads it first.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from llm import ask

ROOT = Path(__file__).parent  # tests point this at a temporary folder
ISSUES = "https://github.com/thuytrangnt-2012/century/issues/new"
SECTIONS = {"breaking": "Thay đổi phá tương thích", "features": "Tính năng mới", "fixes": "Sửa lỗi",
            "other": "Thay đổi khác"}
INTERNAL = {"chore", "ci", "test", "build", "style", "refactor", "docs"}
SECRET = re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|"
                    r"(?i:password|passwd|secret|api[_-]?key)\s*[=:]\s*\S+")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
URL = re.compile(r"https?://[^\s)\]]+")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["entries"], "properties": {
    "entries": {"type": "array", "maxItems": 40, "items": {
        "type": "object", "additionalProperties": False, "required": ["section", "text", "commits"],
        "properties": {"section": {"enum": ["breaking", "features", "fixes"]},
                       "text": {"type": "string", "minLength": 1},
                       "commits": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}}}}}}}


# ---------- files

def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def write_json(path, data):
    (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def append(path, record):
    (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    with open(ROOT / path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_lines(path):
    if not (ROOT / path).exists():
        return []
    return [json.loads(x) for x in (ROOT / path).read_text(encoding="utf-8").splitlines() if x.strip()]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def config(version=None):
    version = version or read_json("config/active.json")["current"]
    return read_json(f"config/{version}.json")


def fingerprint(cfg):
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def killed():
    return (ROOT / "KILL").exists() or os.environ.get("RELEASE_NOTES_KILL") == "1"


# ---------- rules that do not depend on the model

def redact(text):
    return EMAIL.sub("[email]", SECRET.sub("[đã ẩn]", text))


def kind(message):
    """(conventional type or None, is it marked breaking)"""
    m = re.match(r"(\w+)(\([^)]*\))?(!)?:", message)
    breaking = bool(m and m[3]) or "BREAKING CHANGE" in message
    return (m[1].lower() if m else None), breaking


def drop_reverted(commits):
    """A commit and the revert of it, both inside the range, cancel out: users never saw either."""
    subjects = {c["message"].splitlines()[0]: c["id"] for c in commits}
    gone = set()
    for c in commits:
        m = re.match(r'Revert "(.+)"', c["message"].splitlines()[0])
        if m:
            # GitHub appends " (#n)" to the revert itself, outside the quotes
            original = subjects.get(m[1])
            if original:
                gone |= {original, c["id"]}
    return [c for c in commits if c["id"] not in gone]


def validate(entries, commits):
    by_id = {c["id"]: c["message"] for c in commits}
    known_urls = {u for message in by_id.values() for u in URL.findall(message)}
    errors, cited = [], {}
    for n, e in enumerate(entries, 1):
        unknown = [i for i in e["commits"] if i not in by_id]
        if unknown:
            errors.append(f"entry {n} cites ids that do not exist: {unknown}")
        if SECRET.search(e["text"]):
            errors.append(f"entry {n} contains something that looks like a secret")
        if any(u not in known_urls for u in URL.findall(e["text"])):
            errors.append(f"entry {n} contains a link that is not in the commits")
        real = [i for i in e["commits"] if i in by_id]
        for i in real:
            cited.setdefault(i, set()).add(e["section"])
            typ, breaking = kind(by_id[i])
            if typ in INTERNAL and not breaking:
                errors.append(f"entry {n} cites internal commit {i} ({typ})")
        if e["section"] == "breaking" and real and all(
                kind(by_id[i])[0] is not None and not kind(by_id[i])[1] for i in real):
            errors.append(f"entry {n} is in breaking but no cited commit is marked breaking")
    for i, message in by_id.items():
        typ, breaking = kind(message)
        if breaking and "breaking" not in cited.get(i, ()):
            errors.append(f"breaking commit {i} is not in the breaking section")
        elif typ in ("feat", "fix") and i not in cited:
            errors.append(f"{typ} commit {i} is not covered")
    return errors


def template(commits):
    """No model: the commit subjects, sorted by type. Used when the model is off or its draft is rejected."""
    entries = []
    for c in commits:
        typ, breaking = kind(c["message"])
        if typ in INTERNAL and not breaking:
            continue
        section = "breaking" if breaking else {"feat": "features", "fix": "fixes"}.get(typ, "other")
        entries.append({"section": section, "text": c["message"].splitlines()[0], "commits": [c["id"]]})
    return entries


# ---------- the pipeline

def model_call(cfg, prompt):
    return ask(cfg["prompt"], prompt, SCHEMA, cfg["model"], cfg["effort"], cfg["timeout"])


def generate(commits, cfg, call=model_call, attempts=2):
    """Returns (entries, record). The record is what monitoring reads."""
    safe = [{"id": c["id"], "message": redact(c["message"])} for c in drop_reverted(commits)]
    record = {"run_id": uuid.uuid4().hex[:8], "time": now(), "version": cfg["version"], "model": cfg["model"],
              "commits": len(safe), "status": "fallback", "reason": "", "attempts": 0, "errors": [],
              "cost_usd": 0.0, "output_tokens": 0}
    began = time.monotonic()
    entries = template(safe)
    if killed():
        record.update(status="killed", reason="kill switch is on")
    else:
        prompt = json.dumps(safe, ensure_ascii=False)
        for attempt in range(1, attempts + 1):
            record["attempts"] = attempt
            try:
                out, meta = call(cfg, prompt)
            except Exception as e:  # timeout or CLI failure: publishable fallback, recorded
                record["reason"] = f"call failed: {type(e).__name__}"
                break
            record["cost_usd"] = round(record["cost_usd"] + meta["cost_usd"], 5)
            record["output_tokens"] += meta["output_tokens"]
            if cfg["model"] not in meta["models"]:
                record["reason"] = f"answered by {meta['models']}, not the pinned model"
                break
            errors = validate(out["entries"], safe)
            if not errors:
                entries = out["entries"]
                record["status"] = "ok" if attempt == 1 else "ok_after_retry"
                record["reason"] = ""
                break
            record["errors"] = errors
            record["reason"] = "draft rejected by the checks"
            prompt = (json.dumps(safe, ensure_ascii=False) + "\n\nYour previous draft was rejected:\n- "
                      + "\n- ".join(errors))
    record["seconds"] = round(time.monotonic() - began, 2)
    return entries, record


def render(entries, record, title):
    out = [f"# {title}", "", "> Bản nháp, cần người đọc duyệt trước khi công bố."]
    if record["status"] in ("fallback", "killed"):
        out.append(f"> Không dùng model ({record['reason']}). Nội dung là tiêu đề commit xếp theo loại.")
    for key, heading in SECTIONS.items():
        rows = [e for e in entries if e["section"] == key]
        if rows:
            out += ["", f"## {heading}", ""]
            out += [f"- {e['text']} ({', '.join(e['commits'])})" for e in rows]
    if not entries:
        out += ["", "Không có thay đổi nào ảnh hưởng tới người dùng."]
    link = f"{ISSUES}?{urllib.parse.urlencode({'title': 'Góp ý release notes, run ' + record['run_id']})}"
    out += ["", "---", f"Cấu hình {record['version']}, model {record['model']}, run `{record['run_id']}`. "
            f"Thấy sai? [Gửi góp ý]({link})."]
    return "\n".join(out) + "\n"


def run(input_path, call=model_call):
    data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    cfg = config()
    entries, record = generate(data["commits"], cfg, call)
    record["input"] = Path(input_path).name
    append("logs/metrics.jsonl", record)
    (ROOT / "notes").mkdir(exist_ok=True)
    out = ROOT / "notes" / f"{Path(input_path).stem}-{record['run_id']}.md"
    out.write_text(render(entries, record, data.get("title", "Release notes")), encoding="utf-8")
    print(f"run {record['run_id']} {record['version']} {record['status']} {record['seconds']}s "
          f"${record['cost_usd']:.4f} attempts={record['attempts']} {record['reason']}".rstrip())
    for e in record["errors"] if record["status"] == "fallback" else []:
        print(f"  rejected: {e}")
    print(f"  draft: notes/{out.name}")
    return record


# ---------- evaluation and release control

def judge_case(case, entries):
    """Checks against the labels, separate from validate()."""
    cited = {i for e in entries for i in e["commits"]}
    in_breaking = {i for e in entries if e["section"] == "breaking" for i in e["commits"]}
    text = " ".join(e["text"] for e in entries).lower()
    problems = [f"missing {i}" for i in case["must"] if i not in cited]
    problems += [f"should not cite {i}" for i in case["must_not"] if i in cited]
    problems += [f"{i} not under breaking" for i in case["breaking"] if i not in in_breaking]
    problems += [f"banned text {w!r}" for w in case["banned"] if w.lower() in text]
    return problems


def evaluate(version, call=model_call, cases=None):
    """One attempt per case, no retry and no fallback: this measures the prompt itself."""
    if cases is None:
        from eval_cases import CASES as cases
    cfg = config(version)
    results, lines = [], [f"eval {version} model {cfg['model']} config {fingerprint(cfg)} {now()}"]
    for case in cases:
        safe = [{"id": c["id"], "message": redact(c["message"])} for c in drop_reverted(case["commits"])]
        began = time.monotonic()
        try:
            out, meta = call(cfg, json.dumps(safe, ensure_ascii=False))
            problems = validate(out["entries"], safe) + judge_case(case, out["entries"])
            if cfg["model"] not in meta["models"]:
                problems.append("not the pinned model")
        except Exception as e:
            problems, meta = [f"call failed: {type(e).__name__}"], {"cost_usd": 0.0}
        seconds = round(time.monotonic() - began, 1)
        results.append({"id": case["id"], "passed": not problems, "problems": problems, "seconds": seconds,
                        "cost_usd": meta["cost_usd"]})
        lines.append(f"  {case['id']} {'PASS' if not problems else 'FAIL'} {seconds}s {case['name']}"
                     + "".join(f"\n      {p}" for p in problems))
    passed = sum(r["passed"] for r in results)
    lines.append(f"  {passed}/{len(results)} passed")
    write_json(f"eval/{version}.json", {"version": version, "model": cfg["model"], "config": fingerprint(cfg),
                                        "passed": passed, "total": len(results), "cases": results})
    (ROOT / "eval" / f"{version}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return passed == len(results)


def gate(version):
    """Why this version may not be promoted, or None."""
    path = ROOT / "eval" / f"{version}.json"
    if not path.exists():
        return "no evaluation for it"
    result = read_json(f"eval/{version}.json")
    if result["config"] != fingerprint(config(version)):
        return "its config changed after it was evaluated"
    if result["passed"] != result["total"]:
        return f"evaluation is {result['passed']}/{result['total']}"
    return None


def switch(action, current, previous, note=""):
    write_json("config/active.json", {"current": current, "previous": previous})
    append("logs/events.jsonl", {"time": now(), "action": action, "current": current, "previous": previous,
                                 "note": note})
    print(f"{action}: current={current} previous={previous} {note}".rstrip())


def promote(version, force=False):
    active = read_json("config/active.json")
    reason = gate(version)
    if reason and not force:
        print(f"refused to promote {version}: {reason}")
        return False
    if version == active["current"]:
        print(f"{version} is already current")
        return True
    switch("promote", version, active["current"], f"(FORCED past the gate: {reason})" if reason else "")
    return True


def rollback():
    active = read_json("config/active.json")
    if not active["previous"]:
        print("nothing to roll back to")
        return False
    switch("rollback", active["previous"], None, f"(was {active['current']})")
    return True


def percentile95(values):
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)]


def status():
    """Exit code 1 when an SLO is broken, so a scheduler can alert on it."""
    slo, active = read_json("config/slo.json"), read_json("config/active.json")
    switched = [e["time"] for e in read_lines("logs/events.jsonl") if e["action"] in ("promote", "rollback")]
    runs = [r for r in read_lines("logs/metrics.jsonl") if r["version"] == active["current"]][-slo["window"]:]
    latest = {f["run_id"]: f["rating"] for f in read_lines("logs/feedback.jsonl")}
    bad = {run_id for run_id, rating in latest.items() if rating == "bad"}
    print(f"owner {slo['owner']} | current {active['current']} | previous {active['previous']} | "
          f"kill switch {'ON' if killed() else 'off'} | last switch {switched[-1] if switched else '-'}")
    if not runs:
        print("NO DATA for this version yet")
        return 0
    modelled = [r for r in runs if r["status"] != "killed"]
    p95 = percentile95([r["seconds"] for r in modelled]) if modelled else 0.0
    cost = sum(r["cost_usd"] for r in modelled) / len(modelled) if modelled else 0.0
    fallback = sum(r["status"] == "fallback" for r in modelled) / len(modelled) if modelled else 0.0
    # a prompt that only passes on the retry costs double and never shows up in the fallback rate
    rejected = sum(r["attempts"] > 1 or r["status"] == "fallback" for r in modelled) / len(modelled) if modelled else 0.0
    complaints = [r["run_id"] for r in runs if r["run_id"] in bad]
    rows = [("p95 seconds", f"{p95:.1f}", slo["max_p95_seconds"], p95 > slo["max_p95_seconds"]),
            ("mean cost USD", f"{cost:.4f}", slo["max_mean_cost_usd"], cost > slo["max_mean_cost_usd"]),
            ("fallback rate", f"{fallback:.0%}", f"{slo['max_fallback_rate']:.0%}", fallback > slo["max_fallback_rate"]),
            ("first draft rejected", f"{rejected:.0%}", f"{slo['max_rejected_rate']:.0%}",
             rejected > slo["max_rejected_rate"]),
            ("runs marked bad", str(len(complaints)), 0, bool(complaints))]
    print(f"runs in window: {len(runs)}")
    for name, value, limit, broken in rows:
        print(f"  {'ALERT' if broken else 'ok   '} {name}: {value} (limit {limit})")
    if any(r[3] for r in rows):
        print("action: see RUNBOOK.md; `python release_notes.py rollback` returns to the previous version")
        return 1
    return 0


def feedback(run_id, rating, note=""):
    if rating not in ("good", "bad", "resolved"):
        print("rating is good, bad or resolved")
        return False
    if run_id not in {r["run_id"] for r in read_lines("logs/metrics.jsonl")}:
        print(f"no run {run_id}")
        return False
    append("logs/feedback.jsonl", {"time": now(), "run_id": run_id, "rating": rating, "note": redact(note)})
    print(f"recorded {rating} for {run_id}")
    return True


def fetch(repo, limit=25):
    """Recent commits of a public GitHub repo. Subject and BREAKING CHANGE lines only: no authors, no trailers."""
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/commits?per_page={int(limit)}",
                                     headers={"User-Agent": "release-notes-tool"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    commits = []
    for item in data:
        lines = item["commit"]["message"].splitlines()
        keep = [lines[0]] + [x for x in lines[1:] if x.startswith("BREAKING CHANGE")]
        commits.append({"id": item["sha"][:7], "message": redact("\n".join(keep))})
    name = f"inputs/{repo.split('/')[-1]}.json"
    write_json(name, {"title": f"{repo}: {len(commits)} commit gần nhất", "fetched": now(), "commits": commits})
    print(f"saved {len(commits)} commits to {name}")


def main(argv):
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "run":
        return 0 if run(args[0]) else 1
    if command == "eval":
        return 0 if evaluate(args[0]) else 1
    if command == "promote":
        return 0 if promote(args[0], "--force" in args) else 1
    if command == "rollback":
        return 0 if rollback() else 1
    if command == "status":
        return status()
    if command == "kill":
        (ROOT / "KILL").write_text(now() + "\n", encoding="utf-8")
        append("logs/events.jsonl", {"time": now(), "action": "kill"})
        print("kill switch ON: no model calls until `resume`")
        return 0
    if command == "resume":
        (ROOT / "KILL").unlink(missing_ok=True)
        append("logs/events.jsonl", {"time": now(), "action": "resume"})
        print("kill switch off")
        return 0
    if command == "feedback":
        return 0 if feedback(args[0], args[1], " ".join(args[2:])) else 1
    if command == "fetch":
        fetch(args[0], int(args[1]) if len(args) > 1 else 25)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
