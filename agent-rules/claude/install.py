#!/usr/bin/env python3
"""Install lean code as the default for every Claude Code session of this user on this machine.

    python install.py

Copies the lean-code skill to ~/.claude/skills/, the check and the hook to ~/.claude/lean/, registers the Stop hook
in ~/.claude/settings.json, and adds one line to ~/.claude/CLAUDE.md. Safe to run again: it replaces its own files
and never duplicates its settings entry or line. It touches nothing else.
"""

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home() / ".claude"
HOOK = '"%s" "%s"' % (sys.executable, HOME / "lean" / "lean_stop.py")  # absolute: works on Windows and Linux
LINE = (
    "For every task that writes or changes code, follow the lean-code skill and the coding rules in "
    "~/.claude/lean/CODING_RULES.md."
)


def main():
    shutil.copytree(HERE / "skills" / "lean-code", HOME / "skills" / "lean-code", dirs_exist_ok=True)
    (HOME / "lean").mkdir(parents=True, exist_ok=True)
    for f in ("score_check.py", "lean_stop.py"):
        shutil.copy2(HERE / "lean" / f, HOME / "lean" / f)
    shutil.copy2(HERE.parent / "CODING_RULES.md", HOME / "lean" / "CODING_RULES.md")

    settings_path = HOME / "settings.json"
    settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
    stop = settings.setdefault("hooks", {}).setdefault("Stop", [])
    if not any("lean_stop.py" in h.get("command", "") for entry in stop for h in entry.get("hooks", [])):
        stop.append({"hooks": [{"type": "command", "command": HOOK, "timeout": 300}]})
    settings_path.write_text(json.dumps(settings, indent=2) + "\n")

    memory = HOME / "CLAUDE.md"
    text = memory.read_text() if memory.exists() else ""
    if LINE not in text:
        memory.write_text(text + ("\n" if text and not text.endswith("\n") else "") + LINE + "\n")
    print("Installed: skill lean-code, Stop hook, ~/.claude/CLAUDE.md line. New sessions use it.")


if __name__ == "__main__":
    main()
