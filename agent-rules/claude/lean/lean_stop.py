#!/usr/bin/env python3
"""Claude Code Stop hook: score the change before an agent may finish (CODING_RULES.md, SIMPLICITY-SCORE.md).

When an agent stops, this scores the working tree against where its branch left the default branch (or HEAD on the
default branch). If the change fails gate 4, copies existing code, grows the code by more than 40 lines, or adds new
concepts or likely leftovers, it is sent back ONCE with the reasons (exit 2). The second stop goes through, so the
agent either fixed it or says why it is needed. Set LEAN_BASE to compare against another ref.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_check  # noqa: E402

GROWTH_LIMIT = 40  # net product lines; above this the size score drops below 22 of 35


def git(cwd, *args):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def base_ref(cwd):
    if os.environ.get("LEAN_BASE"):
        return os.environ["LEAN_BASE"]
    for ref in ("origin/HEAD", "origin/main", "origin/master"):
        fork = git(cwd, "merge-base", "HEAD", ref)
        if fork:
            return fork
    return "HEAD"


def reasons(r):
    out = list(r["gate4"]["failures"])
    out += [
        "copies %(copy_of)s:%(line)d at %(file)s:%(start)d-%(end)d; use the original (rule 2)" % c
        for c in r["one_owner"]["copies"]
    ]
    if r["size"]["net"] > GROWTH_LIMIT:
        out.append(
            "net %+d product lines; find a smaller way or say why each part is needed (rule 19)" % r["size"]["net"]
        )
    new = ["%s %s" % (k, n) for k, names in r["reach"]["new"].items() for n in names]
    if new:
        out.append("new: %s; each costs 5 reach points, so keep only what the spec needs (rule 9)" % ", ".join(new))
    if r["habits"]:
        out.append("habits to remove (ruff code per line, see the lean-code skill): %s" % "; ".join(r["habits"]))
    if r["possible_leftovers"]:
        out.append("possibly unused now (rule 18): %s" % "; ".join(r["possible_leftovers"]))
    return out


def main():
    event = json.load(sys.stdin)
    cwd = event.get("cwd") or os.getcwd()
    if event.get("stop_hook_active") or git(cwd, "rev-parse", "--is-inside-work-tree") != "true":
        return 0
    r = score_check.check(cwd, base_ref(cwd), score_check.snapshot(cwd))
    r["head"] = "WORKTREE"
    if r["line"].startswith("+0 -0 product, +0 tests"):
        return 0
    why = reasons(r)
    if not why:
        return 0
    print("Lean code check: this change is not done yet.\n", file=sys.stderr)
    print("\n".join("- " + w for w in why), file=sys.stderr)
    print(
        "\nFix these, then finish. If one is truly needed, keep it and say why in one line in your final message. "
        "Put this line in that message: " + r["line"],
        file=sys.stderr,
    )
    print("\n" + score_check.report(r), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
