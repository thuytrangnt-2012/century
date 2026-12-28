"""One model call = one non-interactive CLI call on the logged-in subscription, answer forced into a JSON schema."""
import json, os, shutil, subprocess, tempfile


def ask(system, prompt, schema, timeout=180):
    """Return (answer dict, tokens used)."""
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("the CLI was not found; install it and log in first")
    command = [exe, "-p", "Answer for the request on stdin.", "--output-format", "json", "--system-prompt", system,
               "--json-schema", json.dumps(schema), "--tools", "", "--strict-mcp-config"]
    # an API key in the environment would be billed instead of the subscription
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8",
                              timeout=timeout, cwd=empty, env=env)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError(f"no JSON from the CLI (exit {done.returncode}): {done.stderr.strip()[:300]}")
    if out.get("is_error") or out.get("subtype") != "success":
        raise RuntimeError(f"CLI error: {str(out.get('result'))[:300]}")
    if out.get("stop_reason") in ("max_tokens", "refusal", "model_context_window_exceeded"):
        raise RuntimeError(f"unusable answer, stop_reason={out['stop_reason']}")
    answer, usage = out.get("structured_output"), out.get("usage") or {}
    if not isinstance(answer, dict) or "output_tokens" not in usage:
        raise RuntimeError("the CLI returned no structured answer or no token usage")
    return answer, sum(usage.get(k) or 0 for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                                                   "cache_read_input_tokens"))
