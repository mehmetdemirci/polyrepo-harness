#!/usr/bin/env python3
"""Deterministic task state for the polyrepo gated SDLC.

Intent → Spec → Plan → (you approve) → Build → Verify → Review → Learn (at close) → Release.
The stage follows from the records (approval, test runs, review, close); nothing sets it by hand.
The model writes the content (intent.md, spec.md, plan.md, verify.md); this script owns the state
transitions so they can't drift:

    task.py new "Add seat hold" --type feature   # create + make active
    task.py new "1 seats left" --type bug --follows feature-001   # a bug a merged task shipped
    task.py status [<id>]                         # active task, stage, gates, criteria; with an id, its timeline
    task.py approve [--repos booking-api,web]     # run by the /polyrepo:approve hook or a human
                                                  # in a terminal; the plan gate blocks the agent
    task.py worktree [--from <branch>]            # .worktrees/<id>/<repo> on branch polyrepo/<id>; --from:
                                                  # its base, if not the checkout's (<repo>=<branch> per repo)
    task.py run <repo>                            # run the repo's approved test command, record the exit code
    task.py check <extension> [--repo <repo>]     # run a required extension's approved check, record it
    task.py check --all                           # every required check in the team's order; stops after the first that fails
    task.py close                                 # the done gate: criteria, test runs, review; then lessons, PRs
    task.py reopen <id> --reason "..."            # a PR review asked for changes: back to Build, same scope
    task.py merged <id>                           # its pull requests are merged: the task is finished
    task.py override-review --reason "..."        # the user overrules the reviewer (blocked for the agent)
    task.py drop --reason "..." [--id <id>]       # abandon a task (its clean worktrees go)
    task.py switch <id>
    task.py list

Run from anywhere inside a polyrepo workspace (or pass --root).
"""

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import (  # noqa: E402
    TEMPLATE_MARKER,
    WorkspaceError,
    APPROVAL,
    EVIDENCE,
    MARKER,
    PACKAGE,
    REVIEW,
    STAGES,
    current_stage,
    reopen_count,
    open_tasks,
    WORKTREES,
    Workspace,
    acceptance_criteria,
    changed_checkouts,
    checkout_states,
    content_tree,
    git_out,
    unreadable_criteria,
    expand_command,
    extension_hash,
    extensions,
    workspace_fingerprint,
    criteria_results,
    find_workspace,
    package_hash,
    plan_state,
    is_git_repo,
    repo_fingerprint,
    valid_task_id,
    read_front_matter,
    split_list,
    today,
    now,
    without_scope_line,
    write_front_matter,
    write_json,
    write_text,
    current_round,
    failures_in_a_row,
    limit_text,
)

IDLE = "_idle"  # the marker's baseline while no task is active (never a task id: those start with a letter or digit)
NEW_SESSION = ("Next task: start it in a new session; the hub carries the context, and a long session re-reads "
               "everything on every turn.")
OPEN_QUESTION = re.compile(r"^\s*- \[ \] .*\?\s*$", re.M)
TYPES = ["feature", "bug", "chore"]


def die(msg: str, code: int = 1) -> None:
    print(f"polyrepo: {msg}", file=sys.stderr)
    sys.exit(code)


def load(args) -> Workspace:
    ws = find_workspace(Path(args.root or Path.cwd()))
    if not ws:
        die("not inside a polyrepo workspace (no .polyrepo.json found). Run /polyrepo:init first.")
    return ws


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "task"


def next_id(ws: Workspace, kind: str) -> str:
    nums = [0]
    if ws.tasks_dir.is_dir():
        for d in ws.tasks_dir.iterdir():
            m = re.match(rf"{kind}-(\d+)", d.name)
            if m:
                nums.append(int(m.group(1)))
    return f"{kind}-{max(nums) + 1:03d}"


def set_readme(ws: Workspace, task_id: str, **fields) -> None:
    readme = ws.task_dir(task_id) / "README.md"
    fm, body = read_front_matter(readme)
    fm.update({k: str(v) for k, v in fields.items()})
    write_front_matter(readme, fm, body)


def set_next_step(ws: Workspace, task_id: str, text: str) -> None:
    """The README's "Next step" line, written where a script knows it (new, approve, close, reopen, merged, drop)."""
    readme = ws.task_dir(task_id) / "README.md"
    if not readme.is_file():
        return
    content = readme.read_text(encoding="utf-8")
    line = f"Next step: {text}"
    content, n = re.subn(r"(?m)^Next step:.*$", lambda m: line, content, count=1)
    if not n:
        content, n = re.subn(r"(?m)^(# .*\n)", lambda m: m.group(1) + "\n" + line + "\n", content, count=1)
    readme.write_text(content if n else content.rstrip("\n") + "\n\n" + line + "\n", encoding="utf-8")


def proven_criteria(text: str) -> set:
    """The criteria a Proof section names: one by one (AC-3) or as a range (AC-1 to AC-6, AC-1–AC-6, AC-1..6), on
    one line (`AC-1` at a line's end and `- AC-4` on the next are two criteria, not a range)."""
    named = set(re.findall(r"(?<![\w-])(AC-\d+)(?![\w-])", text))
    for a, b in re.findall(r"AC-(\d+)(?:[ \t]*(?:to|through|-|\u2013|\u2014)[ \t]*AC-|\.\.(?:AC-)?)(\d+)(?![\w-])", text):
        named |= {f"AC-{n}" for n in range(int(a), int(b) + 1)} if int(b) - int(a) < 100 else set()
    return named


def proof_section(body: str):
    """plan.md's Proof section: from its heading to the next heading of the same or a higher level (its
    `### subheadings` belong to it); None without one."""
    m = re.search(r"(?m)^(#+)[ \t]*Proof\b.*$", body)
    if not m:
        return None
    end = re.compile(r"(?m)^#{1,%d}[ \t]" % len(m.group(1))).search(body, m.end())
    return body[m.start():end.start() if end else len(body)]


def built_in_place(ws: Workspace, task_id: str, others: bool = False) -> set:
    """Repos built in their own checkout: by this task, or (others=True) by every other unfinished task. Their
    checkouts change for those tasks, so the checkout comparison leaves them out."""
    tasks = [t for t, _ in open_tasks(ws) if t != task_id] if others else [task_id]
    return {ws.state_key(r) for t in tasks for r in plan_state(ws, t)[1] if not ws.builds_in_worktree(r, t)}


def owner(ws: Workspace) -> str:
    """Who started the task: the hub's git user, so teammates see who owns what."""
    try:
        out = subprocess.run(["git", "-C", str(ws.hub), "config", "user.name"], capture_output=True, text=True)
        return out.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def cmd_new(ws: Workspace, args) -> None:
    template = ws.tasks_dir / "_template"
    if not template.is_dir():
        die(f"missing task template at {template}. Re-run /polyrepo:init to restore it.")
    follows = getattr(args, "follows", "") or ""
    if follows:  # a bug found after a merge goes back to the task that shipped it: curate asks what let it through
        if args.type != "bug":
            die("--follows is for a bug: it names the merged task that shipped it.", 2)
        names = sorted(d.name for d in ws.tasks_dir.iterdir() if d.is_dir() and not d.name.startswith("_")) \
            if ws.tasks_dir.is_dir() else []
        found = [follows] if follows in names else [n for n in names if n.startswith(follows + "-")]
        if len(found) != 1:  # the folder's own name, or the unique task it starts (`feature-001`); exact case
            die(f"no single task {follows} in {ws.hub_path}/tasks" + (f": {', '.join(found)}" if found else "") + ".", 2)
        follows = found[0]
        earlier = ws.task_dir(follows)
        if not (earlier / "README.md").is_file():
            die(f"no task {follows} in {ws.hub_path}/tasks.", 2)
        if not read_front_matter(earlier / "README.md")[0].get("merged_at"):
            die(f"{follows} isn't merged: a problem found before the merge reopens it "
                f"(`task.py reopen {follows} --reason \"...\"`).", 2)
    task_id = f"{next_id(ws, args.type)}-{slugify(args.title)}"
    target = ws.task_dir(task_id)
    same = []
    for readme in sorted(ws.tasks_dir.glob("*/README.md")):
        fm = read_front_matter(readme)[0]
        if readme.parent.name != "_template" and fm.get("title") == args.title and not (
                fm.get("merged_at") or fm.get("dropped")):
            same.append(readme.parent.name)
    shutil.copytree(template, target)
    for f in target.glob("*.md"):
        text = f.read_text(encoding="utf-8")
        text = text.replace("{{TASK_ID}}", task_id).replace("{{TITLE}}", args.title)
        text = text.replace("{{TYPE}}", args.type).replace("{{DATE}}", today()).replace("{{OWNER}}", owner(ws))
        f.write_text(text, encoding="utf-8")
    if follows:
        fm, body = read_front_matter(target / "README.md")
        fm["follows"] = follows
        write_front_matter(target / "README.md", fm, body)
    parked = ws.active_task_id()
    ws.set_active(task_id)
    idle = ws.task_state("baseline", IDLE)  # shell writes made while no task was active
    # or under the parked task: the new task's baseline must not take them in unseen
    since = ws.task_state("baseline", parked) if parked and parked != task_id else idle
    between = changed_checkouts(ws, since, built_in_place(ws, task_id, others=True)) if since else []
    ws.set_task_state("baseline", IDLE, None)
    ws.set_task_state("baseline", task_id, checkout_states(ws))  # what approval compares with
    note = (f" {parked} is parked; the user resumes it with `/polyrepo:task {parked}`, ideally in a new session (the hub "
            "carries its context; a long session re-reads everything on every turn)." if parked and parked != task_id else "")
    set_next_step(ws, task_id, "intent, spec and plan, with the open questions asked; then the user types /polyrepo:approve.")
    print(f"created {target.relative_to(ws.root)} (active).{note}")
    if follows:
        print(f"It follows {follows}: link that task's spec from the intent; at close, curate proposes what let the "
              "bug through it.")
    if same:
        print(f"An unfinished task has the same title: {', '.join(same)}. If it is the same work, tell the user and "
              f"offer to switch to it (`task.py switch <id>`) and drop this one (`task.py drop --id {task_id} --reason duplicate`).")
    if between:
        when = f"in checkouts {parked} doesn't build in" if parked and parked != task_id else "while no task was active"
        print(f"Changed {when}: {'; '.join(between)}. Tell the user: code changes go through a "
              "task; if they made them, nothing more to do.")


