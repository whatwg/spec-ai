"""Shared `--base` support for the analyzers: report only findings a change introduces.

Each file is analyzed at the working tree and at the merge base of BASE and HEAD, and a finding
counts as new unless the base has a finding with the same rule, message and snippet, ignoring
line numbers (matched as a multiset, so line shifts don't matter). Findings on unchanged lines
caused by an edit elsewhere are kept; a pre-existing finding on an edited line can show up as new.
"""

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def fail(message: str):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


def resolve_base(base: str, path: Path) -> str:
    """Return the merge base of BASE and HEAD in PATH's repo, as a full SHA."""
    cwd = path.resolve().parent
    result = _git(cwd, "merge-base", base, "HEAD")
    if result.returncode != 0:
        fail(f"can't find the merge base of {base} and HEAD in {cwd}: {result.stderr.strip()}")
    return result.stdout.strip()


def base_content(commit: str, path: Path) -> str:
    """Return PATH's content at COMMIT, or "" if it didn't exist there."""
    cwd = path.resolve().parent
    if _git(cwd, "ls-files", "--error-unmatch", "--", path.name).returncode != 0:
        fail(f"{path} isn't tracked by git; run with --base on tracked files such as `source`, "
             "not split_source/ files")
    result = _git(cwd, "show", f"{commit}:./{path.name}")
    return result.stdout if result.returncode == 0 else ""


def key(issue):
    # Messages can cite other lines ("at line 93002"), which shift with unrelated edits.
    message = re.sub(r"\bline \d+", "line N", issue.message)
    return (issue.filename, issue.rule, message, issue.snippet.strip())


def new_issues(head_issues, base_issues):
    """Return (head issues not matched in base, count matched)."""
    remaining = Counter(key(i) for i in base_issues)
    new = []
    matched = 0
    for issue in head_issues:
        k = key(issue)
        if remaining[k] > 0:
            remaining[k] -= 1
            matched += 1
        else:
            new.append(issue)
    return new, matched
