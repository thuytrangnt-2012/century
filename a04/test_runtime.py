"""Offline checks: scripted stand-ins for the model, a real browser for the test runs."""
import itertools, json, shutil, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS

import runtime

checks, output, ids = [], [], itertools.count()
CONFIG = runtime.load_config()


def say(line):
    print(line)
    output.append(line)


def check(name, ok):
    checks.append(bool(ok))
    say(f"  {'PASS' if ok else 'FAIL'}: {name}")


def scripted(*turns):
    queue = list(turns)

    def model(messages, max_tokens, timeout):
        calls = queue.pop(0) if queue else []
        content = [NS(type="tool_use", id=f"t{next(ids)}", name=n, input=a) for n, a in calls]
        return NS(content=content, stop_reason="tool_use" if calls else "end_turn",
                  usage=NS(input_tokens=10, output_tokens=0))

    return model


def plan(old="#login-button", new="#sign-in-btn", action="replace_locator"):
    return ("submit_plan", {"action": action, "old_locator": old, "new_locator": new, "reason": "r"})


def rejects_config(change):
    broken = json.loads((runtime.HERE / "runtime.json").read_text(encoding="utf-8"))
    change(broken)
    path = tmp / "bad.json"
    path.write_text(json.dumps(broken), encoding="utf-8")
    try:
        runtime.load_config(path)
    except ValueError:
        return True
    return False


tmp = Path(tempfile.mkdtemp())
space = runtime.Workspace(tmp / "work")
source = space.test_file("test_login").read_text(encoding="utf-8")
failed = runtime.browser_run(space.test_file("test_login"), "test_login")


def planned(*turns):
    return runtime.make_plan(CONFIG, scripted(*turns), source, failed, log=say)


def unchanged():
    return space.test_file("test_login").read_text(encoding="utf-8") == source


say("== tool belt")
check("every plan-mode tool is read or propose", all(CONFIG["tools"][n]["access"] in ("read", "propose")
                                                  for n in CONFIG["modes"]["plan"]["tools"]))
check("config with a write tool in plan mode is refused",
      rejects_config(lambda c: c["tools"]["get_test_source"].update(access="write")))
check("config that skips approval is refused",
      rejects_config(lambda c: c["modes"]["execute"].update(requires_approval=False)))
reason, made, _ = planned([("write_file", {"path": "x"})], [plan()])
check("a tool outside the belt is refused and the loop goes on", reason == "completed" and made and unchanged())

say("== plan mode")
check("the test fails before the repair", failed["status"] == "failed")
check("planning changes nothing", unchanged())
for label, bad in [("code in the new locator", plan(new='#a"); import os; ("')),
                   ("element that is not on the page", plan(new="#nope")),
                   ("changing the expected text", plan(old="Signed in as demo"))]:
    reason, made, _ = planned([bad])
    check(f"rejected: {label}", made is None and reason == "gave_up")
reason, made, _ = planned(*[[("get_test_source", {})]] * 9)
check("same call again and again stops with no_progress", reason == "no_progress")

say("== execute mode")
_, made, _ = planned([plan()])
space.save_plan("test_login", made)
check("without approval nothing happens", space.execute("test_login", runtime.browser_run, say) == "not_approved"
      and unchanged())
check("'no' is not approval", not space.approve("test_login", "no"))
space.approve("test_login", "yes")
edited = json.loads(space.plan_file("test_login").read_text(encoding="utf-8"))
edited["new_locator"] = "#apply"
space.plan_file("test_login").write_text(json.dumps(edited), encoding="utf-8")
check("plan edited after approval is refused",
      space.execute("test_login", runtime.browser_run, say) == "plan_changed_after_approval" and unchanged())
space.save_plan("test_login", {**made, "new_locator": "#apply"})
space.approve("test_login", "yes")
check("a repair that does not work is undone",
      space.execute("test_login", runtime.browser_run, say) == "rolled_back" and unchanged())
space.save_plan("test_login", made)
space.approve("test_login", "yes")
space.test_file("test_login").write_text(source + "\n# edited by someone\n", encoding="utf-8")
check("test edited after planning is left alone",
      space.execute("test_login", runtime.browser_run, say) == "test_changed_after_planning")
space.test_file("test_login").write_text(source, encoding="utf-8")
check("approved plan is applied and the test passes",
      space.execute("test_login", runtime.browser_run, say) == "fixed" and not unchanged())
check("the approval cannot be used twice", not space.approval_file("test_login").exists())

shutil.rmtree(tmp, ignore_errors=True)
say(f"RESULT: {sum(checks)}/{len(checks)} passed")
Path(__file__).with_name("test_run.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
