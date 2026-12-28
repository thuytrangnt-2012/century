"""Offline, scripted: sessions stay in their own copy, cannot write another file, run together, merge cleanly."""
import itertools, sys, tempfile, threading
from pathlib import Path
from types import SimpleNamespace as NS

import sessions

checks, output, ids = [], [], itertools.count()


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


def call(name, **args):
    return NS(type="tool_use", id=f"t{next(ids)}", name=name, input=args)


together = threading.Barrier(3, timeout=5)  # passes only if the three sessions are alive at once


def scripted(owns):
    turns = [[call("write_file", path=owns, content="import unittest\n" if owns.endswith(".py") else owns)],
             [call("finish", summary="done")]]

    def model(messages, max_tokens, timeout):
        if len(messages) == 1:
            together.wait()
        return NS(content=turns.pop(0))

    return model


with tempfile.TemporaryDirectory() as tmp:
    tmp, quiet = Path(tmp), lambda who, text: None
    made = {n: sessions.Session(n, tmp / n, scripted(s["owns"]), quiet) for n, s in sessions.SESSIONS.items()}
    threads = [threading.Thread(target=s.run) for s in made.values()]
    [t.start() for t in threads]
    [t.join() for t in threads]
    check("three sessions ran at the same time", not together.broken)
    check("each changed only its own file",
          all(sessions.changed_files(s.folder) == [s.owns] for s in made.values()))
    owners = sessions.merge({n: s.folder for n, s in made.items()}, tmp / "merged")
    check("merge holds the three files and the base",
          sorted(p.name for p in (tmp / "merged").iterdir()) == sorted(list(owners) + sessions.BASE))

    def refused(session, **args):
        try:
            session.act(call("write_file", **args))
            return False
        except ValueError:
            return True

    check("a session cannot write another session's file", refused(made["docs"], path="REVIEW.md", content="x"))
    check("a session cannot write the shared code", refused(made["review"], path="shop_api.py", content="x"))
    check("a session cannot write outside its copy", refused(made["docs"], path="../API.md", content="x"))
    check("test code cannot import os", refused(made["tests"], path="test_shop_api.py", content="import os\n"))
    check("test code cannot open files", refused(made["tests"], path="test_shop_api.py", content="open('x')\n"))
    (made["docs"].folder / "shop_api.py").write_text("changed", encoding="utf-8")
    (made["review"].folder / "shop_api.py").write_text("changed too", encoding="utf-8")
    try:
        sessions.merge({n: s.folder for n, s in made.items()}, tmp / "merged2")
        check("two sessions touching one file stop the merge", False)
    except RuntimeError:
        check("two sessions touching one file stop the merge", True)

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("isolation-tests.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
