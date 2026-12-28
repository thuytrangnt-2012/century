"""A minimal host gate: apply allow / ask / deny from policy.json before a call reaches the server."""
import json
from pathlib import Path

POLICY = json.loads(Path(__file__).with_name("policy.json").read_text())


def decide(tool):
    for rule in ("deny", "ask", "allow"):  # the strictest rule wins
        if tool in POLICY[rule]:
            return rule
    return "deny"  # anything not listed is denied


async def call(session, tool, args, approve, trace, token=""):
    rule = decide(tool)
    shown = json.dumps(args)
    if token:
        shown = shown.replace(token, "[REDACTED]")
    if rule == "ask":
        rule = "ask:yes" if approve(tool, shown) else "ask:no"
    if rule in ("deny", "ask:no"):
        trace(f"CALL {tool} {shown} -> host={rule}, not sent to server")
        return None
    result = await session.call_tool(tool, args)
    text = result.content[0].text.replace("\n", " ") if result.content else ""
    trace(f"CALL {tool} {shown} -> host={rule}, isError={result.isError} {text}")
    return result
