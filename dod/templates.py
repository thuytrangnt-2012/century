"""PE 18: prompts are versioned files (prompts/<id>@v<n>.txt); rendering is strict and every call logs which one.

A variable is {{name}}. A missing or unused value raises. Values are escaped, so user text cannot close a tag."""
import hashlib
import html
import re
from pathlib import Path

PROMPTS = Path(__file__).parent / "prompts"
VARIABLE = re.compile(r"\{\{(\w+)\}\}")


def render(template_id, version, **values):
    """Returns (text, {"template": id, "version": n, "hash": ...}) for the call log."""
    source = (PROMPTS / f"{template_id}@v{version}.txt").read_text(encoding="utf-8")
    wanted = set(VARIABLE.findall(source))
    if wanted != set(values):
        raise ValueError(f"{template_id}@v{version}: missing {sorted(wanted - set(values))}, "
                         f"unused {sorted(set(values) - wanted)}")
    text = VARIABLE.sub(lambda m: html.escape(str(values[m[1]]), quote=False), source)
    digest = hashlib.sha256(source.encode()).hexdigest()[:12]
    return text, {"template": template_id, "version": version, "hash": digest}
