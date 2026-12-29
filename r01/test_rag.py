"""Offline checks with a fake model. Writes checks.log."""
from pathlib import Path

import rag

passed = total = 0
lines = []


def check(name, ok):
    global passed, total
    total += 1
    passed += bool(ok)
    lines.append(("PASS " if ok else "FAIL ") + name)
    print(lines[-1])


chunks = rag.load_chunks()
originals = {p: (rag.REPO / p).read_text(encoding="utf-8").splitlines() for p in rag.CORPUS}
check("every approved document produced chunks", {c["source"] for c in chunks} == set(rag.CORPUS))
check("ids are unique", len({c["id"] for c in chunks}) == len(chunks))
check("every chunk's text is exactly at the lines it names",
      all(c["text"] in "\n".join(originals[c["source"]][c["lines"][0] - 1:c["lines"][1]]) for c in chunks))
check("a comment inside a code block is not taken as a heading",
      len(rag.chunk_file("x.md", "# T\n```\n# not a heading\n```\n")) == 1)

found = rag.search(chunks, "rollback release notes")
check("at most top-k chunks come back", 0 < len(found) <= rag.TOP_K)
check("the runbook is found for a rollback question", any(p["source"] == "w03/RUNBOOK.md" for p in found))
check("a question with no matching word returns nothing", rag.search(chunks, "zzzz qqqq") == [])

p = found[0]
quote = next(x for x in p["text"].splitlines() if len(x) > 20)
good = {"found": True, "sentences": [{"text": "s", "cites": [{"id": p["id"], "quote": quote}]}]}
check("a real quote from a given passage passes", rag.validate(good, found) == [])
bad_id = {"found": True, "sentences": [{"text": "s", "cites": [{"id": "w99/x.md:1-2", "quote": quote}]}]}
check("a passage that was not given is rejected", rag.validate(bad_id, found) != [])
fake = {"found": True, "sentences": [{"text": "s", "cites": [{"id": p["id"], "quote": "câu này không hề có ở đó"}]}]}
check("an invented quote is rejected", rag.validate(fake, found) != [])

r = rag.ask("rollback release notes", chunks, call=lambda prompt: fake)
check("two bad answers end in no answer at all", r["status"] == "rejected" and r["sentences"] == [])
seen = []
rag.ask("rollback release notes", chunks, call=lambda prompt: seen.append(prompt) or {"found": False, "sentences": []})
check("only the retrieved passages reach the model", seen[0].count("<passage ") == len(found))
check("far less than the whole corpus is sent", len(seen[0]) < sum(len(c["text"]) for c in chunks) / 3)

lines.append(f"{passed}/{total} passed")
print(lines[-1])
Path(__file__).with_name("checks.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
raise SystemExit(passed != total)
