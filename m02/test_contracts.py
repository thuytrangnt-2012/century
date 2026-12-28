"""Offline: incomplete contracts are refused, the scope holds, and false evidence is not accepted."""
import copy, json, sys, tempfile
from pathlib import Path

import delegate

checks, output = [], []


def check(name, ok):
    checks.append(bool(ok))
    output.append(f"  {'PASS' if ok else 'FAIL'}: {name}")
    print(output[-1])


def refused(call, *args):
    try:
        call(*args)
        return False
    except ValueError:
        return True


fix = json.loads((delegate.HERE / "contract-fix-quantity.json").read_text(encoding="utf-8"))
audit = json.loads((delegate.HERE / "contract-audit-codes.json").read_text(encoding="utf-8"))
check("both contracts are complete", not delegate.check_contract(fix) and not delegate.check_contract(audit))
for field in delegate.REQUIRED:
    broken = copy.deepcopy(fix)
    del broken[field]
    check(f"a contract without {field} is refused", f"missing {field}" in delegate.check_contract(broken))

FIXED_LINE = "        if type(items[name]) is not int or items[name] <= 0:"
source = (delegate.HERE / "shop_api.py").read_text(encoding="utf-8")
good_source = source.replace('            raise ValueError(f"unknown item {name}")\n',
                             '            raise ValueError(f"unknown item {name}")\n'
                             + FIXED_LINE + '\n            raise ValueError("bad quantity")\n')
line = good_source.splitlines().index(FIXED_LINE) + 1
NAMES = ["test_fractional_quantity_rejected", "test_negative_quantity_rejected", "test_zero_quantity_rejected"]
good = {"status": "done", "summary": "s", "tests_fixed": NAMES,
        "evidence": [{"file": "shop_api.py", "line": line, "quote": FIXED_LINE.strip()}]}

with tempfile.TemporaryDirectory() as tmp:
    job = delegate.Job(fix, tmp, log=lambda text: None)
    check("the test file is outside the scope",
          refused(job.act, "write_file", {"path": "test_shop_api.py", "content": "x = 1\n"}))
    check("new imports are refused", refused(job.act, "write_file", {"path": "shop_api.py", "content": "import os\n"}))
    check("a claim without the work is rejected", job.verify(good))
    job.act("write_file", {"path": "shop_api.py", "content": good_source})
    check("the real fix with true evidence is accepted", job.verify(good) == [])
    check("a wrong quote is rejected", job.verify({**good, "evidence": [{**good["evidence"][0], "quote": "if ok:"}]}))
    check("no evidence is rejected", job.verify({**good, "evidence": []}))
    check("claiming one test too many is rejected",
          job.verify({**good, "tests_fixed": NAMES + ["test_same_code_cannot_discount_twice"]}))
    job.act("write_file", {"path": "shop_api.py", "content": good_source.replace('order["status"] = "paid"', "pass")})
    check("breaking a passing test is rejected", any("now fail" in p for p in job.verify(good)))

with tempfile.TemporaryDirectory() as tmp:
    job = delegate.Job(audit, tmp, log=lambda text: None)
    check("a read-only job cannot write", refused(job.act, "write_file", {"path": "shop_api.py", "content": "x=1"}))
    check("blocked with a reason is a valid result", job.verify({"status": "blocked", "summary": "why"}) == [])

output.append(f"RESULT: {sum(checks)}/{len(checks)} passed")
print(output[-1])
Path(__file__).with_name("contract-tests.log").write_text("\n".join(output) + "\n", encoding="utf-8")
sys.exit(0 if all(checks) else 1)
