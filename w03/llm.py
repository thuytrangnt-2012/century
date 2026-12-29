"""One non-interactive CLI call (subscription login, built-in tools off), with the numbers monitoring needs."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

EXE = shutil.which("claude") or str(Path.home() / ".local/bin/claude.exe")


def ask(system, prompt, schema, model, effort="low", timeout=90):
    """Returns (answer_dict, meta)."""
    command = [EXE, "-p", "Follow the system prompt. The input is on stdin.", "--output-format", "json",
               "--system-prompt", system, "--json-schema", json.dumps(schema), "--tools", "",
               "--strict-mcp-config", "--model", model, "--effort", effort]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8",
                              timeout=timeout, cwd=empty, env=env)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError(f"no JSON from the CLI (exit {done.returncode}): {done.stderr.strip()[:200]}")
    if out.get("is_error") or out.get("subtype") != "success":
        raise RuntimeError(f"CLI error: {str(out.get('result'))[:200]}")
    answer = out.get("structured_output")
    if not isinstance(answer, dict):
        raise RuntimeError("the CLI returned no structured output")
    usage = out.get("usage") or {}
    return answer, {"output_tokens": usage.get("output_tokens", 0),
                    "cost_usd": out.get("total_cost_usd") or 0.0,
                    "models": sorted((out.get("modelUsage") or {}).keys())}
