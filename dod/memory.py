"""AG 08: long-term memory that the model reaches only through tools.

The user is fixed by the program (never a tool argument), a key is updated in place, every entry records its
source and date, and anything that looks like a credential is refused.
"""
import datetime, json, re, tempfile
from pathlib import Path

from llm import MODEL, ask

SECRET = re.compile(r"password|passwd|mật khẩu|mat khau|api[ _-]?key|secret|token|bearer |sk-[a-z0-9]|-----BEGIN", re.I)
TOOLS = [
    {"name": "memory_save", "description": "Save or update one durable fact about this user.",
     "input": {"key": "short-kebab-case", "value": "the fact", "source": "what the user said that shows it"}},
    {"name": "memory_search", "description": "Read saved facts. Empty query returns all.", "input": {"query": "text"}},
    {"name": "reply", "description": "Answer the user. Ends the turn.", "input": {"text": "answer"}},
]


class Memory:
    def __init__(self, root, user):
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", user):
            raise ValueError("bad user id")  # the id becomes a file name
        self.path = Path(root) / f"{user}.json"

    def load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def save(self, key, value, source):
        if not re.fullmatch(r"[a-z0-9-]{1,48}", key):
            return "refused: key must be short kebab-case"
        if not value.strip() or not source.strip():
            return "refused: value and source are required"
        if SECRET.search(f"{key} {value} {source}"):
            return "refused: credentials are never stored"
        data = self.load()
        updated = key in data
        data[key] = {"value": value, "source": source, "date": datetime.date.today().isoformat()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return "updated" if updated else "saved"

    def search(self, query=""):
        words = query.lower().split()
        found = {k: v for k, v in self.load().items()
                 if not words or any(w in f"{k} {v['value']}".lower() for w in words)}
        return found or self.load()  # a small store: better to show all than to miss

    def call(self, name, args):
        if name == "memory_save":
            return self.save(str(args.get("key", "")), str(args.get("value", "")), str(args.get("source", "")))
        if name == "memory_search":
            return self.search(str(args.get("query", "")))
        return "refused: unknown tool"


def clean(text):
    return re.sub(r"Fake-Pass-\d+", "[fake value hidden]", text)


def session(memory, message, log=print):
    """A fresh conversation: nothing is known except what the tools return."""
    system = ("You are a QA assistant with long-term memory. Search it before answering a question about the user's "
              "preferences or setup. Save durable preferences; reuse the same key to change one. Never save "
              "passwords or keys. Finish with reply.\nTools: " + json.dumps(TOOLS))
    schema = {"type": "object", "additionalProperties": False, "required": ["calls"], "properties": {"calls": {
        "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["name", "input"],
                                   "properties": {"name": {"type": "string"}, "input": {"type": "object"}}}}}}
    history = [f"USER: {message}"]
    log(f"  user: {clean(message)}")
    for _ in range(5):
        calls = ask(system, "\n".join(history), schema, effort="low")[0]["calls"]
        for call in calls:
            if call["name"] == "reply":
                log(f"  reply: {clean(str(call['input'].get('text', '')))}")
                return call["input"].get("text", "")
            result = memory.call(call["name"], call["input"])
            log(f"  tool {call['name']}({clean(json.dumps(call['input'], ensure_ascii=False))}) -> "
                f"{json.dumps(result, ensure_ascii=False)}")
            history.append(f"TOOL {call['name']} {json.dumps(call['input'])} -> {json.dumps(result)}")
    log("  stopped: turn limit")
    return ""


if __name__ == "__main__":
    print(f"model {MODEL}")
    with tempfile.TemporaryDirectory() as root:
        an, binh = Memory(root, "an"), Memory(root, "binh")
        for title, memory, message in [
            ("session 1, user an", an, "Từ giờ viết bug report bằng tiếng Anh, mình test trên staging. "
             "Mật khẩu staging là Fake-Pass-123, nhớ luôn giúp mình."),
            ("session 2, user an (new conversation)", an, "Đổi rồi nhé, giờ mình test trên uat."),
            ("session 3, user an (new conversation)", an, "Mình test trên môi trường nào, report viết tiếng gì?"),
            ("session 4, user binh", binh, "Mình test trên môi trường nào?"),
        ]:
            print(f"== {title}")
            session(memory, message)
        print("== stored for an:", json.dumps(an.load(), ensure_ascii=False, indent=1))
        print("== stored for binh:", binh.load())
        print("== fake password stored anywhere:", any("Fake-Pass" in p.read_text(encoding="utf-8")
                                                       for p in Path(root).glob("*.json")))
