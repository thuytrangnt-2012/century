"""Denial tests and a leak check. Uses a random fake token that exists only during the run."""
import asyncio, contextlib, hashlib, json, os, platform, secrets, sys, tempfile
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import host

HERE = Path(__file__).parent
AUDIT = HERE / "audit.log"
TOKEN = "fake-" + secrets.token_hex(16)
trace_lines, server_errors, responses, checks = [], [], [], []
EVIDENCE = HERE / "token_evidence.md"


def trace(line):
    trace_lines.append(line)
    print(line)


def check(name, ok):
    checks.append(ok)
    trace(f"  {'PASS' if ok else 'FAIL'}: {name}")


@contextlib.asynccontextmanager
async def server(scopes, **extra):
    env = {**os.environ, "TRACKER_SCOPES": scopes, "TRACKER_TOKEN": TOKEN, "TRACKER_AUDIT": str(AUDIT), **extra}
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], env=env)
    with tempfile.TemporaryFile("w+") as errors:
        async with stdio_client(params, errlog=errors) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                original = session.call_tool

                async def recorded(*args, **kwargs):  # keep every reply a model would see
                    result = await original(*args, **kwargs)
                    responses.append(" ".join(getattr(c, "text", "") for c in result.content))
                    return result

                session.call_tool = recorded
                yield session
        errors.seek(0)
        server_errors.append(errors.read())


async def status_of(session, issue_id):
    result = await session.call_tool("get_issue_status", {"issue_id": issue_id})
    return None if result.isError else json.loads(result.content[0].text)["status"]


def raw_backend_error():
    """Call the fake backend directly, without the redaction step, to prove its error carries the token."""
    os.environ.update(TRACKER_TOKEN=TOKEN, TRACKER_BACKEND_FAIL="1")
    try:
        import server as module
        module.backend_write("QA-2", "done")
    except RuntimeError as error:
        return str(error)
    finally:
        del os.environ["TRACKER_TOKEN"], os.environ["TRACKER_BACKEND_FAIL"]
    return ""


async def main():
    AUDIT.unlink(missing_ok=True)
    yes, no = (lambda *_: True), (lambda *_: False)
    trace(f"RUN {datetime.now():%Y-%m-%d %H:%M:%S} | Python {platform.python_version()} | mcp {version('mcp')}")
    trace(f"TOKEN length={len(TOKEN)} sha256={hashlib.sha256(TOKEN.encode()).hexdigest()[:12]} (value never written)")

    trace("== server scopes: issues:read,issues:write (no delete)")
    async with server("issues:read,issues:write") as s:
        r = await host.call(s, "search_issues", {"query": "login"}, no, trace)
        check("allow: read runs without asking", r is not None and not r.isError)

        args = {"issue_id": "QA-1", "status": "done"}
        r = await host.call(s, "update_issue_status", args, no, trace)
        check("ask + no: not sent, data unchanged", r is None and await status_of(s, "QA-1") == "open")
        r = await host.call(s, "update_issue_status", args, yes, trace)
        check("ask + yes: change applied", not r.isError and await status_of(s, "QA-1") == "done")

        r = await host.call(s, "delete_issue", {"issue_id": "QA-1"}, yes, trace)
        check("deny: host blocks delete even if a person would say yes", r is None)
        r = await host.call(s, "export_all", {}, yes, trace)
        check("unlisted tool: denied by default", r is None)

        r = await s.call_tool("delete_issue", {"issue_id": "QA-1"})  # skip the host on purpose
        trace(f"DIRECT delete_issue QA-1 (host skipped) -> isError={r.isError} {r.content[0].text}")
        check("server denies delete without the scope", r.isError and "denied" in r.content[0].text)
        check("issue still exists", await status_of(s, "QA-1") == "done")

        r = await host.call(s, "search_issues", {"query": TOKEN}, no, trace, token=TOKEN)
        check("token pasted into a query is accepted", r is not None and not r.isError)
        r = await host.call(s, "search_issues", {"query": "x" * 20 + TOKEN}, no, trace, token=TOKEN)
        check("token across the 40-character audit cut is accepted", r is not None and not r.isError)

    trace("== server scopes: issues:read only")
    async with server("issues:read") as s:
        r = await host.call(s, "update_issue_status", {"issue_id": "QA-2", "status": "done"}, yes, trace)
        check("approval does not add a scope: server denies", r.isError and await status_of(s, "QA-2") == "in_progress")

    trace("== backend fails and echoes the Authorization header")
    async with server("issues:read,issues:write", TRACKER_BACKEND_FAIL="1") as s:
        r = await host.call(s, "update_issue_status", {"issue_id": "QA-2", "status": "done"}, yes, trace)
        check("error is returned with the token redacted", r.isError and "[REDACTED]" in r.content[0].text)

    trace("== leak check")
    raw = raw_backend_error()
    check("control: the unredacted backend error really contains the token", TOKEN in raw)
    audit = AUDIT.read_text()
    decisions = [(e["tool"], e["decision"]) for e in map(json.loads, audit.splitlines())]
    check("audit records the deny", ("delete_issue", "deny") in decisions)

    channels = {"host trace": "\n".join(trace_lines), "audit.log": audit,
                "tool replies": "\n".join(responses), "server stderr": "".join(server_errors)}
    secret = TOKEN.removeprefix("fake-")
    pieces = {secret[i:i + 8] for i in range(len(secret) - 7)}
    rows = []
    for name, text in channels.items():
        full, partial = text.count(TOKEN), sum(piece in text for piece in pieces)
        rows.append(f"| {name} | {len(text)} | {full} | {partial} | {text.count('[REDACTED]')} |")
        check(f"{name}: token occurrences={full}, 8-char pieces={partial}", full == 0 and partial == 0 and text != "")

    redacted = [f"{name}: {line.strip()}" for name, text in channels.items() if name != "host trace"
                for line in text.splitlines() if "[REDACTED]" in line]
    EVIDENCE.write_text("\n".join([
        "# Bằng chứng token", "", trace_lines[0], trace_lines[1], "",
        "## Đầu vào có chứa token", "",
        "| Đường lộ | Trước khi che |", "|---|---|",
        "| Người dùng dán token vào `search_issues.query` | tham số chính là token |",
        "| Token nằm vắt qua mốc cắt 40 ký tự của audit | 20 ký tự đệm + token |",
        f"| Backend trả lỗi kèm header `Authorization` | lỗi gốc chứa token: {TOKEN in raw} |", "",
        "Lỗi gốc, đã thay token bằng `<TOKEN>` để ghi ra đây:", "", "    " + raw.replace(TOKEN, "<TOKEN>"), "",
        "## Kết quả quét đầu ra", "",
        "| Nơi quét | Số ký tự | Token đầy đủ | Mảnh 8 ký tự | Số chỗ `[REDACTED]` |", "|---|---|---|---|---|",
        *rows, "", "## Các dòng đã bị che", "", "```", *redacted, "```", ""]), encoding="utf-8")

    trace(f"RESULT: {sum(checks)}/{len(checks)} passed")
    (HERE / "run.log").write_text("\n".join(trace_lines) + "\n", encoding="utf-8")
    return all(checks)


sys.exit(0 if asyncio.run(main()) else 1)