def status_dict(ws: Workspace) -> dict:
    task_id = ws.active_task_id()
    out = {"root": str(ws.root), "hub": ws.hub_path, "active": task_id, "enforcePlan": ws.enforce_plan}
    if task_id and ws.task_dir(task_id).is_dir():
        fm, _ = read_front_matter(ws.task_dir(task_id) / "README.md")
        plan_status, repos = plan_state(ws, task_id)
        out.update({"title": fm.get("title"), "stage": current_stage(ws, task_id), "plan": plan_status, "repos": repos})
        criteria = task_criteria(ws, task_id)
        out["criteria"] = len(criteria)
        out["criteria_met"] = len(criteria) - len(criteria_gaps(ws, task_id))
        record = approval_record(ws, task_id)
        out["approvals"] = record.get("round", 0)
        hashes = [a.get("approved_sha256") for a in record.get("approvals", [])]
        out["rework"] = sum(1 for a, b in zip(hashes, hashes[1:]) if a != b or a is None)
        out["reopened"] = len(record.get("reopened", []))
        out["checks"] = list(record.get("checks") or {})
        out["new_repos"] = [r for r in repos if ws.repo(r).get("planned")]
        out["worktrees"] = [r for r in repos if ws.code_dir(r, task_id) != ws.checkout(r)]
    return out


