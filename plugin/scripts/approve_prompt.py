#!/usr/bin/env python3
"""UserPromptSubmit hook: the user's commands, taken from what they typed.

`/polyrepo:approve` records plan approval and `/polyrepo:override-review <reason>` overrules the
reviewer: only the user gives these. `/polyrepo:reopen <id> <reason>` reopens a closed task after
a PR review asks for changes (the agent may also run `task.py reopen` when the user passes the review on).

The hook sees the prompt exactly as the user typed it, before the model does, so
an approval can't come from the model's own output. It runs `task.py approve`
(which writes approval.json, bound to the current plan text) and tells Claude the
result. If approval is refused (a missing file, no criteria or an unreadable one, a Proof that doesn't name every AC-n, no scope, an unknown repo, another team's or one not cloned here, no test command, a missing required extension, no active task or a closed one),
nothing is recorded; both the user and Claude see why. Open questions, [TBD] and
template text left in the files are shown as warnings after approval. Any other prompt passes through untouched.

    /polyrepo:approve                     scope = plan.md `repos:`
    /polyrepo:approve booking-api,web     scope given explicitly
    /polyrepo:reopen <id> <reason>        id: the task's folder or the start of it (feature-001); it may be left
                                          out when one task awaits merge
    /polyrepo:override-review <reason>
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import WorkspaceError, env_project_dir, find_workspace, open_tasks, valid_task_id  # noqa: E402

# The command's name ends at a space or the end: `/reopen-issue 1234` is another plugin's command, not this one.
COMMAND = re.compile(r"^\s*/(?:polyrepo:)?(?P<cmd>approve|reopen|override-review)(?=\s|$)\s*(?P<rest>.*)$", re.S)
ID_LIKE = re.compile(r"^[A-Za-z]+-\d+(?:-|$)")  # feature-001, bug-002-seats: a word written as a task id
SCRIPT = str(Path(__file__).resolve().parent / "task.py")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)  # not a hook payload
    m = COMMAND.match(payload.get("prompt") or "")
    if not m:
        sys.exit(0)
    try:
        ws = find_workspace(Path(payload.get("cwd") or env_project_dir()))
    except WorkspaceError as e:
        say(f"[polyrepo] The user typed /polyrepo:{m.group('cmd')}, but nothing changed: {e} Tell the user.",
            f"Nothing changed: {e}")
        sys.exit(0)
    if not ws:
        say(f"[polyrepo] The user typed /polyrepo:{m.group('cmd')} outside a polyrepo workspace (no .polyrepo.json "
            "here or above); nothing changed.", "Run it in the workspace folder, or set one up with /polyrepo:init.")
        sys.exit(0)
    cmd, rest = m.group("cmd"), m.group("rest").strip()
    base = [sys.executable, SCRIPT, "--root", str(ws.root)]
    if cmd == "approve":
        args = base + ["approve", "--by", "user"] + (["--repos", rest.replace(" ", ",")] if rest else [])
        ok = ("The user approved: {out} Recorded in approval.json, bound to the current intent, spec and plan. "
              "Go on with the stage it names, in the scoped repos only.")
    elif cmd == "reopen":
        words = rest.split(None, 1)
        if words and ID_LIKE.match(words[0]):  # the task the user named, or none: never another one
            names = sorted(d.name for d in ws.tasks_dir.iterdir() if d.is_dir()) if ws.tasks_dir.is_dir() else []
            found = [words[0]] if words[0] in names else [n for n in names if n.startswith(words[0] + "-")]
            if len(found) != 1 or not valid_task_id(found[0]):
                say(f"[polyrepo] The user typed /polyrepo:reopen {words[0]}, but no single task has that id; nothing "
                    "changed.", f"No single task {words[0]} in {ws.hub_path}/tasks"
                    + (f" ({', '.join(found)})" if found else "") + ". Usage: /polyrepo:reopen <task id> <reason>")
                sys.exit(0)
            task_id, reason = found[0], (words[1] if len(words) > 1 else "")
        else:
            waiting = [t for t, state in open_tasks(ws) if state != "in progress"]
            task_id, reason = (waiting[0] if len(waiting) == 1 else ""), rest
        if not task_id or not reason:
            say("[polyrepo] The user typed /polyrepo:reopen without a task id and a reason; nothing changed.",
                "Usage: /polyrepo:reopen <task id> <reason, e.g. what the PR review asked for>")
            sys.exit(0)
        args = base + ["reopen", task_id, "--reason", reason]
        ok = ("The user reopened the task: {out} Fix what the PR review asked for, in the same approved scope, "
              "then run /polyrepo:verify.")
    else:
        if not rest:
            say("[polyrepo] The user typed /polyrepo:override-review without a reason; nothing changed.",
                "Usage: /polyrepo:override-review <why the reviewer's finding doesn't apply>")
            sys.exit(0)
        args = base + ["override-review", "--reason", rest]
        ok = "The user overruled the reviewer: {out} Continue at step 6 of /polyrepo:verify (close)."
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        reason = (r.stderr or r.stdout).strip() or f"polyrepo: {cmd} refused."
        say(f"[polyrepo] The user typed /polyrepo:{cmd} but it was refused, so nothing changed: {reason} "
            "Tell the user what to fix.", f"{cmd} refused. {reason}")
    else:
        out = r.stdout.strip()
        say("[polyrepo] " + ok.format(out=out), out)
    sys.exit(0)


def say(context: str, user_message: str) -> None:
    """The model gets the context; the user sees the message in their terminal."""
    print(json.dumps({"systemMessage": user_message,
                      "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}))


if __name__ == "__main__":
    main()
