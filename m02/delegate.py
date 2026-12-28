"""Hand a job to a sub-agent with a written contract, then check what comes back against that contract.

The sub-agent gets the contract and nothing else. Code enforces the scope, tools and stop limit, and
checks every piece of evidence itself instead of trusting the answer.

python delegate.py     live run of both contracts (subscription CLI)
"""
import ast, difflib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a01"))

from cli_backend import cli_model  # noqa: E402

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-5-6")
REQUIRED = {"goal": None, "scope": ("may_write", "must_not"), "input": ("files",), "tools": None,
            "output": ("status", "summary", "evidence"), "stop": ("max_turns", "done_when", "give_up_when")}
ALL_TOOLS = ("read_file", "write_file", "run_tests", "submit")


def check_contract(contract):
    """A job is not handed out until the contract is complete."""
    problems = []
    for field, parts in REQUIRED.items():
        if not contract.get(field):
            problems.append(f"missing {field}")
        elif parts:
            problems += [f"missing {field}.{p}" for p in parts if p not in contract[field]]
    unknown = [t for t in contract.get("tools", []) if t not in ALL_TOOLS]
    if unknown:
        problems.append(f"unknown tools {unknown}")
    if contract.get("scope", {}).get("may_write") and "write_file" not in contract.get("tools", []):
        problems.append("may_write without write_file")
    return problems


def tool(name, description, properties):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": properties, "required": list(properties),
                             "additionalProperties": False}}


TEXT = {"type": "string"}


def tools_for(contract):
    evidence = {"type": "array", "items": {"type": "object", "required": ["file", "line", "quote"], "properties": {
        "file": TEXT, "line": {"type": "integer"}, "quote": TEXT}}}
    every = {
        "read_file": tool("read_file", "A file with line numbers.", {"path": TEXT}),
        "write_file": tool("write_file", "Replace a file you may write.", {"path": TEXT, "content": TEXT}),
        "run_tests": tool("run_tests", "Run test_shop_api on your copy.", {}),
        "submit": tool("submit", "Return your result and stop.", {
            "status": {"type": "string", "enum": ["done", "blocked"]}, "summary": TEXT, "evidence": evidence,
            "tests_fixed": {"type": "array", "items": TEXT}}),
    }
    return [every[name] for name in contract["tools"]]


def system_for(contract):
    return ("You are a sub-agent. The contract below is all you know about the job. Stay inside it. "
            "Every claim needs evidence that can be checked. End with submit.\n\n" + json.dumps(contract, indent=2))


def safe_source(source):
    """Model-written code will run here: no new imports, no file or process access."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
            if any(n != "itertools" for n in names):
                raise ValueError(f"no new imports: {names}")
        if isinstance(node, ast.Name) and node.id in {"eval", "exec", "open", "__import__", "compile", "getattr"}:
            raise ValueError(f"{node.id} is not allowed")


def test_results(folder):
    """{test method name: passed?}, plus the text output."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run([sys.executable, "-m", "unittest", "test_shop_api", "-v"], cwd=folder, env=env,
                          capture_output=True, text=True, timeout=30)
    text = (done.stdout + done.stderr).replace(str(folder), ".")  # no local paths in published logs
    return {m[0]: m[1] == "ok" for m in re.findall(r"^(test_\w+) .*? \.\.\. (ok|FAIL|ERROR)$", text, re.M)}, text


