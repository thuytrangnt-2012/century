"""Offline checks: a scripted fake model, no network. Each test plugs a stand-in `call()` into run()."""
import workflow as w

passed = total = 0


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    print(("PASS " if ok else "FAIL ") + name)


def scripted(answers):
    """answers: list of (exact system prompt constant, output_dict), matched by equality (not substring,
    since TESTS_FROM_AC and AC_SYSTEM share the words 'acceptance criteria')."""
    calls = []

    def call(system, prompt, schema):
        calls.append(system)
        for key, out in answers:
            if key == system:
                return out, 10
        raise AssertionError(f"no scripted answer for system: {system[:60]!r}")

    call.calls = calls
    return call


print("== router sends a question to the fallback branch, no further step runs")
call = scripted([(w.ROUTE_SYSTEM, {"category": "question", "confidence": "high"})])
r = w.run("Q1", "How do I reset my password?", call)
check("status is needs_human", r["status"] == "needs_human")
check("only the route step ran", len(call.calls) == 1)

print("== router sends a low-confidence bug to the fallback branch too")
call = scripted([(w.ROUTE_SYSTEM, {"category": "bug", "confidence": "low"})])
r = w.run("Q2", "Something feels off sometimes.", call)
check("low confidence also falls back", r["status"] == "needs_human" and len(call.calls) == 1)

print("== a bad output at the middle step stops the chain right there (fault injection)")
call = scripted([
    (w.ROUTE_SYSTEM, {"category": "bug", "confidence": "high"}),
    (w.REPRO_SYSTEM, {"steps": ["open app"], "expected": "it works", "actual": "it works"}),  # same text: invalid
    (w.TESTS_FROM_BUG, {"tests": [{"id": "T1", "steps": ["x"], "expected": "y"}]}),
])
r = w.run("Q3", "App is broken.", call)
check("stopped at extract_repro, not completed", r["status"] == "stopped_at_extract_repro")
check("gen_tests never ran after the bad step", call.calls == [w.ROUTE_SYSTEM, w.REPRO_SYSTEM])
check("the failing step's error is recorded", "errors" in r["trail"][-1] and r["trail"][-1]["errors"])

print("== a bug ticket that passes every check completes with tests")
call = scripted([
    (w.ROUTE_SYSTEM, {"category": "bug", "confidence": "high"}),
    (w.REPRO_SYSTEM, {"steps": ["open cart", "pay twice fast"], "expected": "charged once", "actual": "charged twice"}),
    (w.TESTS_FROM_BUG, {"tests": [{"id": "T1", "steps": ["pay twice fast"], "expected": "charged once"}]}),
])
r = w.run("Q4", "Double charge bug.", call)
check("completed with one test", r["status"] == "completed" and len(r["tests"]) == 1)

print("== a feature ticket follows the AC branch, not the bug branch")
call = scripted([
    (w.ROUTE_SYSTEM, {"category": "feature", "confidence": "high"}),
    (w.AC_SYSTEM, {"criteria": ["Filtering by price range narrows the product list"]}),
    (w.TESTS_FROM_AC, {"tests": [{"id": "T1", "steps": ["set price range"], "expected": "list is narrowed"}]}),
])
r = w.run("Q5", "Add price filter.", call)
check("feature branch completes", r["status"] == "completed" and r["branch"] == "feature")
check("extract_repro was never called for a feature", w.REPRO_SYSTEM not in call.calls)

print("== duplicate test ids are rejected by the code check, not just trusted")
call = scripted([
    (w.ROUTE_SYSTEM, {"category": "bug", "confidence": "high"}),
    (w.REPRO_SYSTEM, {"steps": ["a"], "expected": "x", "actual": "y"}),
    (w.TESTS_FROM_BUG, {"tests": [{"id": "T1", "steps": ["a"], "expected": "x"},
                                  {"id": "T1", "steps": ["b"], "expected": "y"}]}),
])
r = w.run("Q6", "Bug.", call)
check("duplicate ids stop the chain at gen_tests", r["status"] == "stopped_at_gen_tests")

print(f"{passed}/{total} passed")
raise SystemExit(passed != total)
