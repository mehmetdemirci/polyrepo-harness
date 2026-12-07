#!/usr/bin/env python3
"""SessionStart hook: a few lines of orientation inside a polyrepo workspace.

Plain stdout on exit 0 is added to Claude's context, so this stays short:
where the hub is, what to read first, and the active task's gate state. The hub's CLAUDE.md is printed only when
no CLAUDE.md on the session's path loads it already (a session started at the workspace root), never twice.
Elsewhere, one line when the folder looks like the start of a workspace (init_hint), else nothing.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learn import prune_candidates  # noqa: E402
from polyrepo_lib import (  # noqa: E402
    CONFIG, MARKER, WORKTREES, WorkspaceError, cache_lookups, current_stage, env_project_dir, extensions,
    find_workspace, open_tasks, own_repo, plan_state, template_state, read_front_matter,
)

HUB_TEXT_LIMIT = 6000  # characters of the hub's CLAUDE.md printed here; past it, a line that says where it is


def build(start: Path) -> str:
    ws = find_workspace(start)
    if not ws:
        return ""
    hub = ws.hub_path
    lines = [
        f"[polyrepo] Workspace at {ws.root} — {ws.counted()}, hub in {hub}/.",
        f"[polyrepo] {hub}/AGENTS.md routes each task type to the few hub files it needs; "
        f"the rest of the hub and the other repos are read on demand.",
    ]
    # skills and templates name the hub `hub/`, as the knowledge repo has it
    lines.append(f"[polyrepo] The hub is {hub}/: where a skill or hub file says `hub/`, read `{hub}/`.")
    hub_claude = ws.hub / "CLAUDE.md"
    if hub_claude.is_file() and not loads_hub(start, ws):
        text = hub_claude.read_text(encoding="utf-8", errors="replace").strip()
        lines.append(f"[polyrepo] No CLAUDE.md on this session's path loads the hub's, so here is {hub}/CLAUDE.md:\n"
                     f"{text}" if len(text) <= HUB_TEXT_LIMIT else
                     f"[polyrepo] No CLAUDE.md on this session's path loads the hub's: read {hub}/CLAUDE.md first.")
    task_id = ws.active_task_id()
    if task_id and ws.task_dir(task_id).is_dir():
        fm, _ = read_front_matter(ws.task_dir(task_id) / "README.md")
        status, repos = plan_state(ws, task_id)
        scope = ", ".join(repos) if repos else "not scoped"
        lines.append(f"[polyrepo] Active task {task_id} (stage: {current_stage(ws, task_id)}, plan: {status}, repos: {scope}). "
                     f"Task state: {hub}/tasks/{task_id}/README.md (read only the current stage's file).")
        if any(ws.builds_in_worktree(r, task_id) for r in repos):
            lines.append(f"[polyrepo] Its code is in {WORKTREES}/{task_id}/ (branch polyrepo/{task_id}); edit there, "
                         "the repos' own checkouts stay as they are.")
    else:
        lines.append("[polyrepo] No active task. Code changes in service repos start with /polyrepo:task <title>.")
        waiting = [t for t, state in open_tasks(ws) if state == "awaiting merge"]
        if waiting:  # outside a skill the agent doesn't know where the plugin is: give the script's path
            task = f'python3 "{Path(__file__).resolve().parent / "task.py"}"'
            lines.append(f"[polyrepo] Awaiting merge: {', '.join(waiting[:3])}. Lessons and PR texts not written yet? "
                         "If the user wants them now, run /polyrepo:verify. A PR review asks for changes: "
                         f"{task} reopen <id> --reason; once merged, {task} merged <id>.")
    exts = extensions(ws)
    if exts:
        required = [n for n, e in exts.items() if e["required"]]
        unlinked = [n for n, e in exts.items() if e["kind"] == "skill" and not (ws.root / ".claude" / "skills" / n).exists()]
        lines.append(f"[polyrepo] Team extensions in {hub}/skills/: {', '.join(exts)}"
                     + (f" (required checks: {', '.join(required)})" if required else "") + "."
                     + (f" Not loaded this session: {', '.join(unlinked)}; run `python3 \"{Path(__file__).resolve().parent / 'workspace.py'}\" "
                        "link-extensions` yourself, then ask the user to start a new session." if unlinked else ""))
    if ws.enforce_plan:
        lines.append("[polyrepo] Plan gate is on: file edits in service repos wait for the active task's approved plan, and close refuses while a checkout changed outside the task's worktrees.")
    newer, t = template_state(ws)
    old = t["update"] + t["merge"]
    if newer and old:
        lines.append("[polyrepo] The hub's templates are from a newer plugin version: tell the user to update the plugin.")
    elif old:  # the plugin was updated, the hub still has the templates it was made with
        doctor = Path(__file__).resolve().parent / "workspace.py"
        lines.append(f"[polyrepo] Hub templates from an older plugin version ({', '.join(old[:2])}"
                     + (" ..." if len(old) > 2 else "") + f"): offer the user to update them; on their yes run "
                     f"`python3 \"{doctor}\" doctor --update-templates` (it merges the plugin's changes into those the "
                     "team edited, keeping its lines, and prints any overlap for you to resolve with the user) and "
                     "suggest committing the hub.")
    try:
        due = prune_candidates(ws)
    except (OSError, ValueError, IndexError):  # a hand-edited learnings.md or page: curate will say what's wrong
        due = []
    if due:
        more = f" (+{len(due) - 2} more)" if len(due) > 2 else ""
        lines.append(f"[polyrepo] Curate due: {'; '.join(due[:2])}{more}. Suggest /polyrepo:curate prune to the user.")
    return "\n".join(lines)


def loads_hub(start: Path, ws) -> bool:
    """Whether Claude Code loads the hub's CLAUDE.md without this hook: a CLAUDE.md from the session's folder up to
    the workspace root is that file, or imports it (`@hub/CLAUDE.md`, `@../polyrepo/hub/CLAUDE.md`)."""
    target = (ws.hub / "CLAUDE.md").resolve()
    root = ws.root.resolve()
    folder = start.resolve()
    folder = folder.parent if folder.is_file() else folder
    for d in (folder, *folder.parents):
        own = d / "CLAUDE.md"
        try:
            if own.is_file() and own.resolve() == target:
                return True
            text = own.read_text(encoding="utf-8", errors="replace") if own.is_file() else ""
        except OSError:
            text = ""
        for line in text.splitlines():
            words = line.strip()[1:].split() if line.strip().startswith("@") else []
            try:
                found = (d / words[0]).resolve() if words else None
                if found and (found == target or ws.in_views(found) and found.name == "CLAUDE.md"
                              and found.parent.name == ws.hub.name):  # a task's worktree loads its copy of the hub
                    return True
            except (OSError, RuntimeError, ValueError):
                continue
        if d == root:
            return False
    return False


def init_hint(start: Path) -> str:
    """Outside a workspace, one line when the folder looks like the start of one: side-by-side git repos (each with
    its own .git folder: not a worktree, a submodule or a link), or the team's hub cloned without this machine's
    marker. Nothing inside a repo, where nested or vendored repos are the repo's own business, nor in the home folder;
    dot folders don't count, as init's estimate doesn't count them."""
    try:
        start, home = start.resolve(), Path.home().resolve()
        if start == home or any((d / ".git").exists() for d in (start, *start.parents) if d != home):
            return ""  # a dotfiles repo in the home folder doesn't make every folder under it a repo
        entries = []
        with os.scandir(start) as it:
            for i, e in enumerate(it):
                if i >= 5000:
                    break
                entries.append(e)
    except (OSError, RuntimeError):
        return ""
    repos, clones = 0, []
    for e in entries:
        try:
            if e.is_symlink() or not e.is_dir() or e.name.startswith("."):
                continue
            if (os.path.isfile(os.path.join(e.path, "hub", CONFIG))
                    and not os.path.lexists(os.path.join(e.path, MARKER))):
                clones.append(e.name)  # the team's knowledge repo, cloned: git leaves the marker out
            elif own_repo(Path(e.path)):
                repos += 1
        except OSError:
            continue  # an unreadable folder doesn't silence the rest
    script = Path(__file__).resolve().parent / "workspace.py"
    if clones:
        return (f"[polyrepo] The team's knowledge repo {clones[0]}/ is here, but this folder isn't a polyrepo workspace "
                f"on this machine yet. Offer to set it up: `python3 \"{script}\" scaffold . --repo {clones[0]}` keeps "
                "its files, writes this machine's marker and links its extensions; no new analysis is needed.")
    if not repos:
        return ""
    return (f"[polyrepo] This folder holds {repos} git repo{'s' if repos > 1 else ''} and no polyrepo workspace yet. To map {'them' if repos > 1 else 'it'}, the user "
            "types /polyrepo:init here (only the user can start it).")


def in_workspace(start: Path) -> bool:
    try:
        return bool(find_workspace(start))
    except Exception:
        return True  # a marker that can't be read is still a workspace


def main() -> None:
    start = env_project_dir()
    try:
        payload = json.load(sys.stdin)
        if isinstance(payload, dict) and isinstance(payload.get("cwd"), str) and payload["cwd"]:
            start = Path(payload["cwd"])
    except ValueError:
        pass
    cache_lookups()
    try:
        out = build(start)
    except WorkspaceError as e:  # two markers, one unreadable: say what the user fixes
        out = (f"[polyrepo] {e} Until then the plan gate blocks edits and commands in this workspace; tell the user "
               "in plain words.")
    except Exception as e:  # a hand-edited hub file: say so rather than start the session without orientation
        out = (f"[polyrepo] A polyrepo workspace, but its hub couldn't be read ({type(e).__name__}: {e}). The plan gate "
               f"still runs. Run `python3 \"{Path(__file__).resolve().parent / 'workspace.py'}\" doctor`, tell the user in plain "
               "words what it found, and offer to run any fix it names.") if in_workspace(start) else ""
    if not out and not in_workspace(start):
        out = init_hint(start)
    if out:
        print(out)


if __name__ == "__main__":
    main()
