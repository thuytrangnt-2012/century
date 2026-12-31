"""W04: operating view of the W03 release-notes tool from its own logs: cost and latency per version, errors,
feedback, one run traced by its id, and a check that no log holds a credential-shaped string.

  python ops_report.py [run_id]"""
import json
import re
import sys
from pathlib import Path

LOGS = Path(__file__).parent.parent / "w03" / "logs"
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY")


def read(name):
    path = LOGS / name
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def main(argv):
    runs, events, feedback = read("metrics.jsonl"), read("events.jsonl"), read("feedback.jsonl")
    print(f"{len(runs)} runs, total cost ${sum(r['cost_usd'] for r in runs):.4f} (API price estimate)")
    print("version  runs  not-ok  retried  cost USD  mean s")
    for v in sorted({r["version"] for r in runs}):
        part = [r for r in runs if r["version"] == v]
        print(f"{v:7}  {len(part):4}  {sum(r['status'] != 'ok' for r in part):6}  "
              f"{sum(r['attempts'] > 1 for r in part):7}  {sum(r['cost_usd'] for r in part):8.4f}  "
              f"{sum(r['seconds'] for r in part) / len(part):6.1f}")
    wanted = argv[0] if argv else runs[-1]["run_id"]
    print(f"\ntrace of run {wanted}:")
    for kind, rows in (("run", runs), ("feedback", feedback)):
        for row in rows:
            if row.get("run_id") == wanted:
                print(f"  {kind}: {json.dumps(row, ensure_ascii=False)}")
    print(f"\nconfig changes: " + ", ".join(f"{e['action']} {e.get('previous', '?')}->{e.get('current', '?')}" for e in events))
    hits = [p.name for p in LOGS.glob("*") if p.is_file() and SECRET.search(p.read_text(encoding="utf-8", errors="ignore"))]
    print(f"credential-shaped strings in logs: {hits or 'none'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
