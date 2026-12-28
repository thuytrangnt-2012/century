"""Offline: conflicts are found by running both versions, and a decision without real evidence is not accepted."""
import sys
from pathlib import Path

import reconcile

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


base = (reconcile.HERE / "shop_api.py").read_text(encoding="utf-8")
rules = (reconcile.HERE / "RULES.md").read_text(encoding="utf-8")
# hand-written versions that differ in one point only: what a second, different code does
common = base.replace('    order["codes"].append(code)',
                      '    if order["status"] != "new":\n        raise ValueError("closed")\n'
                      '    if code in order["codes"]:\n        raise ValueError("used")\n'
                      '    order["codes"].append(code)')
common = common.replace('    order["status"] = "cancelled"',
                        '    if order["status"] == "paid":\n        raise ValueError("paid")\n'
                        '    order["status"] = "cancelled"')
stacking = common
single = common.replace('    if code in order["codes"]:', '    if order["codes"]:')

conflicts = reconcile.conflicts_between(single, stacking)
check("both hand-written versions pass the shared tests",
      reconcile.run_tests(single)[0] and reconcile.run_tests(stacking)[0])
check("the one real difference is found", list(conflicts) == ["two_codes"])
check("identical versions have no conflict", reconcile.conflicts_between(single, single) == {})

TEST = """import unittest
import shop_api


class Reconciled(unittest.TestCase):
    def test_two_codes(self):
        shop_api.reset()
        order = shop_api.create_order({"bag": 1})["id"]
        shop_api.apply_code(order, "SAVE10")
        with self.assertRaises(ValueError):
            shop_api.apply_code(order, "HALF")
"""
quote = "A second, different code is refused with an error."
good = {"conflict": "two_codes", "choice": "A", "basis": "rule", "evidence": quote, "reason": "R2"}


def problems(final=single, tests=TEST, decision=good, decisions=None):
    return reconcile.check_resolution(final, tests, decisions if decisions is not None else [decision],
                                      single, stacking, conflicts, rules)


check("a decision backed by a rule and a test is accepted", problems() == [])
check("a conflict without a decision is rejected", problems(decisions=[]))
check("an invented rule is rejected", problems(decision={**good, "evidence": "Codes may never be combined at all."}))
check("an unknown shared test is rejected", problems(decision={**good, "basis": "test", "evidence": "test_nope"}))
check("choosing A while shipping B is rejected", problems(final=stacking))
check("a test that cannot tell the two apart is rejected",
      any("must fail on proposal B" in p for p in problems(tests=TEST.replace('"HALF")', '"FREE")'))))
check("code that breaks the shared tests is rejected", any("shared tests fail" in p for p in problems(final=base)))
try:
    reconcile.safe_tests("import os\n")
    check("test code cannot import os", False)
except ValueError:
    check("test code cannot import os", True)

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