class Job:
    def __init__(self, contract, folder, log=print):
        problems = check_contract(contract)
        if problems:
            raise ValueError("contract refused: " + "; ".join(problems))
        self.contract, self.folder, self.log = contract, Path(folder), log
        for name in contract["input"]["files"]:
            shutil.copy(HERE / name, self.folder / name)
        self.before, _ = test_results(self.folder)

    def act(self, name, args):
        files, scope = self.contract["input"]["files"], self.contract["scope"]["may_write"]
        if name not in self.contract["tools"]:
            raise ValueError(f"{name} is not in your contract")
        if name == "read_file":
            if args.get("path") not in files:
                raise ValueError(f"your inputs are {files}")
            text = (self.folder / args["path"]).read_text(encoding="utf-8")
            return "\n".join(f"{i}: {line}" for i, line in enumerate(text.splitlines(), 1))
        if name == "write_file":
            if args.get("path") not in scope:
                raise ValueError(f"outside your scope; you may write {scope}")
            safe_source(args["content"])
            (self.folder / args["path"]).write_text(args["content"], encoding="utf-8", newline="\n")
            return "written"
        return test_results(self.folder)[1][-3000:]

    def verify(self, answer):
        """Problems found in the sub-agent's answer. Empty means accepted."""
        problems = []
        if answer.get("status") not in self.contract["output"]["status"]:
            problems.append("status is not one of the allowed values")
        if not str(answer.get("summary", "")).strip():
            problems.append("no summary")
        if answer.get("status") == "blocked":
            return problems
        evidence = answer.get("evidence") or []
        if not evidence:
            problems.append("no evidence")
        for e in evidence:
            path = self.folder / str(e.get("file"))
            if e.get("file") not in self.contract["input"]["files"] or not str(e.get("quote", "")).strip():
                problems.append(f"evidence points outside the inputs or quotes nothing: {e.get('file')}")
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            number = e.get("line")
            if not (isinstance(number, int) and 1 <= number <= len(lines)
                    and e["quote"].strip() == lines[number - 1].strip()):
                problems.append(f"{e['file']}:{number} does not read {e['quote']!r}")
        after, _ = test_results(self.folder)
        fixed = sorted(t for t, ok in after.items() if ok and not self.before.get(t))
        broken = sorted(t for t, ok in self.before.items() if ok and not after.get(t))
        if broken:
            problems.append(f"tests that passed before now fail: {broken}")
        if sorted(answer.get("tests_fixed") or []) != fixed:
            problems.append(f"claimed fixed {answer.get('tests_fixed')} but the run shows {fixed}")
        for name in self.contract["input"]["files"]:
            if name not in self.contract["scope"]["may_write"] and \
                    (self.folder / name).read_bytes() != (HERE / name).read_bytes():
                problems.append(f"{name} was changed outside the scope")
        return problems

    def run(self, model):
        messages = [{"role": "user", "content": "Do the job in your contract."}]
        name = self.contract["name"]
        for turn in range(1, self.contract["stop"]["max_turns"] + 1):
            reply = model(messages, 6000, 240)
            calls = [b for b in reply.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": reply.content})
            if not calls:
                messages.append({"role": "user", "content": "Use your tools; end with submit."})
                continue
            answers = []
            for call in calls:
                bad = False
                try:
                    if call.name == "submit" and len(calls) == 1:
                        problems = self.verify(call.input)
                        if not problems:
                            self.log(f"[{name}] turn {turn}: submit ACCEPTED")
                            return {"accepted": True, "turns": turn, "answer": call.input}
                        out, bad = "rejected: " + "; ".join(problems), True
                    elif call.name == "submit":
                        out, bad = "submit comes alone, after you have seen the other results", True
                    else:
                        out = self.act(call.name, call.input)
                except (ValueError, KeyError, TypeError, SyntaxError, OSError, subprocess.TimeoutExpired) as error:
                    out, bad = str(error), True
                self.log(f"[{name}] turn {turn}: {call.name} {call.input.get('path', '')}"
                         f" -> {'REJECTED: ' + out[:200] if bad else 'ok'}")
                answers.append({"type": "tool_result", "tool_use_id": call.id, "content": out, "is_error": bad})
            messages.append({"role": "user", "content": answers})
        self.log(f"[{name}] STOP: {self.contract['stop']['max_turns']} turns used, nothing accepted")
        return {"accepted": False, "turns": self.contract["stop"]["max_turns"], "answer": None}


def main():
    lines = []

    def log(line):
        print(line, flush=True)
        lines.append(line)

    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    for path in sorted(HERE.glob("contract-*.json"), reverse=True):
        contract = json.loads(path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            job = Job(contract, folder, log)
            log(f"[{contract['name']}] DELEGATE model={MODEL}; before: "
                f"{sum(job.before.values())}/{len(job.before)} tests pass")
            result = job.run(cli_model(system_for(contract), tools_for(contract), MODEL, exe=exe))
            after, output = test_results(folder)
            result["tests_before"] = f"{sum(job.before.values())}/{len(job.before)}"
            result["tests_after"] = f"{sum(after.values())}/{len(after)}"
            result["checked_by_code"] = {"fixed": sorted(t for t, ok in after.items() if ok and not job.before[t]),
                                         "broken": sorted(t for t, ok in job.before.items() if ok and not after.get(t))}
            log(f"[{contract['name']}] after: {result['tests_after']} tests pass; "
                f"fixed: {result['checked_by_code']['fixed']}; broken: {result['checked_by_code']['broken']}")
            for name in contract["scope"]["may_write"]:
                old = (HERE / name).read_text(encoding="utf-8").splitlines(keepends=True)
                new = (Path(folder) / name).read_text(encoding="utf-8").splitlines(keepends=True)
                diff = "".join(difflib.unified_diff(old, new, f"a/{name}", f"b/{name}"))
                (HERE / f"diff-{contract['name']}.diff").write_text(diff, encoding="utf-8", newline="\n")
            (HERE / f"result-{contract['name']}.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "run.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
