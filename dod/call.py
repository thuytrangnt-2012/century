"""One model call through the signed-in CLI, with usage and cost, logged to calls.jsonl (the trace)."""
import json
import os
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

from llm import EXE, MODEL

HERE = Path(__file__).parent
LOCK = threading.Lock()


def ask(system, prompt, schema, purpose, effort="low", timeout=180, extra=None, log=HERE / "calls.jsonl"):
    """Returns (answer, meta). meta: trace id, tokens (input includes cached), cost at API prices, seconds."""
    command = [EXE, "-p", "Follow the system prompt. The input is on stdin.", "--output-format", "json",
               "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--model", MODEL,
               "--effort", effort, "--json-schema", json.dumps(schema)]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    meta = {"trace": uuid.uuid4().hex[:8], "purpose": purpose, "model": MODEL, "status": "error", **(extra or {})}
    started = time.time()
    try:
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                  timeout=timeout, cwd=empty, env=env)
        out = json.loads(done.stdout)
        usage = out.get("usage") or {}
        meta.update(input_tokens=sum(usage.get(k, 0) for k in
                                     ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
                    cached_tokens=usage.get("cache_read_input_tokens", 0),
                    output_tokens=usage.get("output_tokens", 0), cost_usd=round(out.get("total_cost_usd") or 0, 5))
        if out.get("is_error") or not isinstance(out.get("structured_output"), dict):
            raise RuntimeError(f"CLI error: {str(out.get('result'))[:200]}")
        meta["status"] = "ok"
        return out["structured_output"], meta
    finally:
        meta["seconds"] = round(time.time() - started, 1)
        if log:
            with LOCK, open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps(meta) + "\n")


def obj(**properties):
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


TEXT = {"type": "string"}
