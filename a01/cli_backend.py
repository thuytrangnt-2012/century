"""Use a subscription login instead of an API key: each agent turn is one non-interactive CLI call.

The CLI runs with its own tools switched off. It only proposes tool calls as JSON; agent.py runs them,
so the loop, the limits and the stop reasons stay the same as with the API.
"""
import itertools, json, os, shutil, subprocess, tempfile
from types import SimpleNamespace as NS

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["calls"], "properties": {"calls": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["name", "input"],
                               "properties": {"name": {"type": "string"}, "input": {"type": "object"}}}}}}


def transcript(messages):
    """The whole conversation as text, because every CLI call starts with no memory."""
    lines = []
    for m in messages:
        content = m["content"]
        if not isinstance(content, str):
            content = json.dumps([c if isinstance(c, dict) else vars(c) for c in content], ensure_ascii=False)
        lines.append(f"[{m['role']}] {content}")
    return "\n".join(lines)


def cli_model(system, tools, model=None, run=subprocess.run, exe=None):
    exe = exe or shutil.which("claude")
    if not exe:
        raise SystemExit("the 'claude' command was not found; install the CLI and log in first")
    system += ("\n\nYou cannot run anything yourself. Answer with the tool calls you want in `calls`; the results "
               "arrive in the next message. Use an empty list only when nothing is left to do.\nTools:\n"
               + json.dumps(tools))
    ids = itertools.count(1)
    # an API key in the environment would be billed instead of the subscription
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}

    def call(messages, max_tokens, timeout):  # max_tokens cannot be set per call here; the loop still counts usage
        command = [exe, "-p", "Choose the next tool calls for the conversation on stdin.", "--output-format", "json",
                   "--system-prompt", system, "--json-schema", json.dumps(SCHEMA), "--tools", "",
                   "--strict-mcp-config"]
        if model:
            command += ["--model", model]
        with tempfile.TemporaryDirectory() as empty:  # no project instructions or settings to pick up
            done = run(command, input=transcript(messages), capture_output=True, text=True, encoding="utf-8",
                       timeout=timeout, cwd=empty, env=env)
        try:
            out = json.loads(done.stdout)
        except ValueError:
            raise RuntimeError(f"no JSON from the CLI (exit {done.returncode}): {done.stderr.strip()[:300]}")
        if out.get("is_error") or out.get("subtype") != "success":
            raise RuntimeError(f"CLI error ({out.get('subtype')}): {str(out.get('result'))[:300]}")
        usage = out.get("usage") or {}
        if "input_tokens" not in usage or "output_tokens" not in usage:
            raise RuntimeError("the CLI reported no token usage, so the token budget cannot be enforced")
        usage = NS(**{k: usage.get(k) or 0 for k in ("input_tokens", "output_tokens",
                                                   "cache_creation_input_tokens", "cache_read_input_tokens")})
        stop = out.get("stop_reason")
        if stop in ("max_tokens", "refusal", "model_context_window_exceeded"):
            return NS(content=[], stop_reason=stop, usage=usage)
        answer = out.get("structured_output")
        if not isinstance(answer, dict) or not isinstance(answer.get("calls"), list):
            raise RuntimeError("the CLI returned no structured output")
        content = [NS(type="tool_use", id=f"cli_{next(ids)}", name=c.get("name"), input=c.get("input") or {})
                   for c in answer["calls"]]
        return NS(content=content, stop_reason="tool_use" if content else "end_turn", usage=usage)

    return call
