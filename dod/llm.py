"""One non-interactive CLI call (subscription login, built-in tools off)."""
import json, os, shutil, subprocess, tempfile, time
from pathlib import Path

EXE = shutil.which("claude") or str(Path.home() / ".local/bin/claude.exe")
MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")


def ask(system, prompt, schema=None, effort=None, model=MODEL, timeout=240):
    """Returns (answer, output_tokens, seconds). answer is a dict when a schema is given, else text."""
    command = [EXE, "-p", "Follow the system prompt. The input is on stdin.", "--output-format", "json",
               "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--model", model]
    if schema:
        command += ["--json-schema", json.dumps(schema)]
    if effort:
        command += ["--effort", effort]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    started = time.time()
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8",
                              timeout=timeout, cwd=empty, env=env)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError(f"no JSON from the CLI (exit {done.returncode}): {done.stderr.strip()[:200]}")
    if out.get("is_error") or out.get("subtype") != "success":
        raise RuntimeError(f"CLI error: {str(out.get('result'))[:200]}")
    answer = out.get("structured_output") if schema else out.get("result")
    if answer is None:
        raise RuntimeError(f"the CLI returned no answer; keys={sorted(out)} out={str(out)[:300]}")
    return answer, (out.get("usage") or {}).get("output_tokens", 0), round(time.time() - started, 1)
