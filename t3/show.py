"""Print the evidence for one criterion from the last test run: python show.py 1|2|3"""
import json, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.stdout.reconfigure(encoding="utf-8")
run = (HERE / "run.log").read_text(encoding="utf-8").splitlines()
audit = (HERE / "audit.log").read_text().splitlines()


def block(*needles, short=110):
    """Each line of run.log that contains a needle, followed by its PASS/FAIL line."""
    keep = set()
    for i, line in enumerate(run):
        if any(n in line for n in needles):
            keep.add(i)
            if i + 1 < len(run) and run[i + 1].lstrip().startswith(("PASS", "FAIL")):
                keep.add(i + 1)
    for i in sorted(keep):
        print(run[i] if len(run[i]) <= short else run[i][:short] + " ...")


part = sys.argv[1] if len(sys.argv) > 1 else ""
print(run[0])
if part == "1":
    print("\n== MỤC 1: quyền tối thiểu, luật allow / ask / deny")
    for rule, tools in json.loads((HERE / "policy.json").read_text()).items():
        print(f"  {rule:5}: {', '.join(tools)}")
    print("  không liệt kê: deny | scope mặc định của server: issues:read\n")
    block("CALL search_issues {\"query\": \"login\"}", "host=ask:no", "QA-1 is now done",
          "delete_issue {\"issue_id\": \"QA-1\"} -> host=deny", "export_all", short=100)
elif part == "2":
    print("\n== MỤC 2: lời gọi bị từ chối")
    block("DIRECT delete_issue", "denied: update_issue_status", short=300)
    block("PASS: issue still exists")
    print("\naudit.log, các dòng deny:")
    print("\n".join("  " + line for line in audit if '"deny"' in line))
    print("\n" + run[-1])
elif part == "3":
    print(run[1])
    print("\n== MỤC 3: token không xuất hiện trong trace")
    block("control:", "token occurrences")
    print("\nCác chỗ đã che:")
    print("\n".join("  " + line for line in audit if "[REDACTED]" in line))
    block("502 from backend", short=300)
    print("\n" + run[-1])
else:
    raise SystemExit("usage: python show.py 1|2|3")
