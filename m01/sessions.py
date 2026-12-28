"""Run three agent sessions at the same time on one small API, then merge what they wrote.

Each session has its own conversation and its own copy of the code, and may write exactly one file.

python sessions.py     live run (subscription CLI); writes sessions/, merged/ and run.log
"""
import ast, difflib, json, os, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from cli_backend import cli_model  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
BASE = ["shop_api.py"]
MAX_TURNS = 8
SESSIONS = {
    "tests": {"owns": "test_shop_api.py", "task": (
        "Write unittest tests for shop_api.py. Test what a shop should do, not just what the code does now, "
        "so a test may fail when the code is wrong. Import only unittest and shop_api. Run them with run_tests, "
        "fix mistakes in the tests themselves, then finish. Never weaken a test to hide a bug.")},
    "docs": {"owns": "API.md", "task": (
        "Write API.md for shop_api.py: every public function with arguments, return value, errors and one example. "
        "Describe what the code really does, then finish.")},
    "review": {"owns": "REVIEW.md", "task": (
        "Review the API of shop_api.py. Write REVIEW.md: each problem with the function, a call that shows it, "
        "and a suggested fix, most serious first. Then finish.")},
}


def tool(name, description, **properties):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": {k: {"type": "string"} for k in properties},
                             "required": list(properties), "additionalProperties": False}}


def tools_for(name):
    tools = [tool("read_file", "Read a file in your copy.", path=""),
             tool("write_file", f"Write your file, {SESSIONS[name]['owns']}. No other path is accepted.",
                  path="", content=""),
             tool("finish", "End the session with a short summary.", summary="")]
    if name == "tests":
        tools.insert(2, tool("run_tests", "Run your tests against your copy of the code."))
    return tools


def system_for(name):
    return (f"You are one of several sessions working in parallel on the same code. You see only your own copy. "
            f"Your only deliverable is {SESSIONS[name]['owns']}. {SESSIONS[name]['task']}")


def safe_test_code(source):
    """The tests are model-written code that will run here: allow only these two imports, no file or process calls."""
    banned = {"eval", "exec", "open", "__import__", "compile", "globals", "getattr"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            if any(n not in ("unittest", "shop_api") for n in names):
                raise ValueError(f"only unittest and shop_api may be imported, not {names}")
        if isinstance(node, ast.Name) and node.id in banned:
            raise ValueError(f"{node.id} is not allowed in tests")


def run_unittest(folder):
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run([sys.executable, "-m", "unittest", "test_shop_api", "-v"], cwd=folder, env=env,
                          capture_output=True, text=True, timeout=30)
    # keep local paths out of logs that get published
    return (done.stdout + done.stderr).replace(str(folder), "."), done.returncode


class Session:
    def __init__(self, name, folder, model, log):
        self.name, self.folder, self.model, self.log = name, Path(folder), model, log
        self.owns = SESSIONS[name]["owns"]
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir(parents=True)
        for f in BASE:
            shutil.copy(HERE / f, self.folder / f)

    def act(self, call):
        args = call.input
        if call.name not in [t["name"] for t in tools_for(self.name)]:
            raise ValueError(f"{call.name} is not a tool of this session")
        if call.name == "read_file":
            if args.get("path") not in BASE + [self.owns]:
                raise ValueError(f"you can read: {BASE + [self.owns]}")
            return (self.folder / args["path"]).read_text(encoding="utf-8")
        if call.name == "write_file":
            if args.get("path") != self.owns:
                raise ValueError(f"you may only write {self.owns}")
            if self.owns.endswith(".py"):
                safe_test_code(args["content"])
            (self.folder / self.owns).write_text(args["content"], encoding="utf-8", newline="\n")
            return "written"
        output, code = run_unittest(self.folder)
        return f"exit {code}\n{output[-4000:]}"

    def run(self):
        messages = [{"role": "user", "content": f"Files in your copy: {', '.join(BASE)}."}]
        self.log(self.name, f"START own file: {self.owns}")
        for _ in range(MAX_TURNS):
            reply = self.model(messages, 8000, 240)
            calls = [b for b in reply.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": reply.content})
            if not calls:
                messages.append({"role": "user", "content": "Use your tools; end with finish."})
                continue
            answers = []
            for call in calls:
                if call.name == "finish" and (self.folder / self.owns).exists():
                    self.log(self.name, f"FINISH {call.input.get('summary', '')[:300]}")
                    return "finished"
                try:
                    out, bad = self.act(call) if call.name != "finish" else f"write {self.owns} first", False
                    bad = call.name == "finish"
                except (ValueError, KeyError, SyntaxError, OSError, subprocess.TimeoutExpired) as error:
                    out, bad = str(error), True
                self.log(self.name, f"{call.name} {call.input.get('path', '')} -> {'REJECTED: ' + out[:150] if bad else 'ok'}")
                answers.append({"type": "tool_result", "tool_use_id": call.id, "content": out, "is_error": bad})
            messages.append({"role": "user", "content": answers})
        self.log(self.name, f"STOP after {MAX_TURNS} turns")
        return "max_turns"


def changed_files(folder):
    """Files a session added or altered compared with the base."""
    changed = []
    for path in sorted(Path(folder).iterdir()):
        if path.is_file() and (path.name not in BASE or path.read_bytes() != (HERE / path.name).read_bytes()):
            changed.append(path.name)
    return changed


def merge(folders, target):
    """Refuse the merge if two sessions touched the same file; otherwise put everything together."""
    owners = {}
    for name, folder in folders.items():
        for f in changed_files(folder):
            if f in owners:
                raise RuntimeError(f"conflict: {f} was changed by {owners[f]} and {name}")
            owners[f] = name
    target = Path(target)
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for f in BASE:
        shutil.copy(HERE / f, target / f)
    for f, name in owners.items():
        shutil.copy(Path(folders[name]) / f, target / f)
    return owners


def main():
    lines, lock, started = [], threading.Lock(), time.monotonic()

    def log(who, text):
        with lock:
            lines.append(f"{time.monotonic() - started:6.1f}s [{who}] {text}")
            print(lines[-1], flush=True)

    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    sessions = [Session(n, HERE / "sessions" / n, cli_model(system_for(n), tools_for(n), MODEL, exe=exe), log)
                for n in SESSIONS]
    log("main", f"model={MODEL}; starting {len(sessions)} sessions in parallel")
    with ThreadPoolExecutor(len(sessions)) as pool:
        futures = {s.name: pool.submit(s.run) for s in sessions}
    status = {}
    for name, future in futures.items():
        try:
            status[name] = future.result()
        except Exception as error:  # one broken session does not hide the others
            status[name] = f"error: {type(error).__name__}"
        log("main", f"{name}: {status[name]}; changed: {changed_files(HERE / 'sessions' / name)}")
    owners = merge({n: HERE / "sessions" / n for n in SESSIONS}, HERE / "merged")
    log("main", f"merged without conflict: {json.dumps(owners)}")
    if (HERE / "merged" / "test_shop_api.py").exists():
        output, code = run_unittest(HERE / "merged")
        (HERE / "merged-tests.log").write_text(output, encoding="utf-8")
        log("main", f"tests on the merged result: exit {code}; {' '.join(output.strip().splitlines()[-3:])}")
    (HERE / "run.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
