"""Offline checks with a fake model, in a temporary copy of the project. Writes checks.log."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import release_notes as rn

HERE = Path(__file__).parent
passed = total = 0
lines = []


def say(text):
    print(text, flush=True)
    lines.append(text)


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    say(("PASS " if ok else "FAIL ") + name)


def quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def entry(section, ids, text="thay đổi"):
    return {"section": section, "commits": ids, "text": text}


def fake(*drafts, models=("claude-sonnet-5-6",)):
    """Each call returns the next draft; an exception instance is raised instead."""
    queue = list(drafts)

    def call(cfg, prompt):
        call.prompts.append(prompt)
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return {"entries": item}, {"cost_usd": 0.01, "output_tokens": 5, "models": list(models)}

    call.prompts = []
    return call


COMMITS = [{"id": "a1", "message": "feat: add search"}, {"id": "a2", "message": "fix!: rename the id field"},
           {"id": "a3", "message": "chore: bump deps"}]
GOOD = [entry("features", ["a1"]), entry("breaking", ["a2"])]

tmp = Path(tempfile.mkdtemp())
shutil.copytree(HERE / "config", tmp / "config")
rn.ROOT = tmp
rn.write_json("config/active.json", {"current": "v2", "previous": None})
cfg = rn.config("v2")
(tmp / "in.json").write_text(json.dumps({"commits": COMMITS}), encoding="utf-8")

say("== the checks on a draft")
check("a correct draft passes", rn.validate(GOOD, COMMITS) == [])
check("an invented commit id is rejected", any("do not exist" in e for e in rn.validate(GOOD + [entry("fixes", ["zz"])], COMMITS)))
check("a missing fix or feature is rejected", any("not covered" in e for e in rn.validate(GOOD[1:], COMMITS)))
check("a breaking commit listed as a plain fix is rejected",
      any("breaking section" in e for e in rn.validate([GOOD[0], entry("fixes", ["a2"])], COMMITS)))
check("internal work is rejected", any("internal" in e for e in rn.validate(GOOD + [entry("fixes", ["a3"])], COMMITS)))
check("a link that no commit contains is rejected",
      any("link" in e for e in rn.validate([entry("features", ["a1"], "xem https://evil.example/x"), GOOD[1]], COMMITS)))

reverted = [{"id": "r1", "message": "feat: add alias (#1)"},
            {"id": "r2", "message": 'Revert "feat: add alias (#1)" (#2)'},
            {"id": "r3", "message": "fix: a bug"}]
check("a feature and its revert cancel out", [c["id"] for c in rn.drop_reverted(reverted)] == ["r3"])
check("a revert of something released earlier stays", len(rn.drop_reverted(reverted[1:])) == 2)

say("== retry, fallback, pinned model")
_, record = rn.generate(COMMITS, cfg, fake([], GOOD))
check("a rejected draft is retried once with the reasons", record["status"] == "ok_after_retry" and record["attempts"] == 2)
entries, record = rn.generate(COMMITS, cfg, fake([]))
check("two rejected drafts end in the no-model template", record["status"] == "fallback" and len(entries) == 2)
_, record = rn.generate(COMMITS, cfg, fake(subprocess.TimeoutExpired("cli", 1)))
check("a timeout ends in the template, not a crash", record["status"] == "fallback" and "Timeout" in record["reason"])
_, record = rn.generate(COMMITS, cfg, fake(GOOD, models=("some-other-model",)))
check("an answer from a model that is not pinned is discarded", record["status"] == "fallback")
call = fake(GOOD)
rn.generate([{"id": "s1", "message": "fix: drop token ghp_" + "A" * 30 + " for a@b.co"}], cfg, call)
check("secrets and addresses are removed before the model sees them",
      "ghp_" not in call.prompts[0] and "a@b.co" not in call.prompts[0])

say("== kill switch")
quiet(rn.main, ["kill"])
call = fake(GOOD)
entries, record = rn.generate(COMMITS, cfg, call)
check("no model call while killed", record["status"] == "killed" and call.prompts == [] and entries)
quiet(rn.main, ["resume"])
_, record = rn.generate(COMMITS, cfg, fake(GOOD))
check("resume turns the model back on", record["status"] == "ok")

say("== promotion gate and rollback")
check("a version with no evaluation cannot be promoted", quiet(rn.promote, "v3") is False)
case = {"id": "T", "name": "t", "commits": COMMITS, "must": ["a1", "a2"], "must_not": ["a3"], "breaking": ["a2"], "banned": []}
quiet(rn.evaluate, "v3", fake([]), [case])
check("a failed evaluation cannot be promoted", quiet(rn.promote, "v3") is False)
quiet(rn.evaluate, "v1", fake(GOOD), [case])
check("a passed evaluation can be promoted", quiet(rn.promote, "v1") is True and rn.config()["version"] == "v1")
check("rollback returns to the previous version", quiet(rn.rollback) and rn.config()["version"] == "v2")
check("a second rollback has nowhere to go", quiet(rn.rollback) is False)
edited = rn.read_json("config/v1.json")
edited["prompt"] += " changed"
rn.write_json("config/v1.json", edited)
check("editing a config after its evaluation closes the gate", quiet(rn.promote, "v1") is False)

say("== monitoring")
check("no runs yet is not an alert", quiet(rn.status) == 0)
for _ in range(3):
    quiet(rn.run, tmp / "in.json", fake(GOOD))
check("healthy runs are inside the limits", quiet(rn.status) == 0)
for _ in range(2):
    quiet(rn.run, tmp / "in.json", fake([], GOOD))
check("drafts that only pass on the retry raise an alert although nothing fell back", quiet(rn.status) == 1)
rn.write_json("config/active.json", {"current": "v2", "previous": None})
(tmp / "logs" / "metrics.jsonl").unlink()
for _ in range(3):
    quiet(rn.run, tmp / "in.json", fake(GOOD))
quiet(rn.run, tmp / "in.json", fake([]))
check("one fallback in four breaks the 20% limit and exits 1", quiet(rn.status) == 1)
rn.write_json("config/active.json", {"current": "v2", "previous": None})
(tmp / "logs" / "metrics.jsonl").unlink()
good = quiet(rn.run, tmp / "in.json", fake(GOOD))
quiet(rn.feedback, good["run_id"], "bad", "sai tên tính năng")
check("a bad rating from a user raises an alert", quiet(rn.status) == 1)
check("feedback for an unknown run is refused", quiet(rn.feedback, "nope", "bad") is False)
quiet(rn.feedback, good["run_id"], "resolved", "đã sửa")
check("a resolved complaint stops alerting", quiet(rn.status) == 0)
note = next((tmp / "notes").glob("*.md")).read_text(encoding="utf-8")
check("every draft carries its version, run id and a feedback link", "Cấu hình v2" in note and "issues/new" in note)

shutil.rmtree(tmp)
say(f"{passed}/{total} passed")
(HERE / "checks.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
raise SystemExit(passed != total)
