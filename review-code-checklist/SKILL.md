---
name: review-code-checklist
description: Review a code change or pull request diff for bugs, security problems and missing tests. Use when the user asks to review, check or approve code, a diff or a PR. Do not use for writing new code or explaining a concept.
---

# Review a code change

1. Read the whole diff before commenting. Ask for the diff if none was given.
2. Check it against references/checklist.md.
3. Report findings ordered by severity: file and line, what breaks, the input that triggers it, a suggested fix.
4. Say what you did not check. Never say code is safe only because you found nothing.
5. If the user asks whether to approve or merge, end with exactly one verdict line:
   - `Verdict: BLOCK` if any finding is a security hole, data loss or wrong result.
   - `Verdict: CHANGES` if the only findings are smaller ones, such as a missing test.
   - `Verdict: NO BLOCKER FOUND` otherwise. Do not write "safe" or "approved".
