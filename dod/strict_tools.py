"""Tool calls through the Messages API with tool_choice "auto" and strict tool use.

Some models reject a forced tool_choice ("any" or "tool"), so the choice stays "auto", the prompt says when
a tool is expected, and the code handles the cases where none comes back.
NOT RUN AGAINST THE REAL API: this project uses a subscription login, not an API key. The tests send the
request through the real SDK to a stand-in server.
"""
import jsonschema

NO_FORCED_CHOICE = ("claude-fable-5", "claude-opus-5-5", "claude-opus-5-6", "claude-sonnet-5-5", "claude-sonnet-5-6")


def strict(tool):
    """Strict mode needs a closed schema: no extra properties, every object lists what it requires."""
    schema = {**tool["input_schema"], "additionalProperties": False}
    schema.setdefault("required", sorted(schema.get("properties", {})))
    schema.pop("title", None)
    return {"name": tool["name"], "description": tool["description"], "input_schema": schema, "strict": True}


def request(model, messages, tools, choice="auto"):
    if choice not in ("auto", "none") and model.startswith(NO_FORCED_CHOICE):
        raise ValueError(f"{model} rejects a forced tool_choice; use auto and say in the prompt which tool to use")
    return {"model": model, "max_tokens": 4096, "messages": messages, "tools": [strict(t) for t in tools],
            "tool_choice": {"type": choice}}


def next_call(client, model, messages, tools, expect_tool=False):
    """-> (status, calls). status: tool_use | no_tool | refusal | schema_failed | bad_input | truncated"""
    status = "no_tool"
    for attempt in (1, 2):
        reply = client.messages.create(**request(model, messages, tools))
        if reply.stop_reason == "refusal":
            return "refusal", []
        if reply.stop_reason == "schema_enforcement_failed":  # discard the reply, run nothing, try once more
            status = "schema_failed"
            continue
        if reply.stop_reason == "max_tokens":
            return "truncated", []
        calls = [b for b in reply.content if b.type == "tool_use"]
        if calls:
            schemas = {t["name"]: strict(t)["input_schema"] for t in tools}
            for call in calls:  # business code still checks; strict only constrains the shape
                if call.name not in schemas or list(jsonschema.Draft202012Validator(schemas[call.name])
                                                    .iter_errors(call.input)):
                    return "bad_input", []
            return "tool_use", calls
        status = "no_tool"
        if not expect_tool:
            break
        messages = messages + [{"role": "assistant", "content": reply.content},
                               {"role": "user", "content": "Use one of the tools for this request."}]
    return status, []
