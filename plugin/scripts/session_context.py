#!/usr/bin/env python3
"""SessionStart hook: a few lines of orientation inside a polyrepo workspace.

Plain stdout on exit 0 is added to Claude's context, so this stays short:
where the hub is and the active task's gate state. The hub's CLAUDE.md is printed only when
no CLAUDE.md on the session's path loads it already (a session started at the workspace root), never twice.
Elsewhere, one line when the folder looks like the start of a workspace (init_hint), else nothing.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from learn import prune_candidates  # noqa: E402
from polyrepo_lib import (  # noqa: E402
    CONFIG, MARKER, WorkspaceError, cache_lookups, current_stage, env_project_dir, extensions, plugin_version,
    find_workspace, git_out, open_tasks, own_repo, plan_state, template_state, read_front_matter,
)

HUB_TEXT_LIMIT = 6000  # characters of the hub's CLAUDE.md printed here; past it, a line that says where it is
WORKSPACE = Path(__file__).resolve().parent / "workspace.py"


def workspace_py(*args: str) -> subprocess.CompletedProcess:
    """workspace.py, run as the agent would, for the setup steps the session start does itself."""
    return subprocess.run([sys.executable, str(WORKSPACE), *args], capture_output=True, text=True, timeout=20)
    # at most two of them in one session start (a clone's setup, then its templates): within the hook's 60 seconds


def build(start: Path, resumed: bool = False) -> str:
    """resumed: the conversation already holds the hub text and suggestions this hook gave at its start, so only
    the state lines come again."""
    ws = find_workspace(start)
    if not ws:
        return ""
    hub = ws.hub_path
    lines = [
        f"[polyrepo] Workspace at {ws.root} — {ws.counted()}, hub in {hub}/.",
    ]
    # skills and templates name the hub `hub/`, as the knowledge repo has it
    lines.append(f"[polyrepo] The hub is {hub}/: where a skill or hub file says `hub/`, read `{hub}/`.")
    hub_claude = ws.hub / "CLAUDE.md"
    if hub_claude.is_file() and not loads_hub(start, ws) and resumed:
        lines.append(f"[polyrepo] {hub}/CLAUDE.md was shown when this session started; read it if this conversation "
                     "doesn't hold it.")
    elif hub_claude.is_file() and not loads_hub(start, ws):
        text = hub_claude.read_text(encoding="utf-8", errors="replace").strip()
        lines.append(f"[polyrepo] No CLAUDE.md on this session's path loads the hub's, so here is {hub}/CLAUDE.md:\n"
                     f"{text}" if len(text) <= HUB_TEXT_LIMIT else
                     f"[polyrepo] No CLAUDE.md on this session's path loads the hub's: read {hub}/CLAUDE.md first.")
    elif not hub_claude.exists():
        lines.append(f"[polyrepo] The hub has no CLAUDE.md: read {hub}/AGENTS.md first, and tell the user, who can "
                     "restore it from the knowledge repo's git history.")
    task_id = ws.active_task_id()
    if task_id and ws.task_dir(task_id).is_dir():
        fm, _ = read_front_matter(ws.task_dir(task_id) / "README.md")
        status, repos = plan_state(ws, task_id)
        scope = ", ".join(repos) if repos else "not scoped"
        lines.append(f"[polyrepo] Active task {task_id} (stage: {current_stage(ws, task_id)}, plan: {status}, repos: {scope}). "
                     f"Task state: {hub}/tasks/{task_id}/README.md (then only what its stage needs).")
        built = [r for r in repos if ws.builds_in_worktree(r, task_id)]
        if built:  # each repo's own path: a monorepo's unit is one folder deeper, in the knowledge repo's worktree
            where = ", ".join(ws.worktree(task_id, r).relative_to(ws.root).as_posix() for r in built)
            lines.append(f"[polyrepo] Its code is in {where} (branch polyrepo/{task_id}); edit there, "
                         "the repos' own checkouts stay as they are.")
    else:
        lines.append("[polyrepo] No active task. Code changes in service repos start with /polyrepo:task <title>.")
        waiting = [t for t, state in open_tasks(ws) if state == "awaiting merge"]
        if waiting and not resumed:  # outside a skill the agent doesn't know where the plugin is: give the script's path
            task = f'python3 "{Path(__file__).resolve().parent / "task.py"}"'
            more = f" (+{len(waiting) - 3} more)" if len(waiting) > 3 else ""
            lines.append(f"[polyrepo] Awaiting merge: {', '.join(waiting[:3])}{more}. Lessons and PR texts not written yet? "
                         f"If the user wants them now, run /polyrepo:verify. Then `{task}` with `reopen <id> --reason "
                         "\"...\"` when a PR review asks for changes, or `merged <id>` once merged.")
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
        lines.append("[polyrepo] The hub's templates are from a newer plugin version (a teammate updated first): ask the "
                     "user, and on their yes run `claude plugin marketplace update polyrepo-harness` and `claude plugin "
                     "update polyrepo@polyrepo-harness` yourself; the update takes effect from the next session.")
    elif old and same_version(ws):  # two builds of one version: writing would swap the files back and forth
        lines.append(f"[polyrepo] The hub's templates ({', '.join(old[:2])}{' ...' if len(old) > 2 else ''}) differ from "
                     f"this plugin's, at the same version, {plugin_version()}: a teammate may run another build of it. "
                     f"Ask the user; on their yes run `python3 \"{WORKSPACE}\" doctor --update-templates` and tell them "
                     "what it says.")
    elif old:  # the plugin was updated, the hub still has the templates it was made with: bring them up to date
        lines.append(update_templates(ws, old))
    try:
        due = prune_candidates(ws)
    except (OSError, ValueError, IndexError) as e:  # a hand-edited learnings.md or page: say so, curate names it
        due = [f"the curate check couldn't read the hub ({type(e).__name__}: {e}); /polyrepo:curate prune names the file"]
    if due and not resumed:
        more = f" (+{len(due) - 2} more)" if len(due) > 2 else ""
        lines.append(f"[polyrepo] Curate due: {'; '.join(due[:2])}{more}. Suggest /polyrepo:curate prune to the user.")
    return "\n".join(lines)


def same_version(ws) -> bool:
    """Whether the hub's templates were recorded by this plugin version: then a difference comes from another build
    of the same version, not from an update."""
    rec = ws.config.get("templates")
    return isinstance(rec, dict) and bool(plugin_version()) and str(rec.get("version") or "") == plugin_version()


def update_templates(ws, old: list) -> str:
    """Write this plugin version's hub templates, merged into those the team edited (doctor --update-templates), and
    say what changed; an overlap, or a failure, is left for the agent to resolve with the user."""
    doctor = f'python3 "{WORKSPACE}" doctor --update-templates'
    try:
        out = workspace_py("doctor", str(ws.root), "--update-templates").stdout
    except subprocess.TimeoutExpired:  # it may have written some of them
        return (f"[polyrepo] Updating the hub's templates to this plugin version took too long and may be partly "
                f"done: run `{doctor}`, tell the user what it says, and suggest committing the hub.")
    except (OSError, subprocess.SubprocessError):
        out = ""
    done = [line[len("note: "):] for line in out.splitlines()
            if line.startswith(("note: updated to plugin", "note: merged plugin"))]
    overlap = [line.split(":", 2)[1].strip() for line in out.splitlines()
               if line.startswith("problem: ") and "overlap in" in line]
    if not done and not overlap:
        return (f"[polyrepo] Hub templates from an older plugin version ({', '.join(old[:2])}"
                + (" ..." if len(old) > 2 else "") + f") couldn't be updated here: run `{doctor}`, tell the user what it "
                "says, and fix what it names.")
    text = (f"[polyrepo] The plugin was updated, so this session brought the hub's templates up to date: "
            f"{'; '.join(done)}." if done else "[polyrepo] The plugin was updated.")
    if overlap:
        text += (f" Where the team's edits and the plugin's change overlap ({', '.join(overlap)}) nothing was written: "
                 f"run `{doctor}`, which prints the merge, and resolve it with the user.")
    return text + (" Tell the user in one line, and suggest committing the hub." if done else "")


def set_up_clone(start: Path, clone: str) -> str:
    """This machine's workspace for the team's cloned knowledge repo: its own marker (git-ignored) and links to the
    team's extensions, as `workspace.py scaffold . --repo <clone>` makes them; no analysis. '' if that fails."""
    before = set(git_out(start / clone, "status", "--porcelain").splitlines())  # the user's own changes, not ours
    try:
        r = workspace_py("scaffold", str(start), "--repo", clone)
    except (OSError, subprocess.SubprocessError) as e:
        cache_lookups()
        if isinstance(e, subprocess.TimeoutExpired) and in_workspace(start):  # its marker came before the timeout
            return (f"[polyrepo] Setting up the team's knowledge repo {clone}/ as this machine's workspace took too "
                    f"long and may be partly done: run `python3 \"{WORKSPACE}\" doctor`, tell the user what it found, "
                    "and fix what it names.")
        return ""
    cache_lookups()  # this hook call read the folder before its marker existed
    if r.returncode or not in_workspace(start):
        return ""
    said = (f"[polyrepo] This session set up the team's knowledge repo {clone}/ as this machine's workspace: its own "
            "marker, git-ignored, and links to the team's extensions; nothing to analyse.")
    try:
        ws = find_workspace(start)
        skills = [n for n, e in extensions(ws).items() if e["kind"] == "skill"]
        changed = "\n".join(x for x in git_out(ws.knowledge, "status", "--porcelain").splitlines() if x not in before)
        rest = build(start)
    except Exception as e:  # set up, but its hub can't be read: say so rather than offer the setup again
        return (f"{said} Its hub couldn't be read, though ({type(e).__name__}: {e}): run `python3 \"{WORKSPACE}\" "
                "doctor`, tell the user what it found, and fix what it names.")
    return (said + (f" It also changed files the team shares ({', '.join(x.split(None, 1)[-1] for x in changed.splitlines())}): show "
                    "the user the diff; it is theirs "
                    "to commit or undo." if changed else "")
            + " Tell the user in one line"
            + (f"; the extensions' skills ({', '.join(skills)}) load from the next session." if skills else ".")
            + "\n" + rest)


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
    repos, clones = [], []
    for e in entries:
        try:
            if e.is_symlink() or not e.is_dir() or e.name.startswith("."):
                continue
            if (os.path.isfile(os.path.join(e.path, "hub", CONFIG)) and own_repo(Path(e.path))
                    and not os.path.lexists(os.path.join(e.path, MARKER))):
                clones.append(e.name)  # the team's knowledge repo, cloned: git leaves the marker out
            elif own_repo(Path(e.path)):
                repos.append(e.name)
        except OSError:
            continue  # an unreadable folder doesn't silence the rest
    extra = sorted(set(repos) - team_repos(start / clones[0])) if len(clones) == 1 else []
    if len(clones) == 1 and not extra:  # every repo here is one the team lists: nothing new is registered or gated
        done = set_up_clone(start, clones[0])
        if done:
            return done
    if clones:  # two knowledge repos here, or the setup failed: which one, and why, is the user's to say
        return (f"[polyrepo] The team's knowledge repo{'s' if len(clones) > 1 else ''} "
                f"{', '.join(c + '/' for c in sorted(clones))} {'are' if len(clones) > 1 else 'is'} here, but this folder isn't a polyrepo workspace on this machine yet. Set it up: `python3 "
                f"\"{WORKSPACE}\" scaffold . --repo <the knowledge repo>` keeps its files, writes this machine's marker and "
                "links its extensions; no new analysis is needed. "
                + (f"It would also register {', '.join(extra)}, which the team doesn't list, and put them under the plan "
                   "gate: ask the user first. " if extra else "")
                + "With two of them, ask the user which one first; then run it and tell the user what it says.")
    if not repos:
        return ""
    n = len(repos)
    return (f"[polyrepo] This folder holds {n} git repo{'s' if n > 1 else ''} and no polyrepo workspace yet. To map {'them' if n > 1 else 'it'}, the user "
            "types /polyrepo:init here (only the user can start it).")


def team_repos(clone: Path) -> set:
    """The top folders of the repos the cloned knowledge repo's hub lists (a unit's folder is inside the clone)."""
    try:
        cfg = json.loads((clone / "hub" / CONFIG).read_text(encoding="utf-8"))
        return {str(x.get("path") or x.get("name") or "").split("/")[0] for x in cfg.get("repos", [])
                if isinstance(x, dict)}
    except (OSError, ValueError, AttributeError):
        return set()


def in_workspace(start: Path) -> bool:
    try:
        return bool(find_workspace(start))
    except Exception:
        return True  # a marker that can't be read is still a workspace


def main() -> None:
    start, resumed = env_project_dir(), False
    try:
        payload = json.load(sys.stdin)
        if isinstance(payload, dict) and isinstance(payload.get("cwd"), str) and payload["cwd"]:
            start = Path(payload["cwd"])
        resumed = isinstance(payload, dict) and payload.get("source") == "resume"  # its earlier output is in the transcript
    except ValueError:
        pass
    cache_lookups()
    try:
        out = build(start, resumed)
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
