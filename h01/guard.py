"""PreToolUse hook: a fixed check the model cannot argue with. Blocks writing anything that looks like a token.
Reads the tool call as JSON on stdin; exit code 2 blocks the call and sends stderr back to the model."""
import json
import re
import sys

TOKEN = re.compile(r"ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}")

call = json.load(sys.stdin)
given = call.get("tool_input", {})
if TOKEN.search(str(given.get("content", "")) + str(given.get("new_string", ""))):
    print("blocked by guard hook: the content looks like an access token", file=sys.stderr)
    sys.exit(2)