def timeline(ws: Workspace, task_id: str) -> list:
    """(time, what) for each step the task's records keep, oldest first: approvals and plan versions, test and check
    runs, review verdicts, reopen, close, merge or drop. Records from before full times were kept show their day."""
    d = ws.task_dir(task_id)
    fm = read_front_matter(d / "README.md")[0]
    approval, evidence = approval_record(ws, task_id), load_evidence(ws, task_id)
    try:
        review = json.loads((d / REVIEW).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        review = {}
    out = []
    add = lambda at, what: out.append((str(at or "?"), what))
    if fm.get("created_at"):
        add(fm["created_at"], f"created ({fm.get('type', 'task')}, by {fm.get('owner', 'unknown')})")
    rounds = approval.get("approvals") or ([{"round": approval.get("round", 1), "at": approval.get("approved_at"),
                                             "via": approval.get("via"), "by": approval.get("by")}] if approval else [])
    for a in rounds:
        plan = f", plan {a['plan_file']}" if a.get("plan_file") else ""
        add(a.get("at"), f"approved, round {a.get('round')}, by {a.get('by')} via {a.get('via')}{plan}")
    for r in evidence.get("runs", []):
        if isinstance(r, dict):
            note = " (the code changed while it ran)" if r.get("code_changed") else ""
            add(r.get("at"), f"test {r.get('repo')} `{r.get('command')}`: exit code {r.get('exit_code')}{note}")
    for r in evidence.get("checks", []):
        if isinstance(r, dict):
            add(r.get("at"), f"check {r.get('check')} on {r.get('target')}: exit code {r.get('exit_code')}")
    for v in (review.get("history") or []) + ([review] if review else []):
        if isinstance(v, dict):
            by = f", overruled by {v['overridden_by']} ({v.get('reason')})" if v.get("overridden_by") else ""
            add(v.get("at"), f"review: {v.get('verdict')}{by}")
    for r in approval.get("reopened") or []:
        add(r.get("closed_at"), "closed")
        add(r.get("at"), f"reopened by {r.get('by')}: {r.get('reason')}")
    if approval.get("closed_at"):
        add(approval["closed_at"], "closed")
    if fm.get("merged_at"):
        add(fm["merged_at"], "merged")
    if fm.get("dropped"):
        at, _, why = fm["dropped"].partition(": ")
        add(at, f"dropped: {why}")
    return sorted(out, key=lambda e: e[0])


def print_timeline(ws: Workspace, task_id: str) -> None:
    if not valid_task_id(task_id) or not (ws.task_dir(task_id) / "README.md").is_file():
        die(f"no task {task_id} in {ws.hub_path}/tasks (task.py list).", 2)
    fm = read_front_matter(ws.task_dir(task_id) / "README.md")[0]
    print(f"{task_id} — {fm.get('title')} (stage {current_stage(ws, task_id)}, plan {plan_state(ws, task_id)[0]})")
    for at, what in timeline(ws, task_id):
        print(f"  {at:<19}  {what}")
    plans = sorted((ws.task_dir(task_id) / "plans").glob("plan-*.md"))
    if plans:
        print(f"approved plan versions: {', '.join(f'plans/{p.name}' for p in plans)}")


def cmd_status(ws: Workspace, args) -> None:
    if getattr(args, "id", ""):
        print_timeline(ws, args.id)
        return
    s = status_dict(ws)
    if not s["active"]:
        tasks = open_tasks(ws)
        parked = [t for t, state in tasks if state == "in progress"]
        closed = [t for t, state in tasks if state == "awaiting merge"]
        print("no active task. Start one with /polyrepo:task <title>."
              + (f"\nin progress: {', '.join(parked)}. The user resumes one with `/polyrepo:task <id>`." if parked else "")
              + (f"\nawaiting merge: {', '.join(closed)}. If its lessons or PR texts aren't written yet, finish them "
                 "(run /polyrepo:verify, which resumes at the lessons or, once they are recorded, at the PR texts). If a PR review asks for changes, "
                 "the user passes it on (or types /polyrepo:reopen <id> <reason>) and the agent runs `task.py reopen <id> --reason \"...\"`; "
                 "once the user says it is merged, the agent runs `task.py merged <id>`." if closed else ""))
        return
    repos = ", ".join(s.get("repos") or []) or "(not scoped yet)"
    stages = " → ".join(f"[{x}]" if x == s.get("stage") else x for x in STAGES)
    print(f"active: {s['active']} — {s.get('title')}\n{stages}\n"
          f"plan: {s.get('plan')} | repos: {repos} | acceptance criteria met: {s.get('criteria_met', 0)}/{s.get('criteria', 0)}"
          + (f" | approved {s['approvals']} times" + (f", {s['rework']} after a change to intent, spec or plan (rework)"
                                                      if s.get("rework") else "") if s.get("approvals", 0) > 1 else "")
          + (f" | reopened {plural(s['reopened'], 'time')} after PR review" if s.get("reopened") else "")
          + (f"\nrequired checks: {', '.join(s['checks'])} (task.py check --all, or check <name>)" if s.get("checks") else "")
          + (f"\nnew repos to create: {', '.join(s['new_repos'])}" if s.get("new_repos") else "")
          + (f"\ncode: {', '.join(ws.worktree(s['active'], r).relative_to(ws.root).as_posix() for r in s['worktrees'])}"
             f" (branch {branch(s['active'])})"
             if s.get("worktrees") else ""))


def branch(task_id: str) -> str:
    return f"polyrepo/{task_id}"


def default_branch(folder: Path) -> str:
    """The repo's default branch: origin's HEAD as last fetched, else a local main or master; '' if none. A base
    the team recorded (`workspace.py set-repo --base-branch`) comes first, in start_points."""
    ref = git_out(folder, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")  # origin/main
    if ref:
        return ref.split("/", 1)[-1]
    return next((b for b in ("main", "master") if git_out(folder, "rev-parse", "--verify", "-q", f"refs/heads/{b}")), "")


def parse_starts(values: list) -> dict:
    """`--from <branch>` (every repo) and `--from <repo>=<branch>`: {repo or "": ref}."""
    starts = {}
    for v in values or []:
        repo, _, ref = v.rpartition("=")
        if not ref:
            die(f"--from {v}: name a branch, as `--from main` or `--from <repo>=<branch>`.", 2)
        starts[repo] = ref
    return starts


def start_points(ws: Workspace, task_id: str, scope: list, starts: dict) -> dict:
    """Where each worktree still to make starts: the commit `--from` names, else the repo's recorded base branch. A
    repo with neither is refused until the user names its base once (recorded, the default branch too), so a task
    never starts from whatever its checkout happens to be on."""
    known = {""} | set(scope) | {ws.git_folder(r) for r in scope}
    unknown = [k for k in starts if k not in known]
    if unknown:
        die(f"--from {', '.join(k + '=' for k in unknown)}: not a repo in this task's scope ({', '.join(scope)}).", 2)
    points, ask, seen = {}, [], set()
    for r in scope:
        folder = ws.root / ws.git_folder(r)
        if not ws.builds_in_worktree(r, task_id) or ws.git_folder(r) in seen or (
                ws.view_dir(task_id) / ws.git_folder(r) / ".git").is_file() or git_out(
                folder, "rev-parse", "--verify", "-q", f"refs/heads/{branch(task_id)}"):
            continue
        seen.add(ws.git_folder(r))  # a monorepo's units share one worktree
        units = [u for u in scope if ws.git_folder(u) == ws.git_folder(r)]  # a monorepo's units: one worktree
        named = {starts[u] for u in units if u in starts}
        if len(named) > 1:
            die(f"--from: the units {', '.join(u for u in units if u in starts)} share one worktree of "
                f"{ws.git_folder(r)}, so one branch: name one.", 2)
        ref = next(iter(named), starts.get(ws.git_folder(r), starts.get("")))
        if ref:
            if not git_out(folder, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"):
                die(f"--from {ref}: {ws.git_folder(r)} has no branch or commit {ref} (fetch it first, or name another).", 2)
            points[ws.git_folder(r)] = ref
            continue
        recorded = next((x.get("baseBranch") for x in ws.config.get("repos", [])  # any unit of a shared worktree
                         if ws.git_folder(x.get("name", "")) == ws.git_folder(r) and x.get("baseBranch")), "")
        if recorded:  # the team named the branch its tasks start from: start there, whatever the checkout is on
            ref = next((x for x in (recorded, f"origin/{recorded}")
                        if git_out(folder, "rev-parse", "--verify", "-q", f"{x}^{{commit}}")), "")
            if not ref:
                die(f"{ws.git_folder(r)}'s base branch {recorded} isn't here, nor origin/{recorded} as last fetched: "
                    "fetch it, or record another (`workspace.py set-repo <repo> --base-branch <branch>`).", 2)
            points[ws.git_folder(r)] = ref
            continue
        on, default = git_out(folder, "rev-parse", "--abbrev-ref", "HEAD"), default_branch(folder)
        ask.append(f"{r} ({'a detached HEAD' if on == 'HEAD' else 'on ' + on}; "
                   f"{'default ' + default if default else 'default unknown'})")
    if ask:
        die(f"no base branch recorded for {', '.join(ask)}. Ask the user, once per repo, which branch its tasks start "
            "from: one question for all of them, answered with one branch for every repo or one per repo. Record each "
            "answer with `workspace.py set-repo <repo> --base-branch <branch>`, the default branch too: the repo isn't asked "
            "again. Then run this again. For this task alone, from another branch: `task.py worktree --from <branch>` "
            "(or `--from <repo>=<branch>` per repo).", 2)
    return points


def ensure_view(ws: Workspace, task_id: str, scope: list, starts: Optional[dict] = None) -> list:
    """The task's view of the workspace, made or brought up to date: each scoped repo with a commit as a git
    worktree on branch polyrepo/<id>, from the repo's recorded base or the branch the user chose (a monorepo's units: one
    worktree of the knowledge repo); every other folder linked, loose files copied, the workspace's own folders left
    out. The checkouts stay as they are, and each task's code stays apart. Returns the worktrees it made."""
    points = start_points(ws, task_id, scope, starts or {})
    view = ws.view_dir(task_id)
    for folder in (view.parent, view):
        if folder.is_symlink():
            die(f"{folder.relative_to(ws.root)} is a link; polyrepo keeps it a plain folder of the workspace. "
                "Move it back (or away) first.")
    view.mkdir(parents=True, exist_ok=True)
    own = {ws.git_folder(r): r for r in scope if ws.builds_in_worktree(r, task_id)}
    made = []
    for entry in sorted(ws.root.iterdir()):
        name = entry.name
        # the root's CLAUDE.md and AGENTS.md point at the hub, which the view doesn't have
        if name not in own and (name in (MARKER, "CLAUDE.md", "AGENTS.md") or name.casefold() in ws.own_folders()
                                or (name.startswith(".") and entry.is_dir())):
            continue
        target = view / name
        if name in own:
            if (target / ".git").is_file() and not target.is_symlink():
                continue
            if target.is_symlink():
                target.unlink()
            elif target.exists():
                die(f"{target.relative_to(ws.root)} exists and is not a worktree of {own[name]}; move it away first.")
            subprocess.run(["git", "-C", str(entry), "worktree", "prune"], capture_output=True)  # a deleted folder
            exists = subprocess.run(["git", "-C", str(entry), "rev-parse", "--verify", "-q", f"refs/heads/{branch(task_id)}"],
                                    capture_output=True).returncode == 0
            proc = subprocess.run(["git", "-C", str(entry), "worktree", "add", "-q"]
                                  + (["--no-track"] if not exists and name in points else []) + [str(target)]
                                  + ([branch(task_id)] if exists else ["-b", branch(task_id)] + (
                                      [points[name]] if name in points else [])),
                                  capture_output=True, text=True)
            if proc.returncode:
                die(f"could not make the worktree of {own[name]}: {proc.stderr.strip()}")
            made.append(own[name])
        elif entry.is_dir():
            if not target.exists() and not target.is_symlink():
                target.symlink_to(Path("..", "..", name))
        elif entry.is_file() and (not target.is_file() or target.read_bytes() != entry.read_bytes()):
            shutil.copy2(entry, target)
    if points:  # where each worktree started (its commit too, should the ref go), whichever command made it: for
        # the base shown, close's scope check and the branch close names for the pull requests
        ws.set_task_state("starts", task_id, {**started_from(ws, task_id), **{
            k: {"ref": v, "sha": git_out(ws.root / k, "rev-parse", "--verify", "-q", f"{v}^{{commit}}")}
            for k, v in points.items()}})
    return made


def remove_view(ws: Workspace, task_id: str) -> list:
    """Remove the task's view; a worktree with changes not committed stays (git refuses). Returns what stayed."""
    view = ws.view_dir(task_id)
    if view.parent.is_symlink() or view.is_symlink():  # never empty a folder somewhere else
        return [f"{WORKTREES}/{task_id} (a link)"] if view.exists() else []
    kept = []
    for entry in sorted(view.iterdir()) if view.is_dir() else []:
        if entry.is_symlink() or entry.is_file():
            entry.unlink()
        elif (entry / ".git").is_file() and subprocess.run(
                ["git", "-C", str(ws.root / entry.name), "worktree", "remove", str(entry)],
                capture_output=True).returncode == 0:
            continue
        else:
            kept.append(f"{WORKTREES}/{task_id}/{entry.name}")
    for folder in (view, view.parent):
        try:
            folder.rmdir()
        except OSError:
            pass
    return kept


def started_from(ws: Workspace, task_id: str) -> dict:
    """Where each worktree started (the repo's recorded base, or the branch `--from` named): {git folder: {"ref": as
    named, "sha": its commit}}."""
    return {k: v for k, v in ws.task_state("starts", task_id).items() if isinstance(v, dict)} if task_id else {}


def upstream_of(folder: Path, ref: str) -> str:
    """What a base is compared with, as last fetched: the checkout's branch's upstream (no ref), a local branch's
    upstream, or a remote-tracking branch itself; '' for a commit or tag, which has none."""
    if not ref:
        return "@{upstream}"
    if git_out(folder, "rev-parse", "--verify", "-q", f"refs/heads/{ref}"):
        return f"{ref}@{{upstream}}"
    return ref if git_out(folder, "rev-parse", "--verify", "-q", f"refs/remotes/{ref}") else ""


def behind_upstream(ws: Workspace, repos: list, base, task_id: str = "", points: Optional[dict] = None) -> list:
    """Repos whose base branch's upstream, as last fetched (no fetch here), has commits `base(repo)` lacks: the
    branch the task started from (the repo's recorded base, or the one --from named)."""
    behind, seen = [], set()
    started = {k: v["ref"] for k, v in started_from(ws, task_id).items() if v.get("ref")}
    started.update(points or {})
    for r in repos:
        if ws.git_folder(r) in seen:
            continue  # a monorepo's units share one checkout
        seen.add(ws.git_folder(r))
        upstream = upstream_of(ws.root / ws.git_folder(r), started.get(ws.git_folder(r), ""))
        n = git_out(ws.root / ws.git_folder(r), "rev-list", "--count", f"{base(r)}..{upstream}") if upstream else ""
        if n and n != "0":
            behind.append(f"{ws.git_folder(r) if ws.is_unit(r) else r} ({n} behind)")
    return behind


def cmd_worktree(ws: Workspace, args) -> None:
    task_id = require_active(ws)
    status, scope = plan_state(ws, task_id)
    if status != "approved":
        die(f"the plan is {status}, not approved, and the worktrees come with the approval: "
            f"{approval_way(task_id, status)}.", 2)
    if not any(ws.builds_in_worktree(r, task_id) for r in scope):
        print(f"{task_id} builds in place, in {', '.join(scope)}: a new repo, or one without a commit, has nothing to "
              "branch a worktree from.")
        return
    starts = parse_starts(args.start)
    points = start_points(ws, task_id, scope, starts)
    behind = behind_upstream(ws, [r for r in scope if ws.builds_in_worktree(r, task_id)
                                  and not (ws.worktree(task_id, r) / ".git").is_file()],
                             lambda r: branch(task_id) if git_out(ws.root / ws.git_folder(r), "rev-parse", "--verify", "-q",
                                                                  f"refs/heads/{branch(task_id)}")
                             else points.get(ws.git_folder(r), "HEAD"), task_id, points)
    made = ensure_view(ws, task_id, scope, starts)  # it records where each new worktree started
    if starts and not points:
        print("--from changes nothing here: " + (f"{', '.join(made)} came back from the task's branch, left from "
                                                 "before" if made else "each worktree of this task exists already")
              + ", and a worktree on an existing branch starts from it.")
    points = {k: v.get("sha") or "HEAD" for k, v in started_from(ws, task_id).items()}
    here = [r for r in scope if ws.code_dir(r, task_id) != ws.checkout(r)]
    new = [r for r in scope if r not in here]
    def base(r: str) -> str:  # where the branch meets the checkout: a checkout not pulled since a merge is an old base
        sha = subprocess.run(["git", "-C", str(ws.root / ws.git_folder(r)), "merge-base", branch(task_id),
                              points.get(ws.git_folder(r), "HEAD")],
                             capture_output=True, text=True).stdout.strip()[:7]
        where = ws.worktree(task_id, r).relative_to(ws.root).as_posix()  # a unit's folder: not .worktrees/<id>/<unit>
        return f"{r} in {where} on branch {branch(task_id)}" + (f", from {sha}" if sha else "")
    print(f"{task_id} builds in {WORKTREES}/{task_id}/: "
          + ("; ".join(base(r) for r in here) or "no worktrees")
          + (f" (made now: {', '.join(made)})" if made else "") + ". The checkouts stay as they are. "
          "A new worktree has no dependencies installed and none of the repo's git-ignored files (.env, local "
          "settings): set them up there before its tests."
          + (" The other repos appear there as links to their checkouts, to read; the plan scope decides where code "
             "changes." if any(p.is_symlink() for p in ws.view_dir(task_id).iterdir()) else "")
          + (f" Created in place, with nothing to branch from: {', '.join(new)}." if new else ""))
    if behind:
        print(f"Behind their upstream as last fetched: {', '.join(behind)}. Each worktree starts from the repo's base "
              "branch, the branch named with --from, or the task's branch left from before, so it builds on an old base: tell the user before "
              "building on it.")


def approval_way(task_id: str, status: str) -> str:
    """What moves a plan that isn't approved on, by its status."""
    if status == "changed":
        return "intent, spec or plan was edited after the approval: undo the edit, or the user types /polyrepo:approve again"
    if status == "closed":
        return (f"{task_id} is closed; if a PR review asks for changes, the user passes it on and the agent runs "
                f"`task.py reopen {task_id} --reason \"...\"`")
    return "write intent, spec and plan, then the user types /polyrepo:approve"


def require_active(ws: Workspace) -> str:
    task_id = ws.active_task_id()
    if not task_id or not ws.task_dir(task_id).is_dir():
        die("no active task.")
    return task_id


def cmd_approve(ws: Workspace, args) -> None:
    task_id = require_active(ws)
    if plan_state(ws, task_id)[0] == "closed":
        die(f"{task_id} is closed. If a PR review asked for changes, pass it on to the agent or type `/polyrepo:reopen {task_id} <reason>`.", 2)
    task_dir = ws.task_dir(task_id)
    warnings, drafts = [], []
    for name in PACKAGE:
        f = task_dir / name
        if not f.is_file():
            die(f"{name} is missing. You approve intent, spec and plan together: write all three.", 2)
        text = read_front_matter(f)[1]
        if OPEN_QUESTION.search(text) or "[TBD" in re.sub(r"<!--.*?-->", "", text, flags=re.S):  # `[TBD: …]` too
            warnings.append(name)
        if TEMPLATE_MARKER in f.read_text(encoding="utf-8"):
            drafts.append(name)
    unreadable = unreadable_task_criteria(ws, task_id)
    if unreadable:
        die("spec.md has criteria that don't read as `- AC-n: <outcome>` (an id, an optional (note), then a colon), "
            "or an id given twice: " + "; ".join(unreadable), 2)
    if not task_criteria(ws, task_id):
        die("spec.md has no acceptance criteria. State the outcome as observable results, one per line "
            "(`- AC-1: ...`), each with how it will be proven.", 2)
    plan = task_dir / "plan.md"
    fm, body = read_front_matter(plan)
    proof = proof_section(body)
    if proof is None:
        die("plan.md has no Proof section: add `## Proof`, naming per criterion the test (new or existing) and the "
            "repo it runs in.", 2)
    named = proven_criteria(proof)
    unproven = [ac for ac, _ in task_criteria(ws, task_id) if ac not in named]
    if unproven:
        die(f"plan.md › Proof doesn't say how {', '.join(unproven)} will be proven: name, per criterion, the test "
            "(new or existing) and the repo it runs in.", 2)
    repos = split_list(args.repos) if args.repos else split_list(fm.get("repos", ""))
    if not repos:
        die("no repos in scope. List every repo the plan touches in plan.md `repos:` or pass --repos.", 2)
    unknown = [r for r in repos if r not in ws.repo_names()]
    if unknown:
        peer = [r for r in unknown if ":" in r]
        die(f"unknown repos in scope: {', '.join(unknown)}. Known: {', '.join(ws.repo_names()) or 'none registered yet'}"
            + (". Register a repo the task will create with `workspace.py set-repo <repo> --planned`"
               if len(peer) < len(unknown) else "")
            + (f". {', '.join(peer)} is another team's repo (`<team>:<repo>`, from a peer hub): polyrepo doesn't change "
               "it. Name it in the plan as a dependency on that team, agreed with them, and leave it out of `repos:`."
               if peer else ""))
    # The test command per repo is approved with the plan: it is what counts as evidence at close.
    tests = {r: ws.repo(r).get("test", "") for r in repos}
    missing = [r for r, t in tests.items() if not t]
    if missing:
        die(f"no test command for {', '.join(missing)}: the approval fixes the command that proves each repo works. "
            f"Record it with `workspace.py set-repo <repo> --test \"<cmd>\"`, show it to the user, approve again.", 2)
    uncloned = [r for r in repos if not ws.repo(r).get("planned") and not ws.checkout(r).exists()]
    if uncloned:  # only a planned repo is created in Build; any other is the team's, and builds from its clone
        die(f"registered but not cloned here: {', '.join(uncloned)}. Clone it next to the others, then approve again.", 2)
    # Required extensions are fixed with the plan too: their command and their files as they are now.
    found = extensions(ws)
    lost = [n for n, e in (ws.config.get("extensions") or {}).items()
            if isinstance(e, dict) and e.get("required") and n not in found]
    if lost:
        die(f"required extensions missing from {ws.hub_path}/skills: {', '.join(lost)}. Restore them, or the user "
            "removes them from polyrepo.json `extensions`, before approval.", 2)
    checks = {n: {"command": e["command"], "scope": e["scope"], "sha256": extension_hash(e["path"])}
              for n, e in found.items() if e["required"]}
    fm["repos"] = ", ".join(repos)  # approval.json alone says the plan is approved
    write_front_matter(plan, fm, body)
    approval = {"task": task_id, "repos": repos, "tests": tests, "checks": checks, "approved_at": now(), "by": owner(ws),
                "via": args.by, "approved_sha256": package_hash(task_dir),
                "round": approval_record(ws, task_id).get("round", 0) + 1}
    previous = approval_record(ws, task_id)
    if previous.get("reopened"):  # keep the history of PR-review reopens
        approval["reopened"] = previous["reopened"]
    # Each round's who and how, so a later approval from the prompt doesn't hide an earlier one from the terminal.
    approval["plan_file"] = archive_plan(task_dir, approval["round"], previous)
    approval["approvals"] = previous.get("approvals", []) + [
        {"round": approval["round"], "via": args.by, "by": approval["by"], "at": approval["approved_at"],
         "approved_sha256": approval["approved_sha256"], "plan_file": approval["plan_file"] or "plan.md"}]
    # Worktree or in place is decided once per repo: a repo's first commit made in place doesn't move it.
    before = set(previous.get("repos", [])) if isinstance(previous.get("worktrees"), list) else set()
    approval["worktrees"] = [r for r in repos if (r in previous["worktrees"] if r in before
                                                  else ws.builds_in_worktree(r))]
    approval["approved_plan"] = (task_dir / "plan.md").read_text(encoding="utf-8")
    approval["reopens_seen"] = len(previous.get("reopened", []))
    # Shell writes aren't read by the gate: git shows them. Checkouts that changed since the task started (or since
    # the last approval) are named here, and this approval's state is what close compares with.
    baseline = ws.task_state("baseline", task_id)
    skip = built_in_place(ws, task_id, others=True) | (built_in_place(ws, task_id) if previous else set())
    early = changed_checkouts(ws, baseline, skip) if baseline else []
    write_json(ws.task_dir(task_id) / APPROVAL, approval)
    ws.set_task_state("baseline", task_id, checkout_states(ws))
    stage = current_stage(ws, task_id)  # approved again unchanged: the records made for this package may still count
    same = (previous.get("tests") == tests and previous.get("checks") == checks
            and sorted(previous.get("repos", [])) == sorted(repos))
    kept = "the test runs and review" if stage == "review" else "the test runs"
    set_next_step(ws, task_id, f"build (round {approval['round']} approved {today()}), then the agent runs /polyrepo:verify."
                  if stage == "build" else f"{stage} (round {approval['round']} approved {today()}): "
                  + (f"{kept} recorded for this package still count; " if same else
                     "the tests, checks or scope changed, so close names what to run again; ")
                  + "the agent goes on with /polyrepo:verify.")
    evidence = "; ".join(f"{r}: `{t}`" for r, t in tests.items())
    required = (" Required checks: " + "; ".join(f"{n}: `{c['command']}`" for n, c in checks.items()) + "."
                if checks else "")
    planned = [r for r in repos if ws.repo(r).get("planned")]
    new = f" New repos to create: {', '.join(planned)}." if planned else ""
    print(f"{task_id}: intent, spec and plan approved for {', '.join(repos)}; stage -> {stage}. "
          f"Tests that must pass at close: {evidence}.{required}{new} "
          + ("Go on with /polyrepo:verify: the records above still count where nothing changed. " if stage != "build"
             else "")
          + ("" if stage != "build" else
             ("Keep building in the task's worktrees." if all(ws.code_dir(r, task_id) != ws.checkout(r)
                                                              for r in approval["worktrees"])
              else "Build in the task's worktrees: run `task.py worktree` first.") if approval["worktrees"] else
             "Build in place: no repo in scope has a commit to branch a worktree from.")
          + (f" Approved plan kept as {approval['plan_file']}." if approval["plan_file"] else ""))
    if warnings:
        print(f"Approved with open questions or [TBD] items in {', '.join(warnings)}: the user chose to go ahead. "
              "Settle them as you build and note each answer in the task README › Notes: editing intent, spec or plan "
              "now would void this approval.")
    if drafts:
        print(f"Still the template in parts: {', '.join(drafts)}. Tell the user what is unwritten; they may want to "
              "finish it and approve again.")
    left = [r for r in previous.get("repos", []) if r not in repos and not ws.is_unit(r)
            and (ws.view_dir(task_id) / r).is_dir() and not (ws.view_dir(task_id) / r).is_symlink()]
    if left:
        print(f"Out of scope now: {', '.join(left)}. Its worktree stays in {WORKTREES}/{task_id}/ with what was built "
              "there; close, its tests, its review and the pushes after it take none of it. Tell the user; what should "
              "ship goes into a repo in scope or a task of its own.")
    if early:
        print(f"Changed {'since the last approval' if previous else 'since the task started'}, before this approval: "
              f"{'; '.join(early)}. Tell the user: code comes after an approved plan. This approval takes the "
              "checkouts as they are now as the starting point close compares with.")


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def archive_plan(task_dir: Path, round_no: int, previous: dict) -> str:
    """Once a plan is approved in a changed form, keep each approved version as plans/plan-NN-<context>.md.

    The first approval keeps no copy: plan.md is the plan. The first revision also keeps the plan it replaces,
    as plan-01-initial.md, from the text recorded at the previous approval."""
    current = (task_dir / "plan.md").read_text(encoding="utf-8")
    before = previous.get("approved_plan")
    if round_no == 1 or before is None or without_scope_line(before) == without_scope_line(current):
        return previous.get("plan_file", "")  # the scope line approval writes is no new version
    (task_dir / "plans").mkdir(exist_ok=True)
    if not previous.get("plan_file"):
        (task_dir / "plans" / "plan-01-initial.md").write_text(before, encoding="utf-8")
    if len(previous.get("reopened", [])) > previous.get("reopens_seen", 0):
        context = previous["reopened"][-1].get("reason", "")  # approved again after a PR review
    else:
        context = "revision"
    slug = "-".join(re.findall(r"[a-z0-9]+", context.lower())[:5]) or "revision"
    name = f"plans/plan-{len(list((task_dir / 'plans').glob('plan-*.md'))) + 1:02d}-{slug}.md"  # no gaps for unchanged rounds
    (task_dir / name).write_text(current, encoding="utf-8")
    return name


def approval_record(ws: Workspace, task_id: str) -> dict:
    try:
        return json.loads((ws.task_dir(task_id) / APPROVAL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def unreadable_task_criteria(ws: Workspace, task_id: str) -> list:
    spec = ws.task_dir(task_id) / "spec.md"
    return unreadable_criteria(read_front_matter(spec)[1]) if spec.is_file() else []


def task_criteria(ws: Workspace, task_id: str) -> list:
    """The task's acceptance criteria, from spec.md."""
    spec = ws.task_dir(task_id) / "spec.md"
    return acceptance_criteria(read_front_matter(spec)[1]) if spec.is_file() else []


def load_evidence(ws: Workspace, task_id: str) -> dict:
    f = ws.task_dir(task_id) / EVIDENCE
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": []}


def cell(text: str) -> str:
    """Text for a Markdown table cell: a `|` in it (a piped test command) doesn't end the cell."""
    return text.replace("|", "\\|")


def add_verify_row(ws: Workspace, task_id: str, row: str) -> None:
    """Show the latest run per repo and command in verify.md's evidence table; evidence.json keeps every run."""
    verify = ws.task_dir(task_id) / "verify.md"
    lines = verify.read_text(encoding="utf-8").splitlines() if verify.is_file() else []
    cells = lambda line: re.split(r"(?<!\\)\|", line)
    key = cells(row)[:3]  # "", " <repo> ", " <command> "
    same = next((i for i, l in enumerate(lines) if l.startswith("|") and cells(l)[:3] == key), None)
    if same is not None:
        lines[same] = row
        write_text(verify, "\n".join(lines) + "\n")
        return
    head = next((i for i, l in enumerate(lines) if l.startswith("## Evidence")), None)
    if head is None:
        lines += ["", "## Evidence per repo", "| Repo | Command | Result (exit code / summary) |", "|---|---|---|"]
        head = len(lines) - 3
    at = head + 1
    while at < len(lines) and not lines[at].startswith(("|", "#")):  # past the comment to the table
        at += 1
    while at < len(lines) and lines[at].startswith("|"):  # after the table's last row
        at += 1
    lines.insert(at, row)
    write_text(verify, "\n".join(lines) + "\n")


def cmd_run(ws: Workspace, args) -> None:
    task_id = require_active(ws)
    status, scope = plan_state(ws, task_id)
    if status != "approved":
        die(f"the plan is {status}, not approved: {approval_way(task_id, status)}.", 2)
    if args.repo not in scope:
        die(f"{args.repo} is not in the approved scope ({', '.join(scope)}).", 2)
    entry = ws.repo(args.repo)
    command = approved_tests(ws, task_id).get(args.repo) or entry.get("test", "")
    if not command:
        die(f"no test command for {args.repo}. Record it with `workspace.py set-repo {args.repo} --test '<cmd>'`.", 2)
    evidence = load_evidence(ws, task_id)
    this_round = current_round(ws, task_id)
    mine = [r for r in evidence["runs"] if isinstance(r, dict) and r.get("repo") == args.repo
            and r.get("command") == command]
    at_limit(ws, failures_in_a_row(mine, this_round), f"the tests of {args.repo}")
    ensure_view(ws, task_id, scope)
    repo_dir = ws.code_dir(args.repo, task_id)
    folder_problem(ws, args.repo, task_id)
    started, before = time.time(), repo_fingerprint(repo_dir)
    code, summary = stream(command, repo_dir)
    after = repo_fingerprint(repo_dir)
    run = {"repo": args.repo, "command": command, "exit_code": code, "at": now(),
           "seconds": round(time.time() - started, 1), "summary": summary,
           "approved_sha256": package_hash(ws.task_dir(task_id)), "code_sha256": after if after == before else "",
           "reopens": reopen_count(ws, task_id), **this_round}
    if after != before:
        run["code_changed"] = True  # an edit while it ran, or files the tests write that git doesn't ignore
    evidence["runs"].append(run)
    write_json(ws.task_dir(task_id) / EVIDENCE, evidence)
    add_verify_row(ws, task_id, f"| {args.repo} | `{cell(command)}` | exit code {code}"
                                f"{' · ' + cell(shown(summary)) if summary else ''} |")
    print(f"\n{args.repo}: exit code {code}, recorded in {EVIDENCE}")
    if after != before:
        print(CHANGED_WHILE_RUNNING.format(what="the tests ran"))
    limit_note(ws, failures_in_a_row(mine + [run], this_round), f"the tests of {args.repo}")
    sys.exit(0 if code == 0 else 1)


CHANGED_WHILE_RUNNING = ("The code changed while {what} (an edit made meanwhile, or files they write that git doesn't "
                         "ignore), so close won't count this run. Run it again with no edits in between; if it writes "
                         "files, have the user git-ignore them.")


def at_limit(ws: Workspace, n: int, what: str) -> None:
    """Refuse another try once `what` failed gates.maxRounds times in a row in this round: the user decides."""
    if ws.max_rounds and n >= ws.max_rounds:
        print(limit_text(ws, n, what), file=sys.stderr)
        sys.exit(2)


def limit_note(ws: Workspace, n: int, what: str) -> None:
    if ws.max_rounds and n >= ws.max_rounds:
        print(limit_text(ws, n, what))


def folder_problem(ws: Workspace, label: str, task_id: str) -> None:
    """A scoped repo must exist and be its own git repo (a unit: a folder of the knowledge repo's): its fingerprint is
    what runs and reviews are bound to."""
    if not ws.code_dir(label, task_id).is_dir():
        die(f"{label} doesn't exist here: a planned repo is created in Build first; any other, clone it next to the "
            "others.", 2)
    if not is_git_repo(ws.git_top(label, task_id)):
        die(f"{label} has no .git of its own, so its changes can't be tracked: run `git init` in it first.", 2)


# `Failed:     0` (dotnet pads the numbers); not `A total of 1 test files matched` (dotnet's file count)
COUNTS = re.compile(r"(?i)\b(pass(ed|es)?|fail(ed|s|ures?)?|skip(ped|s)?|succeeded|tests?|total|todo|cancelled)\b"
                    r"\W{0,8}\d"
                    r"|\b\d+\s+(pass(ed|ing)?|fail(ed|ing|ures?)?|skip(ped)?|flaky|tests?|pending)\b(?!\s+files?\b)")


def summary_of(tail) -> str:
    """The lines of a run's tail that give its counts (passed, failed, skipped), else its last line: a runner whose
    last line is a duration (`node --test`) must still show that a test was skipped."""
    counts = [line.strip(" \t#ℹ✔✖-") for line in tail
              if COUNTS.search(line) and not re.search(r"\d\s*%", line)]  # not a coverage row: `TOTAL 10 2 80%`
    return " · ".join(counts[-6:]) if counts else (tail[-1] if tail else "")


SHOWN = 300  # characters of a run's summary in verify.md's table; evidence.json keeps it whole


def shown(summary: str) -> str:
    """A run's summary for verify.md: a long one (a reporter's last line, minified JSON) is cut, and says so."""
    if len(summary) <= SHOWN:
        return summary
    return f"{summary[:SHOWN]} … (+{len(summary) - SHOWN} characters; the whole summary is in {EVIDENCE})"


def stream(command: str, cwd: Path):
    """Run a command, echo its output, return (exit code, its summary: the counts, else the last line)."""
    try:
        shown = os.path.relpath(str(cwd))
    except ValueError:  # another drive, on Windows
        shown = str(cwd)
    print(f"$ cd {shown if not shown.startswith('..') else cwd} && {command}", flush=True)
    tail = collections.deque(maxlen=60)  # a coverage table can follow the counts
    proc = subprocess.Popen(command, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace")
    for line in proc.stdout:
        print(line, end="", flush=True)
        if line.strip():
            tail.append(line.rstrip())
    return proc.wait(), summary_of(list(tail))


def approved_checks(ws: Workspace, task_id: str) -> dict:
    return approval_record(ws, task_id).get("checks") or {}


def check_targets(ws: Workspace, task_id: str, scope: list, check: dict) -> list:
    """(label, folder, fingerprint) per place a check runs: each scoped repo, or once for the workspace, in the
    task's view when it has one."""
    if check.get("scope") == "workspace":
        view = ws.view_dir(task_id)
        return [("workspace", view if view.is_dir() else ws.root, workspace_fingerprint(ws, scope, task_id))]
    out = []
    for r in scope:
        folder = ws.code_dir(r, task_id)
        out.append((r, folder, repo_fingerprint(folder) if folder.is_dir() and is_git_repo(ws.git_top(r, task_id)) else ""))
    return out


def check_order(ws: Workspace, checks: dict) -> list:
    """The approved checks in the order the team lists them in polyrepo.json `extensions`: cheap ones first."""
    listed = list(ws.config.get("extensions") or {})
    return sorted(checks, key=lambda n: listed.index(n) if n in listed else len(listed))


def run_check(ws: Workspace, task_id: str, scope: list, name: str, check: dict, repo: str = "") -> str:
    """Run one approved check on each of its targets (or only `repo`) and record each run.
    Returns '' or the first target it failed on; every target runs either way, as a single check always did."""
    view = ws.view_dir(task_id)
    command = expand_command(ws, check["command"], view if view.is_dir() else None)  # {root}: where it runs
    evidence = load_evidence(ws, task_id)
    this_round = current_round(ws, task_id)
    targets = [t for t in check_targets(ws, task_id, scope, check) if not repo or t[0] == repo]
    past = lambda label: [r for r in evidence.get("checks", []) if isinstance(r, dict) and r.get("check") == name
                          and r.get("target") == label and r.get("command") == check["command"]]
    for label, _, _ in targets:  # all of them under the limit before any runs
        at_limit(ws, failures_in_a_row(past(label), this_round), f"{name} on {label}")
    failed = ""
    for label, folder, fingerprint in targets:
        for r in (scope if label == "workspace" else [label]):
            folder_problem(ws, r, task_id)
        fingerprint_now = lambda: (workspace_fingerprint(ws, scope, task_id) if label == "workspace"
                            else repo_fingerprint(folder))
        before = fingerprint_now() if fingerprint else ""
        code, summary = stream(command, folder)
        after = fingerprint_now() if fingerprint else ""  # what the check left behind: a check that writes a file is stale
        record = {"check": name, "target": label, "command": check["command"], "exit_code": code, "at": now(),
                  "summary": summary, "approved_sha256": package_hash(ws.task_dir(task_id)),
                  "code_sha256": after if after == before else "", **this_round}
        if after != before:
            record["code_changed"] = True
        evidence.setdefault("checks", []).append(record)
        write_json(ws.task_dir(task_id) / EVIDENCE, evidence)
        add_verify_row(ws, task_id, f"| {label} | {name}: `{cell(check['command'])}` | exit code {code}"
                                    f"{' · ' + cell(shown(summary)) if summary else ''} |")
        print(f"\n{label}: {name} exit code {code}")
        if after != before:
            print(CHANGED_WHILE_RUNNING.format(what="it ran"))
        limit_note(ws, failures_in_a_row(past(label), this_round), f"{name} on {label}")
        failed = failed or (label if code != 0 else "")
    return failed


def cmd_check(ws: Workspace, args) -> None:
    task_id = require_active(ws)
    status, scope = plan_state(ws, task_id)
    if status != "approved":
        die(f"the plan is {status}, not approved: {approval_way(task_id, status)}.", 2)
    checks = approved_checks(ws, task_id)
    if args.all == bool(args.name):
        die("name one required check, or run them all with --all.", 2)
    if args.all and args.repo:
        die("--all runs every target of every check; use `task.py check <name> --repo <repo>` for one repo.", 2)
    if args.name and args.name not in checks:
        die(f"{args.name} is not a required check of this task (approved: {', '.join(checks) or 'none'}). "
            "Optional extensions run as skills; their results go in verify.md.", 2)
    names = check_order(ws, checks) if args.all else [args.name]
    if not names:
        print("this task has no required checks.")
        return
    for name in names:  # all of them unchanged before any runs
        ext = extensions(ws).get(name)
        if not ext or extension_hash(ext["path"]) != checks[name]["sha256"]:
            die(f"{ws.hub_path}/skills/{name} changed after approval; the user approves the change first.", 2)
    if args.repo:
        labels = [t[0] for t in check_targets(ws, task_id, scope, checks[args.name])]
        if args.repo not in labels:
            die(f"{args.repo} is not a target of {args.name} (targets: {', '.join(labels)}).", 2)
    ensure_view(ws, task_id, scope)
    for i, name in enumerate(names):
        failed = run_check(ws, task_id, scope, name, checks[name], args.repo)
        if failed:
            rest = names[i + 1:]
            if args.all and rest:
                print(f"\nstopped after {name}, which failed on {failed}; not run: {', '.join(rest)}. "
                      "Fix it in Build, then run `task.py check --all` again.")
            sys.exit(1)
    if args.all:
        stale = check_gaps(ws, task_id, scope)
        print(f"\nall required checks passed: {', '.join(names)}" + (
            "\nbut a later check changed the code, so close won't count these runs: " + "; ".join(stale)
            + ". Have the user git-ignore what the check writes, then run again." if stale else ""))


def check_gaps(ws: Workspace, task_id: str, scope: list) -> list:
    """Each required check approved with the plan, passing on the code as it is now."""
    runs = load_evidence(ws, task_id).get("checks", [])
    approved = package_hash(ws.task_dir(task_id))
    gaps = []
    for name, check in approved_checks(ws, task_id).items():
        ext = extensions(ws).get(name)
        if not ext or extension_hash(ext["path"]) != check.get("sha256"):
            gaps.append(f"{name}: its files in hub/skills changed after approval")
            continue
        for label, _, fingerprint in check_targets(ws, task_id, scope, check):
            mine = [r for r in runs if r.get("check") == name and r.get("target") == label
                    and r.get("command") == check.get("command")]  # the command approved with the plan
            if not mine:
                gaps.append(f"{name} on {label}: no run of `{check.get('command')}` (task.py check {name})")
            elif mine[-1].get("exit_code") != 0:
                gaps.append(f"{name} on {label}: the last run failed")
            elif mine[-1].get("code_changed"):
                gaps.append(f"{name} on {label}: the code changed while it ran; run it again")
            elif mine[-1].get("approved_sha256") != approved or mine[-1].get("code_sha256") != fingerprint:
                gaps.append(f"{name} on {label}: the code or the plan changed after the run; run it again")
            elif mine[-1].get("reopens", 0) != reopen_count(ws, task_id):
                gaps.append(f"{name} on {label}: run before the task was reopened; run it again")
    return gaps


def approved_tests(ws: Workspace, task_id: str) -> dict:
    try:
        return json.loads((ws.task_dir(task_id) / APPROVAL).read_text(encoding="utf-8")).get("tests") or {}
    except (OSError, ValueError):
        return {}


def evidence_gaps(ws: Workspace, task_id: str, scope: list) -> list:
    """Why each scoped repo is not proven yet. Empty list = every repo has a valid passing run."""
    runs = load_evidence(ws, task_id).get("runs", [])
    approved = package_hash(ws.task_dir(task_id))
    tests = approved_tests(ws, task_id)
    gaps = []
    for repo in scope:
        configured = tests.get(repo, "")  # the command approved with the plan; any command if none was set
        mine = [r for r in runs if r.get("repo") == repo and (r.get("command") == configured or not configured)]
        if not mine:
            what = f"`{configured}`" if configured else "a test command"
            gaps.append(f"{repo}: no recorded run of {what} (task.py run {repo})")
            continue
        last = mine[-1]
        if last.get("exit_code") != 0:
            gaps.append(f"{repo}: the last run failed (exit code {last.get('exit_code')})")
        elif last.get("code_changed"):
            gaps.append(f"{repo}: the code changed while the last run ran; run it again")
        elif last.get("approved_sha256") != approved:
            gaps.append(f"{repo}: intent, spec or plan changed after the run")
        elif last.get("code_sha256") != repo_fingerprint(ws.code_dir(repo, task_id)):
            gaps.append(f"{repo}: the code changed after the last passing run; run it again")
        elif last.get("reopens", 0) != reopen_count(ws, task_id):
            gaps.append(f"{repo}: the last run was before the task was reopened; run it again")
    return gaps


def criteria_gaps(ws: Workspace, task_id: str) -> list:
    """Acceptance criteria from spec.md that verify.md doesn't show as met, with evidence."""
    verify = ws.task_dir(task_id) / "verify.md"
    results = criteria_results(verify.read_text(encoding="utf-8") if verify.is_file() else "")
    gaps = [f"spec.md line not read as a criterion (write `- AC-n: <outcome>`): {line}"
            for line in unreadable_task_criteria(ws, task_id)]
    for ac, text in task_criteria(ws, task_id):
        met, evidence = results.get(ac, ("", ""))
        if met.strip().lower() not in ("yes", "met", "✓", "✅"):
            gaps.append(f"{ac} not shown as met in verify.md: {text}")
        elif evidence.strip() in ("", "-", "—"):
            gaps.append(f"{ac} is marked met without evidence (a test and its file, or a recorded run)")
    return gaps


def review_gaps(ws: Workspace, task_id: str, scope: list) -> list:
    """The independent review: recorded by a hook from the reviewer subagent, for the code as it is now."""
    try:
        review = json.loads((ws.task_dir(task_id) / REVIEW).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["no independent code review yet: run the polyrepo:reviewer subagent"]
    if review.get("verdict") != "approve":
        return [f"the reviewer asked for changes ({review.get('at')}); fix them and run the reviewer again"]
    if review.get("approved_sha256") != package_hash(ws.task_dir(task_id)):
        return ["intent, spec or plan changed after the review; run the reviewer again"]
    stale = [r for r in scope if review.get("code", {}).get(r) != repo_fingerprint(ws.code_dir(r, task_id))]
    if stale:
        return [f"the code changed after the review ({', '.join(stale)}); run the reviewer again"]
    if review.get("reopens", 0) != reopen_count(ws, task_id):
        return ["the review came before the task was reopened; run the reviewer again, with the reopen reason"]
    return []


def unit_scope_gaps(ws: Workspace, task_id: str, scope: list) -> list:
    """In a monorepo the task's units share one worktree of the knowledge repo: the other units' folders there must
    hold what they held at approval, since the task's branch carries all of it."""
    kr = ws.knowledge
    others = [u for u in ws.units() if u not in scope]
    folder = ws.view_dir(task_id) / kr.name if kr else None
    if not others or not (folder / ".git").is_file() or not any(u in scope for u in ws.units()):
        return []
    # where the task's branch left the branch it started from (the repo's recorded base, or the one --from named): what
    # came in there since (a pull) isn't the task's
    start = started_from(ws, task_id).get(kr.name, {}).get("sha")  # its commit: the branch named may be gone
    base = git_out(folder, "merge-base", "HEAD", start or git_out(kr, "rev-parse", "--verify", "-q", "HEAD") or "HEAD")
    if not base:
        return []
    paths = ["/".join(ws.repo_parts(u)[1:]) for u in others]
    quoted = ("-c", "core.quotePath=false")
    changed = (git_out(folder, *quoted, "log", "--name-only", "--format=", f"{base}..HEAD", "--not", "--remotes", "--",
                       *paths).splitlines()  # the task's own commits: what a merge of a remote branch brought isn't
               + git_out(folder, *quoted, "diff", "--name-only", "HEAD", "--", *paths).splitlines()
               + git_out(folder, *quoted, "ls-files", "--others", "--exclude-standard", "--", *paths).splitlines())
    if not changed:
        return []
    return [f"the task's worktree of {kr.name} changes units outside its scope ({', '.join(sorted(set(changed)))}); "
            "undo that there, or add those units to the plan and ask the user to approve again"]


def cmd_close(ws: Workspace, args) -> None:
    task_id = require_active(ws)
    status, scope = plan_state(ws, task_id)
    if status != "approved":
        die(f"cannot close {task_id}: the plan is {status}, not approved: {approval_way(task_id, status)}.", 2)
    for r in scope:
        folder_problem(ws, r, task_id)
    baseline = ws.task_state("baseline", task_id)
    if not ws.has_task_state("baseline", task_id):  # an empty one is a record: a new system had no checkouts
        die(f"cannot close {task_id}: this checkout has no record of the checkouts as the plan was approved (it was "
            "approved in another checkout, or dropped and brought back), so changes made outside the task's worktrees "
            "can't be told. The user types /polyrepo:approve again, which takes the checkouts as they are now.", 2)
    outside = changed_checkouts(ws, baseline, built_in_place(ws, task_id) | built_in_place(ws, task_id, others=True)
                                ) if baseline else []
    if outside:
        die("checkouts changed since approval, outside the task's worktrees: " + "; ".join(outside) + ". The task's "
            f"code goes only into the scoped repos, in {WORKTREES}/{task_id}/. If you made these changes, move them "
            "there (or undo them); if the user made them, they type /polyrepo:approve again, which takes the "
            "checkouts as they are now.", 2)
    gaps = (criteria_gaps(ws, task_id) + evidence_gaps(ws, task_id, scope) + check_gaps(ws, task_id, scope)
            + review_gaps(ws, task_id, scope) + unit_scope_gaps(ws, task_id, scope))
    if gaps:
        die("not done yet. Done means: every acceptance criterion met with evidence, every scoped repo's tests "
            "and required checks passing, and an independent review, all on the code as it is now.\n  "
            + "\n  ".join(gaps), 2)
    approval_file = ws.task_dir(task_id) / APPROVAL
    approval = json.loads(approval_file.read_text(encoding="utf-8"))
    approval["closed_at"] = now()
    write_json(approval_file, approval)
    set_readme(ws, task_id, closed_at=approval["closed_at"])
    set_next_step(ws, task_id, f"lessons (/polyrepo:curate), then the pull requests: texts under Release, pushed on "
                  f"the user's yes. Once the user says they are merged, the agent runs `task.py merged {task_id}`; if a "
                  f"PR review asks for changes, the user passes it on (or types /polyrepo:reopen) and the agent runs "
                  f"`task.py reopen {task_id} --reason \"...\"`.")
    ws.set_task_state("baseline", task_id, None)
    released = {  # what a push may carry: the code as close saw it
        r: {"head": git_out(ws.code_dir(r, task_id), "rev-parse", "--verify", "-q", "HEAD"),
            "tree": content_tree(ws.code_dir(r, task_id))} for r in scope}
    ws.set_task_state("released", task_id, released)
    pin_release(ws, task_id, released)
    ws.set_active("")
    ws.set_task_state("baseline", IDLE, checkout_states(ws))
    behind = behind_upstream(ws, scope, lambda r: branch(task_id) if ws.code_dir(r, task_id) != ws.checkout(r)
                             else "HEAD", task_id)
    n = len(task_criteria(ws, task_id))
    review = json.loads((ws.task_dir(task_id) / REVIEW).read_text(encoding="utf-8"))
    reviewed = (f"review overruled by {review['overridden_by']} ({review.get('reason')})" if review.get("overridden_by")
                else "review approved")
    checks = approved_checks(ws, task_id)
    passing = f", required checks passing ({', '.join(checks)})" if checks else ""
    print(f"{task_id}: closed. {n} acceptance {'criterion' if n == 1 else 'criteria'} met, tests passing in "
          f"{', '.join(scope)}{passing}, {reviewed}. "
          "Learn now, while it is fresh: /polyrepo:curate for this task (corrections, gate blocks, hub facts the code "
          "contradicted), then the pull requests. If a PR review asks for changes: "
          f"`task.py reopen {task_id} --reason \"...\"`; once merged: task.py merged {task_id}. " + NEW_SESSION)
    bases = {k: v["ref"] for k, v in started_from(ws, task_id).items() if v.get("ref")}
    if bases:
        print("Open each pull request against the branch its task started from: "
              + "; ".join(f"{k}: {v}" for k, v in bases.items()) + ".")
    if behind:
        print(f"Behind their upstream as last fetched: {', '.join(behind)}. The pull requests go onto a base that has "
              "moved since the task started: tell the user, who may want them updated first.")


def release_ref(task_id: str) -> str:
    return f"refs/polyrepo/released/{task_id}"


def pin_release(ws: Workspace, task_id: str, released: dict) -> None:
    """Keep the trees close recorded from git's garbage collection: a ref per repo until the task is merged,
    dropped or reopened. (The push check blocks when a tree is gone, rather than read a failed diff as none.)"""
    for repo, seen in released.items():
        if seen.get("tree"):
            subprocess.run(["git", "-C", str(ws.root / ws.git_folder(repo)), "update-ref", release_ref(task_id),
                            seen["tree"]], capture_output=True)


def unpin_release(ws: Workspace, task_id: str) -> None:
    for repo in ws.task_state("released", task_id):
        folder = ws.root / ws.git_folder(repo)
        if is_git_repo(folder):
            subprocess.run(["git", "-C", str(folder), "update-ref", "-d", release_ref(task_id)], capture_output=True)


def drop_readme_field(ws: Workspace, task_id: str, key: str) -> None:
    readme = ws.task_dir(task_id) / "README.md"
    fm, body = read_front_matter(readme)
    if key in fm:
        fm.pop(key)
        write_front_matter(readme, fm, body)


def cmd_reopen(ws: Workspace, args) -> None:
    """A PR review asked for changes: the closed task goes back to Build in the same approved scope."""
    if not valid_task_id(args.id) or not ws.task_dir(args.id).is_dir():
        die(f"no task {args.id}")
    if plan_state(ws, args.id)[0] != "closed":
        die(f"{args.id} is not closed; nothing to reopen.", 2)
    fm = read_front_matter(ws.task_dir(args.id) / "README.md")[0]
    if fm.get("merged_at"):
        die(f"{args.id} is merged. Start a new task for further changes; it can cite this one.", 2)
    if fm.get("dropped"):
        die(f"{args.id} was dropped. Start a new task instead; it can cite this one.", 2)
    active = ws.active_task_id()
    parked = active if active and active != args.id else ""  # a PR review doesn't wait for the other task
    approval_file = ws.task_dir(args.id) / APPROVAL
    approval = json.loads(approval_file.read_text(encoding="utf-8"))
    approval.setdefault("reopened", []).append({"at": now(), "by": owner(ws), "reason": args.reason,
                                                "closed_at": approval.pop("closed_at")})
    write_json(approval_file, approval)
    drop_readme_field(ws, args.id, "closed_at")  # it closes again later
    ws.set_active(args.id)
    unpin_release(ws, args.id)
    ws.set_task_state("released", args.id, None)
    ws.set_task_state("baseline", args.id, checkout_states(ws))
    set_next_step(ws, args.id, f"fix what the PR review asked ({args.reason}), then /polyrepo:verify.")
    note = f" {parked} is parked; the user resumes it later with `/polyrepo:task {parked}`." if parked else ""
    print(f"{args.id}: reopened ({args.reason}); stage -> build, same approved scope. "
          "Fix it, then /polyrepo:verify again: a reopen voids the earlier test runs, checks and review, so every scoped "
          "repo's tests, the required checks and the reviewer run again, changed or not." + note)
    print(f"Learn: each PR review comment that found a real problem is a lesson candidate; propose it to the user "
          f"in one line; if they agree: learn.py add \"<lesson>\" --source {args.id}/pr-review.")


def cmd_merged(ws: Workspace, args) -> None:
    """The task's pull requests are merged: it leaves the list of open tasks."""
    if not valid_task_id(args.id) or not ws.task_dir(args.id).is_dir():
        die(f"no task {args.id}")
    if plan_state(ws, args.id)[0] != "closed":
        die(f"{args.id} is not closed: `task.py close` comes before the pull requests.", 2)
    set_readme(ws, args.id, merged_at=now())
    set_next_step(ws, args.id, f"none: merged {today()}.")
    unpin_release(ws, args.id)
    for key in ("baseline", "released", "starts"):
        ws.set_task_state(key, args.id, None)
    print(f"{args.id}: merged. If a contract changed or a planned repo now exists, run /polyrepo:refresh <repos> "
          "(in a new system, /polyrepo:init again: it also writes the system overview) so the map stays true." + view_note(ws, args.id) + " " + NEW_SESSION)


def view_note(ws: Workspace, task_id: str) -> str:
    if not ws.view_dir(task_id).is_dir():
        return ""
    kept = remove_view(ws, task_id)
    if not kept:
        return f" Its worktrees are removed; branch {branch(task_id)} stays in each repo."
    links = [k for k in kept if k.endswith("(a link)")]
    trees = [k for k in kept if k not in links]
    note = ""
    if trees:
        note += (f" Kept: {', '.join(trees)} (changes not committed); once they're not needed, the user removes them "
                 "with `git worktree remove --force <path>` in that repo, which discards those changes.")
    if links:
        note += (f" Kept: {', '.join(links)}: it points to a folder elsewhere, so polyrepo leaves it alone; "
                 "the user removes the link and that folder's worktrees.")
    return note


def cmd_override_review(ws: Workspace, args) -> None:
    """The user overrules a reviewer that asked for changes. The plan gate blocks the agent from running this."""
    task_id = require_active(ws)
    status, scope = plan_state(ws, task_id)
    if status != "approved":
        die(f"the plan is {status}, not approved: {approval_way(task_id, status)}.", 2)
    try:
        previous = json.loads((ws.task_dir(task_id) / REVIEW).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}
    if previous.get("verdict") != "changes requested":
        die("there is no reviewer verdict asking for changes to overrule: run the polyrepo:reviewer subagent first.", 2)
    code = {r: repo_fingerprint(ws.code_dir(r, task_id)) for r in scope}
    if (previous.get("approved_sha256") != package_hash(ws.task_dir(task_id)) or previous.get("code") != code
            or previous.get("reopens", 0) != reopen_count(ws, task_id)):
        die("the reviewer's verdict is for another plan, other code or an earlier reopen: the user overrules only "
            "what the reviewer saw. Run the polyrepo:reviewer subagent on the code as it is now first.", 2)
    record = {"task": task_id, "verdict": "approve", "at": now(), "overridden_by": owner(ws), "reason": args.reason,
              "approved_sha256": package_hash(ws.task_dir(task_id)), "code": code, **current_round(ws, task_id),
              "history": previous.pop("history", []) + [previous]}
    write_json(ws.task_dir(task_id) / REVIEW, record)
    print(f"{task_id}: review overruled by {record['overridden_by']} ({args.reason}), for the code as it is now.")


def cmd_drop(ws: Workspace, args) -> None:
    """The active task, or with --id any unfinished one (a closed task whose PRs won't be merged)."""
    if not args.id and not ws.active_task_id():
        die("no active task. To drop another one: task.py drop --id <task id> --reason \"...\" (task.py list).")
    task_id = args.id or require_active(ws)
    if not valid_task_id(task_id) or not ws.task_dir(task_id).is_dir():
        die(f"no task {task_id}")
    fm = read_front_matter(ws.task_dir(task_id) / "README.md")[0]
    if fm.get("merged_at"):
        die(f"{task_id} is merged; there is nothing to drop.", 2)
    if fm.get("dropped"):
        die(f"{task_id} is already dropped.", 2)
    scope = plan_state(ws, task_id)[1]
    set_readme(ws, task_id, dropped=f"{now()}: {args.reason}")
    set_next_step(ws, task_id, f"none: dropped {today()} ({args.reason}).")
    unpin_release(ws, task_id)
    for key in ("baseline", "released", "starts"):
        ws.set_task_state(key, task_id, None)
    if ws.active_task_id() == task_id:
        ws.set_active("")
        ws.set_task_state("baseline", IDLE, checkout_states(ws))
    planned = [r for r in scope if ws.repo(r).get("planned")]
    note = (f" It planned new repos that now won't be built: {', '.join(planned)}. Delete their pages in "
            f"{ws.hub_path}/services/ and ask the user to remove them from {ws.hub_path}/polyrepo.json `repos`."
            if planned else "")
    print(f"{task_id}: dropped ({args.reason}). Its files stay in the hub as a record." + view_note(ws, task_id) + note)


def cmd_switch(ws: Workspace, args) -> None:
    if not valid_task_id(args.id) or not ws.task_dir(args.id).is_dir():
        die(f"no task {args.id}")
    if read_front_matter(ws.task_dir(args.id) / "README.md")[0].get("merged_at"):
        die(f"{args.id} is merged. Start a new task for further changes; it can cite this one.", 2)
    if plan_state(ws, args.id)[0] == "closed":
        die(f"{args.id} is closed. If a PR review asked for changes, pass it on to the agent or type `/polyrepo:reopen {args.id} <reason>`.", 2)
    if read_front_matter(ws.task_dir(args.id) / "README.md")[0].get("dropped"):
        die(f"{args.id} was dropped. Start a new task instead.", 2)
    ws.set_active(args.id)
    again = (" This checkout has no record of the checkouts at its approval: the user types /polyrepo:approve again "
             "before close." if plan_state(ws, args.id)[0] == "approved" and not ws.has_task_state("baseline", args.id)
             else "")
    print(f"active -> {args.id}.{again}" if again else f"active -> {args.id}")


def cmd_list(ws: Workspace, args) -> None:
    active = ws.active_task_id()
    if not ws.tasks_dir.is_dir():
        return
    for d in sorted(ws.tasks_dir.iterdir()):
        if d.is_dir() and not d.name.startswith("_") and valid_task_id(d.name):
            fm, _ = read_front_matter(d / "README.md")
            mark = "*" if d.name == active else " "
            after = f" follows:{fm['follows']}" if fm.get("follows") else ""
            print(f"{mark} {d.name:<40} {current_stage(ws, d.name):<8} plan:{plan_state(ws, d.name)[0]}{after}")


def main() -> None:
    p = argparse.ArgumentParser(prog="task.py")
    p.add_argument("--root", help="workspace path (default: cwd)")
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new"); n.add_argument("title"); n.add_argument("--type", choices=TYPES, default="feature")
    n.add_argument("--follows", default="", help="a bug: the merged task that shipped it")
    st = sub.add_parser("status"); st.add_argument("id", nargs="?", default="", help="a task: its timeline")
    mg = sub.add_parser("merged"); mg.add_argument("id")
    a = sub.add_parser("approve"); a.add_argument("--repos", default=""); a.add_argument("--by", default="terminal")
    r = sub.add_parser("run"); r.add_argument("repo")
    ck = sub.add_parser("check"); ck.add_argument("name", nargs="?", default="")
    ck.add_argument("--all", action="store_true"); ck.add_argument("--repo", default="")
    sub.add_parser("close")
    o = sub.add_parser("override-review"); o.add_argument("--reason", required=True)
    ro = sub.add_parser("reopen"); ro.add_argument("id"); ro.add_argument("--reason", required=True)
    d = sub.add_parser("drop"); d.add_argument("--reason", required=True); d.add_argument("--id")
    sw = sub.add_parser("switch"); sw.add_argument("id")
    sub.add_parser("list")
    wt = sub.add_parser("worktree")
    wt.add_argument("--from", dest="start", action="append", default=[],
                    help="the branch a new worktree starts from, if not its checkout's: <branch> or <repo>=<branch>")
    args = p.parse_args()
    ws = load(args)
    {"new": cmd_new, "status": cmd_status, "approve": cmd_approve,
     "run": cmd_run, "close": cmd_close, "override-review": cmd_override_review, "reopen": cmd_reopen, "merged": cmd_merged, "drop": cmd_drop,
     "switch": cmd_switch, "list": cmd_list, "check": cmd_check, "worktree": cmd_worktree}[args.cmd](ws, args)


if __name__ == "__main__":
    try:
        main()
    except WorkspaceError as e:
        die(str(e))
