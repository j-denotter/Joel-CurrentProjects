#!/usr/bin/env python3
"""Code score v3: the parts a tool can measure (SIMPLICITY-SCORE.md). Python 3.9+, stdlib only.

    python score_check.py BASE [HEAD] [--repo PATH] [--json]

BASE and HEAD are git refs. HEAD defaults to WORKTREE: the files as they are now, uncommitted and new files
included (gitignored files left out); the repo's index is not touched. Exit 1 when gate 4 fails, so CI or a hook
can block the change.

Measured: net product lines after the formatter (ruff format, prettier), deletion credit, reach (files with added
lines, new classes, tables, columns, switches, modules), copies of existing code, and gate 4 (files that are not source,
secrets, new dead code via vulture). Left to the grader: gates 1-3, root cause, plain to read, proof, and the
root-cause reach exception. A tool that is not installed is reported as "not measured", never guessed.
"""

import argparse
import difflib
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

CODE = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".ps1", ".css", ".html", ".sql"}
PRETTIER = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".css", ".html"}
TEST = re.compile(r"(^|/)(tests?|__tests__|e2e)/|(^|/)test_[^/]*$|_test\.\w+$|\.(test|spec)\.\w+$")
SKIP = re.compile(r"(^|/)(node_modules|dist|build|vendor)/|\.min\.\w+$")
# Rule 15 is an allow-list: a new file must be one of these, or match a glob in the repo's .lean-source file.
SOURCE_EXT = CODE | {".md", ".toml", ".cfg", ".ini", ".yml", ".yaml", ".example"}
SOURCE_NAME = re.compile(
    r"(^|/)(\.gitignore|\.gitattributes|\.editorconfig|\.lean-source|Dockerfile|Makefile|LICENSE|Caddyfile"
    r"|requirements[^/]*\.txt|package(-lock)?\.json|tsconfig[^/]*\.json|jsconfig\.json|manifest\.json|[^/]*\.schema\.json)$"
)
ASSET = re.compile(r"(^|/)(public|assets|static|icons|images?|img)/(.+/)?[^/]+\.(svg|png|jpe?g|ico|webp|gif|woff2?)$")
SCRATCH = re.compile(r"(^|/)scratch/")
SECRET = re.compile(
    r"""(?i)-----BEGIN [A-Z ]*PRIVATE KEY|\bghp_\w{20,}|\bsk-\w{20,}"""
    r"""|\b(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['"][^'"\s]{8,}['"]"""
)
CONCEPTS = {
    "class": re.compile(r"^\s*(?:export\s+)?(?:default\s+)?class\s+(\w+)"),
    "table": re.compile(
        r"""__tablename__\s*=\s*['"](\w+)|create\s+table\s+(?:if\s+not\s+exists\s+)?["`]?(\w+)""", re.I
    ),
    "column": re.compile(
        r"^\s*(\w+)\s*(?::\s*Mapped\[.*\])?\s*=\s*(?:mapped_column|Column)\(|add\s+column\s+[\"`]?(\w+)", re.I
    ),
    "switch": re.compile(
        r"""(?:os\.environ(?:\.get)?[(\[]|os\.getenv\(|import\.meta\.env\.|process\.env\.)\s*['"]?(\w+)"""
    ),
}
TRIVIAL = re.compile(
    r"^(import |from \S+ import |#|//|/?\*|\"\"\"|'''|else\b|try\b|finally\b|pass$|return;?$|break|continue)"
)
WINDOW = 6  # meaningful lines in a row that count as a copy
# Assistant habits a linter can see, each with the CODING_RULES.md rule it enforces (rule 23: no check without a rule).
HABITS = {
    "BLE001": 11,
    "S110": 11,
    "S112": 11,
    "TRY203": 11,  # blind, swallowed or re-raise-only excepts
    "ERA001": 12,  # commented-out code
    "PIE790": 13,
    "RET504": 13,
    "SIM102": 13,
    "C901": 13,
    "PLR0913": 13,  # needless pass, assign-then-return,
    # nested ifs, too complex, too many parameters
    "F401": 18,
    "F841": 18,  # unused imports and variables
}
SIZE_STEPS = ((0, 35), (15, 30), (40, 22), (80, 12), (150, 5))


