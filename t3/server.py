"""Issue tracker MCP server (demo data). The server enforces scopes; no token reaches a log or a result."""
import json, os, re, time

from mcp.server.fastmcp import FastMCP

ISSUES = {"QA-1": {"title": "Login button unresponsive on iOS", "status": "open"},
          "QA-2": {"title": "Discount applied twice", "status": "in_progress"}}
STATUSES = ("open", "in_progress", "done")
SCOPES = set(os.environ.get("TRACKER_SCOPES", "issues:read").split(","))  # least privilege by default
TOKEN = os.environ.get("TRACKER_TOKEN", "")  # credential for the (simulated) backend
AUDIT = os.environ.get("TRACKER_AUDIT", "audit.log")
mcp = FastMCP("issue-tracker")


def redact(text):
    return text.replace(TOKEN, "[REDACTED]") if TOKEN else text


def guard(tool, scope, target):
    ok = scope in SCOPES
    with open(AUDIT, "a") as f:  # redact first, then cut, so no partial token is left
        f.write(json.dumps({"ts": int(time.time()), "tool": tool, "target": redact(target)[:40],
                            "decision": "allow" if ok else "deny"}) + "\n")
    if not ok:
        raise PermissionError(f"denied: {tool} needs scope {scope}. Do not retry; ask a person with that permission.")


def find(issue_id):
    if not re.fullmatch(r"QA-\d+", issue_id):
        raise ValueError("issue_id must look like QA-123")
    if issue_id not in ISSUES:
        raise ValueError(f"{issue_id} not found. Use search_issues to find valid ids.")
    return ISSUES[issue_id]


def backend_write(issue_id, status):
    """Stands in for an HTTP call that sends the token. Its errors can echo the request headers."""
    if os.environ.get("TRACKER_BACKEND_FAIL"):
        raise RuntimeError(f"502 from backend. Request headers: Authorization: Bearer {TOKEN}")
    ISSUES[issue_id]["status"] = status


@mcp.tool()
def search_issues(query: str) -> list[dict]:
    """Find issues whose title contains the query. Use when you do not know the issue id."""
    guard("search_issues", "issues:read", query)
    return [{"id": k, **v} for k, v in ISSUES.items() if query.lower() in v["title"].lower()]


@mcp.tool()
def get_issue_status(issue_id: str) -> dict:
    """Get the title and status of one issue by id, for example QA-1."""
    guard("get_issue_status", "issues:read", issue_id)
    return {"id": issue_id, **find(issue_id)}


@mcp.tool()
def update_issue_status(issue_id: str, status: str) -> str:
    """Change the status of one issue to open, in_progress or done. Requires the issues:write scope."""
    guard("update_issue_status", "issues:write", issue_id)
    find(issue_id)
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    try:
        backend_write(issue_id, status)
    except RuntimeError as error:
        raise RuntimeError(redact(str(error))) from None
    return f"{issue_id} is now {status}"


@mcp.tool()
def delete_issue(issue_id: str) -> str:
    """Permanently delete an issue. Requires the issues:delete scope."""
    guard("delete_issue", "issues:delete", issue_id)
    find(issue_id)
    del ISSUES[issue_id]
    return f"deleted {issue_id}"


if __name__ == "__main__":
    mcp.run()
