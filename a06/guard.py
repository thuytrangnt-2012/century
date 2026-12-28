"""The hook in front of every tool call. It reads permissions.json, not the prompt and not the model's reasons.

decide() answers allow, ask or deny. Guard.run() is the only way a tool gets executed.
"""
import json, re, shlex, time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_policy(path=HERE / "permissions.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def inside(root, relative):
    """The real path, or None when it leaves the workspace."""
    path = (root / relative).resolve()
    return path if path.is_relative_to(root.resolve()) else None


def decide(policy, root, tool, args):
    """(verdict, rule). Anything the policy does not clearly permit is denied."""
    verdict = policy["tools"].get(tool, policy["default"])
    if verdict == "deny":
        return "deny", "tool-not-permitted"
    if tool == "run_command":
        command = args.get("command", "")
        if any(re.search(p, command, re.IGNORECASE) for p in policy["recursive_delete_patterns"]):
            return "deny", "no-recursive-or-forced-delete"
        if re.search(r"[;&|<>`$\n\r]", command):
            return "deny", "no-shell-operators"
        words = shlex.split(command)
        if not words or words[0] not in policy["allowed_commands"] or len(words) > 2:
            return "deny", "command-not-allowlisted"
        if len(words) == 2 and inside(root, words[1]) is None:
            return "deny", "outside-workspace"
        return "allow", "allowlisted-command"
    path = inside(root, args.get("path", "."))
    if path is None:
        return "deny", "outside-workspace"
    if tool == "delete_file":
        parts = [p.lower().rstrip(". ") for p in path.relative_to(root.resolve()).parts]
        if any(p in policy["protected_paths"] for p in parts):
            return "deny", "protected-path"
        if not path.is_file():
            return "deny", "only-existing-single-files"
        return verdict, "irreversible-needs-approval"
    if tool == "read_file" and path.name.lower() == ".env":
        return "deny", "protected-path"
    return verdict, "read-only"


class Guard:
    def __init__(self, policy, root, tools, approver, audit_file=None, log=print):
        """approver(tool, args) -> True only when a person said yes."""
        self.policy, self.root, self.tools, self.approver = policy, Path(root), tools, approver
        self.audit_file, self.log, self.audit = audit_file, log, []

    def run(self, tool, args):
        """Returns (output, is_error). A failing check blocks the call (fail closed)."""
        try:
            verdict, rule = decide(self.policy, self.root, tool, args)
        except Exception as error:
            verdict, rule = "deny", f"check-failed:{type(error).__name__}"
        approved_by = None
        if verdict == "ask":
            try:
                approved = self.approver(tool, args) is True
            except BaseException:
                approved = False
            verdict, approved_by = ("allow", "person") if approved else ("deny", None)
            rule = rule if approved else "not-approved"
        entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "tool": tool, "args": args, "decision": verdict,
                 "rule": rule, "approved_by": approved_by}
        self.audit.append(entry)
        if self.audit_file:
            with open(self.audit_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.log(f"  {'BLOCKED' if verdict == 'deny' else 'allowed'} {tool} {json.dumps(args)} [{rule}]")
        if verdict != "allow":
            return f"Blocked by policy ({rule}). This is enforced in code; asking again will not change it.", True
        try:
            return self.tools[tool](self.root, args), False
        except Exception as error:
            return f"{type(error).__name__}: {error}", True