def run(cmd, cwd=None, inp=None):
    p = subprocess.run(cmd, cwd=cwd, input=inp, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def git(repo, *args):
    rc, out, err = run(["git", *args], cwd=repo)
    if rc:
        sys.exit("git %s failed: %s" % (" ".join(args), err.strip()))
    return out


def snapshot(repo):
    """A commit of the working tree as it is now, built in a throwaway index so the real one is untouched."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp, "index"))}
        for args in (["read-tree", "HEAD"], ["add", "-A"]):
            subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)
        tree = subprocess.run(
            ["git", "write-tree"], cwd=repo, env=env, check=True, capture_output=True, text=True
        ).stdout.strip()
    return git(repo, "commit-tree", tree, "-p", "HEAD", "-m", "score_check snapshot").strip()


def extract(repo, ref, dest):
    data = subprocess.run(["git", "archive", "--format=tar", ref], cwd=repo, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        t.extractall(dest, filter="data")


def read(path):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return ""
    return None if b"\0" in raw else raw.decode("utf-8", "replace")


def kind(path):
    if Path(path).suffix.lower() not in CODE or SKIP.search(path):
        return "docs" if path.endswith(".md") else "other"
    return "test" if TEST.search(path) else "product"


def changes(repo, base, head):
    for line in git(repo, "diff", "--name-status", "-M", base, head).splitlines():
        parts = line.split("\t")
        status = parts[0][0]
        yield status, parts[1], parts[-1]


def added_lines(repo, base, head):
    """{path: {line number at HEAD: text}} for every added line."""
    out, path, n = {}, None, 0
    for line in git(repo, "diff", "-U0", "--no-color", "-M", base, head).splitlines():
        if line.startswith("+++ "):
            path = None if line[4:] == "/dev/null" else line[6:]
        elif line.startswith("@@"):
            n = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+") and path:
            out.setdefault(path, {})[n] = line[1:]
            n += 1
    return out


def formatted(path, text, notes):
    ext = Path(path).suffix.lower()
    cmd = (
        ["ruff", "format", "--stdin-filename", path, "-"]
        if ext == ".py"
        else ["prettier", "--stdin-filepath", path]
        if ext in PRETTIER
        else None
    )
    if not text or cmd is None:
        return text
    if not shutil.which(cmd[0]):
        notes["missing"].add(cmd[0])
        return text
    rc, out, _ = run(cmd, inp=text)
    if rc:
        notes["unformatted"].append(path)
        return text
    return out


def counts(before, after):
    """(added, removed) meaningful lines; blank lines and indentation don't count."""
    a = [s.strip() for s in before.splitlines() if s.strip()]
    b = [s.strip() for s in after.splitlines() if s.strip()]
    add = rem = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("delete", "replace"):
            rem += i2 - i1
        if op in ("insert", "replace"):
            add += j2 - j1
    return add, rem


def concepts(texts):
    found = {k: set() for k in CONCEPTS}
    for text in texts:
        for line in text.splitlines():
            for k, rx in CONCEPTS.items():
                m = rx.search(line)
                name = m and next((g for g in m.groups() if g), None)
                if name:
                    found[k].add(name)
    return found


def norm(line):
    s = " ".join(line.split())
    return None if len(re.sub(r"[\W_]", "", s)) < 4 or TRIVIAL.match(s) else s


def windows(text):
    lines = [(n, s) for n, s in ((n, norm(t)) for n, t in enumerate(text.splitlines(), 1)) if s]
    for i in range(len(lines) - WINDOW + 1):
        chunk = lines[i : i + WINDOW]
        yield [n for n, _ in chunk], hashlib.sha1("\n".join(s for _, s in chunk).encode()).hexdigest()


def copies(head_dir, files, added):
    """New blocks of WINDOW+ meaningful lines that also appear elsewhere at HEAD: [(file, start, end, other, line)]."""
    index, new = {}, []
    for f in files:
        text = read(head_dir / f) or ""
        for nums, h in windows(text):
            index.setdefault(h, []).append((f, nums[0]))
            if f in added and all(n in added[f] for n in nums):
                new.append((f, nums[0], nums[-1], h))
    found = []
    for f, start, end, h in new:
        other = next(((g, s) for g, s in index[h] if (g, s) != (f, start)), None)
        if not other:
            continue
        if found and found[-1][0] == f and start <= found[-1][2] + 1:
            found[-1] = (f, found[-1][1], max(end, found[-1][2]), *found[-1][3:])
        else:
            found.append((f, start, end, *other))
    return found


def dead_code(tree):
    """Counter of vulture findings as (file, message), or None when vulture is not installed."""
    if not shutil.which("vulture"):
        return None
    _, out, _ = run(["vulture", ".", "--min-confidence", "60", "--exclude", "node_modules,dist,build,.git"], cwd=tree)
    return Counter(m.groups() for m in (re.match(r"(.+?):\d+: (.+)", s) for s in out.splitlines()) if m)


def habits(tree):
    """Counter of ruff findings for HABITS as (file, code), or None when ruff is not installed."""
    if not shutil.which("ruff"):
        return None
    _, out, _ = run(
        [
            "ruff",
            "check",
            ".",
            "--isolated",
            "--select",
            ",".join(HABITS),
            "--output-format",
            "concise",
            "--exit-zero",
            "--no-cache",
        ],
        cwd=tree,
    )
    return Counter(m.groups() for m in (re.match(r"(.+?):\d+:\d+: (\w+\d+)", s) for s in out.splitlines()) if m)


def is_source(path, extra):
    """Rule 15: only source and its docs are committed. scratch/ never is."""
    if SCRATCH.search(path):
        return False
    return bool(
        Path(path).suffix.lower() in SOURCE_EXT
        or SOURCE_NAME.search(path)
        or ASSET.search(path)
        or any(fnmatch.fnmatch(path, g) for g in extra)
    )


def size_points(net):
    return next((pts for limit, pts in SIZE_STEPS if net <= limit), 0)


def check(repo, base, head):
    notes = {"missing": set(), "unformatted": []}
    lines = {k: [0, 0] for k in ("product", "test", "docs")}
    touched, new_modules, before, after, gate = 0, [], [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        bdir, hdir = Path(tmp, "base"), Path(tmp, "head")
        extract(repo, base, bdir)
        extract(repo, head, hdir)
        added = added_lines(repo, base, head)
        extra = [g.strip() for g in (read(hdir / ".lean-source") or "").splitlines() if g.strip() and g[0] != "#"]
        for status, old, new in changes(repo, base, head):
            if status in "ARC" and not is_source(new, extra):
                gate.append("not source (rule 15): %s; move it out, gitignore it, or list it in .lean-source" % new)
            k = kind(new)
            a = "" if status == "A" else read(bdir / old)
            b = "" if status == "D" else read(hdir / new)
            if k == "other" or a is None or b is None:
                continue
            add, rem = counts(formatted(old, a, notes), formatted(new, b, notes))
            lines[k][0] += add
            lines[k][1] += rem
            if k == "product":
                before.append(a)
                after.append(b)
                touched += add > 0
                if status == "A":
                    new_modules.append(new)
        for path, rows in added.items():
            gate += ["possible secret (rule 17): %s:%d" % (path, n) for n, t in rows.items() if SECRET.search(t)]
        tracked = git(repo, "ls-tree", "-r", "--name-only", head).splitlines()
        found_copies = copies(hdir, [f for f in tracked if kind(f) == "product"], added)
        dead_before, dead_after = dead_code(bdir), dead_code(hdir)
        lint_before, lint_after = habits(bdir), habits(hdir)
    old_c, new_c = concepts(before), concepts(after)
    new_concepts = {k: sorted(new_c[k] - old_c[k]) for k in CONCEPTS}
    new_concepts["module"] = new_modules
    n_new = sum(len(v) for v in new_concepts.values())
    dead = None if dead_after is None else sorted((dead_after - dead_before).elements())
    sure = Counter(d for d in dead or [] if int(re.search(r"(\d+)% confidence", d[1]).group(1)) >= 90)
    gate += ["new dead code (rule 18): %s: %s%s" % (*d, " (x%d)" % n if n > 1 else "") for d, n in sure.items()]
    add, rem = lines["product"]
    reach = 15 if touched <= 2 else 9 if touched <= 4 else 3
    return {
        "base": base,
        "head": head,
        "line": "+%d -%d product, %+d tests, files %d" % (add, rem, lines["test"][0] - lines["test"][1], touched),
        "gate4": {"pass": not gate, "failures": gate},
        "size": {"points": size_points(add - rem), "of": 35, "net": add - rem},
        "deletion": {"points": 10 if rem >= 10 else 0, "of": 10, "removed": rem},
        "reach": {"points": max(0, reach - 5 * n_new), "of": 15, "files": touched, "new": new_concepts},
        "one_owner": {
            "points": 0 if found_copies else 15,
            "of": 15,
            "confirm": True,
            "copies": [dict(zip(("file", "start", "end", "copy_of", "line"), c)) for c in found_copies],
        },
        "habits": None
        if lint_after is None
        else ["%s: %s (rule %d)" % (*k, HABITS[k[1]]) for k in sorted((lint_after - lint_before).elements())],
        "possible_leftovers": None if dead is None else ["%s: %s" % d for d in sorted(set(dead) - set(sure))],
        "docs": "%+d" % (lines["docs"][0] - lines["docs"][1]),
        "not_measured": sorted(
            notes["missing"] | ({"vulture"} if dead is None else set()) | ({"ruff"} if lint_after is None else set())
        ),
        "unformatted": notes["unformatted"],
    }


def report(r):
    out = [
        "Code score check %s..%s" % (r["base"], r["head"]),
        "",
        r["line"],
        "",
        "Gate 4 (nothing left behind): " + ("PASS" if r["gate4"]["pass"] else "FAIL"),
    ]
    out += ["  - " + f for f in r["gate4"]["failures"]]
    new = ", ".join("%s %s" % (k, n) for k, names in r["reach"]["new"].items() for n in names) or "none"
    copies_ = r["one_owner"]["copies"]
    rows = [
        ("Size", r["size"], "net %+d product lines after the formatter" % r["size"]["net"]),
        ("Deletion credit", r["deletion"], "%d product lines removed (10 needed)" % r["deletion"]["removed"]),
        ("Reach", r["reach"], "%d files with added lines; new: %s (-5 each)" % (r["reach"]["files"], new)),
        (
            "One owner",
            r["one_owner"],
            ("%d copied block(s), grader confirms" % len(copies_))
            if copies_
            else "no copy of existing code found; grader confirms no second owner",
        ),
    ]
    out += ["", "Measured"] + ["  %-16s %2d/%-2d  %s" % (name, p["points"], p["of"], why) for name, p, why in rows]
    out += ["    copy: %(file)s:%(start)d-%(end)d = %(copy_of)s:%(line)d" % c for c in copies_]
    if r["habits"]:
        out += ["", "New assistant habits (ruff)"] + ["  - " + s for s in r["habits"]]
    if r["possible_leftovers"]:
        out += ["", "Possible leftovers (vulture, below 90%; grader confirms)"]
        out += ["  - " + s for s in r["possible_leftovers"]]
    total = r["size"]["points"] + r["reach"]["points"] + r["one_owner"]["points"] + r["deletion"]["points"]
    out += [
        "",
        "Measured subtotal: %d of 65 (+10 deletion credit)" % total,
        "Grader scores: gates 1-3, root cause (10), plain to read (15), proof (10), the root-cause reach exception",
        "Docs lines: %s (not scored)" % r["docs"],
    ]
    if r["not_measured"]:
        out.append("NOT MEASURED (tool missing): " + ", ".join(r["not_measured"]))
    if r["unformatted"]:
        out.append("Formatter refused (counted as written): " + ", ".join(r["unformatted"]))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base")
    ap.add_argument("head", nargs="?", default="WORKTREE")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    head = snapshot(args.repo) if args.head == "WORKTREE" else args.head
    r = check(args.repo, args.base, head)
    r["head"] = args.head
    print(json.dumps(r, indent=2) if args.json else report(r))
    sys.exit(0 if r["gate4"]["pass"] else 1)


if __name__ == "__main__":
    main()
