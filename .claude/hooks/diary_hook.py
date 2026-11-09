#!/usr/bin/env python3
"""Connect Claude Code sessions to docs/DIARY.md.

start: put "Pick up here" and "Pending" into a new session's context.
stop:  ask Claude to update the diary once work has gone unrecorded for a while.

The Stop event fires after every reply, so the delay below keeps this from
turning into a diary update per message. Any problem here exits quietly:
the diary should never get in the way of a session.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

DIARY = "docs/DIARY.md"
REMIND_AFTER_SECONDS = 30 * 60
# Taken from this file's location: a session's project path goes stale if the
# folder is renamed while the session is open.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def section(text, heading):
    match = re.search(r"^## {}[ \t]*\n(.*?)(?=^## |\Z)".format(re.escape(heading)), text, re.M | re.S)
    return match.group(1).strip() if match else ""


def _git(root, *args):
    result = subprocess.run(
        ("git",) + args, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    return result.stdout.decode("utf-8", "replace") if result.returncode == 0 else ""


def unrecorded_changes(root):
    """List work newer than the diary's last update."""
    diary_time = (root / DIARY).stat().st_mtime
    names = set(filter(None, _git(root, "ls-files", "-m", "-o", "--exclude-standard", "-z").split("\0")))
    names |= set(filter(None, _git(root, "diff", "--cached", "--name-only", "-z").split("\0")))
    names.discard(DIARY)

    changed = []
    for name in sorted(names):
        path = root / name
        # A deleted file has no timestamp, but is still unrecorded work.
        if not path.exists() or path.stat().st_mtime > diary_time:
            changed.append(name)

    head_time = _git(root, "log", "-1", "--format=%ct").strip()
    head_files = _git(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "HEAD").split()
    if head_time and int(head_time) > diary_time and DIARY not in head_files:
        changed.append("(latest commit)")
    return changed


def on_start(root):
    text = (root / DIARY).read_text(encoding="utf-8")
    branch = _git(root, "branch", "--show-current").strip() or "unknown"
    parts = [
        "Project diary ({}). Current git branch: {}.".format(DIARY, branch),
        "## Pick up here\n" + section(text, "Pick up here"),
        "## Pending\n" + section(text, "Pending"),
    ]
    changed = unrecorded_changes(root)
    if changed:
        parts.append(
            "The diary is out of date. Changes it doesn't cover yet: {}. "
            "Mention this to the user and offer to run the diary skill.".format(", ".join(changed[:15]))
        )
    print(json.dumps({
        "systemMessage": "Loaded \"Pick up here\" from the project diary.",
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n\n".join(parts),
        },
    }))


def on_stop(root, payload):
    # Claude is already responding to this hook, so asking again would loop.
    if payload.get("stop_hook_active"):
        return
    diary_time = (root / DIARY).stat().st_mtime
    if time.time() - diary_time < REMIND_AFTER_SECONDS:
        return
    changed = unrecorded_changes(root)
    if changed:
        print(json.dumps({
            "decision": "block",
            "reason": "Work has changed since {} was last updated ({}). "
                      "Use the diary skill to record it, then finish.".format(DIARY, ", ".join(changed[:15])),
        }))


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        payload = {}
    root = PROJECT_ROOT
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if event == "start":
            on_start(root)
        elif event == "stop":
            on_stop(root, payload)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
