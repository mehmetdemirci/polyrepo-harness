#!/usr/bin/env python3
"""PreToolUse hook: no code changes in a service repo without an approved plan.

The file tools (Edit, Write, MultiEdit, NotebookEdit) are blocked in a service repo (or a monorepo's unit) without an
approved plan, outside its scope, outside the task's worktree and after the task closed; in a task's copy of the hub;
in another team's workspace; and on polyrepo's records (polyrepo.json, .polyrepo.json, approval.json,
evidence.json, review.json), in any letter case.
Shell commands aren't read for writes to code: git catches those, at approval and at close. A shell command is
checked in its plain forms only: a write onto a record it names (a redirect, cp, mv, rm, tee, sed -i, ln, install),
moving or removing the knowledge repo or its marker, or a folder that holds task records (the hub, its tasks/, a
task's folder) (mv, rm, rmdir, trash, git mv, git rm, also through a glob or a link written with a trailing
slash), copying the knowledge repo into the workspace (cp, rsync), task.py approve or
override-review written out, the approval or review hook called directly, a nested `claude` given one of the user's
commands, `git push` or `gh pr create|merge|ready` before close or with code close didn't see (from a monorepo's
knowledge repo, with code commits no remote has), and in the hub's git (the knowledge repo's) `git restore`,
`git checkout <rev> -- <path>`, `git apply`, `git am` and `patch`, and in the knowledge repo `git clean` and
`git stash -u|-a`.
A prompt scheduled with CronCreate or ScheduleWakeup (a `/loop`) is blocked when it carries /polyrepo:approve or
/polyrepo:override-review: the approval hook can't tell a scheduled prompt from a typed one.
Exit 0 = allow, exit 2 = block (stderr goes back to Claude, with a line saying the rule binds Claude's tools only);
if the check itself fails inside a workspace, it blocks. Outside a polyrepo workspace, inside the hub, or with `gates.enforcePlan: false`, edits are allowed.

It is a guardrail, not a sandbox: a command spelled another way (a nested shell, a wrapper, a variable, a
substitution, a git setting) is outside what it reads; docs/workflow.md › Limits names these classes.
"""

import glob
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import (  # noqa: E402
    APPROVAL,
    CONFIG,
    EVIDENCE,
    REVIEW,
    MARKER,
    PROTECTED,
    WORKTREES,
    WorkspaceError,
    valid_task_id,
    cache_lookups,
    code_pathspec,
    peer_label,
    same_folder,
    open_tasks,
    Workspace,
    command_word,
    find_workspace,
    git_out,
    git_try,
    is_protected,
    plan_state,
    redirect_targets,
    without_redirects,
    is_separator,
    shell_segments,
    shell_tokens,
)

FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SCHEDULE_TOOLS = {"CronCreate", "ScheduleWakeup"}  # their prompt later reaches the session as if the user typed it

SELF_APPROVAL_REASON = ("polyrepo gate: only the user approves a plan. Show them the plan summary and ask them "
                        "to type /polyrepo:approve; never run task.py approve or write approval.json yourself.")
PROTECTED_REASON = {
    APPROVAL: SELF_APPROVAL_REASON,
    EVIDENCE: ("polyrepo gate: evidence.json is written only by `task.py run <repo>` and `task.py check <name>`, which "
               "run the approved commands and record the exit code. Run them that way instead."),
    REVIEW: ("polyrepo gate: review.json is written only by a hook, from the polyrepo:reviewer subagent's own "
             "verdict. Run that subagent instead."),
    CONFIG: ("polyrepo gate: polyrepo.json is the user's configuration. To record a repo's role or test command, "
             "run `workspace.py set-repo <repo> --role ... --test ...`; for anything else, ask the user."),
    MARKER: ("polyrepo gate: .polyrepo.json marks this workspace and holds its active task; task.py writes it. "
             "To switch tasks run `task.py switch <id>`; for anything else, ask the user."),
}


def reopen_hint(task_id: str) -> str:
    return (f"If a PR review asked for changes, reopen it: `task.py reopen {task_id} --reason \"<what the review "
            "asked>\"`; never start a new task for it.")


def gate_reason(ws: Workspace, touched: Set[Tuple[str, str]], loose: str = "") -> Optional[str]:
    """The decision for the places a file tool is about to change: (repo, task whose worktree it is, or "" for the
    checkout). `loose` names a monorepo's file outside every unit, gated with a unit but shown as itself."""
    if not touched:
        return None
    repos_touched = {r for r, _ in touched}
    names = ", ".join(sorted(repos_touched))
    closed = sorted({place for _, place in touched if place and plan_state(ws, place)[0] == "closed"})
    if closed:
        t = closed[0]
        return (f"polyrepo gate: task {t} is closed: its code was verified and reviewed, so only commits are allowed "
                f"there (texts in {ws.hub_path}/tasks/{t}/README.md › Release). " + reopen_hint(t))
    task_id = ws.active_task_id()
    if not task_id:
        waiting = [t for t, state in open_tasks(ws) if state != "in progress"]
        hint = " " + reopen_hint(waiting[0]) if waiting else ""
        what = f"{loose} is code in the knowledge repo" if loose else f"{names} is a service repo"
        return (f"polyrepo gate: {what} and there is no active task. "
                "Start one with /polyrepo:task <title> and get the plan approved before changing code." + hint)
    status, scope = plan_state(ws, task_id)
    if status == "closed":
        return (f"polyrepo gate: task {task_id} is closed, so its approval is spent: only commits are allowed in its "
                f"repos. Start a new task with /polyrepo:task <title> for anything else. " + reopen_hint(task_id))
    if status == "changed":
        return (f"polyrepo gate: the intent, spec or plan of {task_id} changed after it was approved, so the approval no longer holds. "
                "Show the user what changed and ask them to type /polyrepo:approve again.")
    if status != "approved":
        return (f"polyrepo gate: plan not approved yet (task {task_id}, plan {status}). "
                "No code without an approved plan: finish intent.md, spec.md and plan.md, show the user a summary, "
                "and ask them to type /polyrepo:approve.")
    other = sorted(place for _, place in touched if place and place != task_id)
    if other:
        return (f"polyrepo gate: {WORKTREES}/{other[0]}/ is the worktree of task {other[0]}, not of the active task "
                f"{task_id}. Edit {task_id}'s code in {WORKTREES}/{task_id}/; to work on {other[0]}, the user resumes it.")
    outside = sorted(r for r in repos_touched if r not in scope)
    if outside:
        what = f"{loose}, which goes with the knowledge repo's units," if loose else ", ".join(outside)
        return (f"polyrepo gate: {what} is outside the approved plan scope ({', '.join(scope)}). "
                "Update plan.md (scope + reason) and ask the user to re-approve, so plan and code change together.")
    for repo, place in sorted(touched):
        tree = "/".join(ws.relative(ws.worktree(task_id, repo)) or (WORKTREES, task_id, repo))
        what = repo
        if loose:  # a file outside every unit has a place of its own in the worktree
            tree, what = "/".join((WORKTREES, task_id, loose)), loose
        if place and ws.code_dir(repo, task_id) == ws.checkout(repo):
            if ws.builds_in_worktree(repo, task_id):
                return (f"polyrepo gate: the worktree of {what} isn't made yet. Run `task.py worktree`, then make the "
                        f"change in {tree}.")
            return (f"polyrepo gate: {repo} is built in place (a new repo, or one without a commit to branch from), in "
                    f"its own folder {'/'.join(ws.repo_parts(repo))}/, not in {WORKTREES}/.")
        if not place and ws.builds_in_worktree(repo, task_id):
            return (f"polyrepo gate: {task_id} builds {what} in its worktree, {tree}, so the "
                    f"checkout of {what} stays as it is. Run `task.py worktree` if that folder isn't there yet, and "
                    "make the change there.")
    return None


def knowledge_unit(ws: Workspace, place: str) -> Optional[str]:
    """The unit a monorepo's file outside every unit goes with (a compose file at the knowledge repo's top): one of
    the task's units in scope, else any unit, so the usual rules decide. None without units."""
    units = ws.units()
    task = place or ws.active_task_id()
    scope = plan_state(ws, task)[1] if task else []
    return next((u for u in units if u in scope), units[0]) if units else None


def repos_for_paths(ws: Workspace, paths) -> Set[Tuple[str, str]]:
    out = set()
    for p in paths:
        if ws.in_hub(p):
            continue
        repo, place = ws.locate(p)
        kind, kplace = ws.in_knowledge(p)
        if kind == "loose" and knowledge_unit(ws, kplace):
            repo, place = knowledge_unit(ws, kplace), kplace
        if repo:
            out.add((repo, place))
    return out


def view_reason(ws: Workspace, paths) -> Optional[str]:
    """Inside .worktrees/ only the worktrees themselves take writes: the folders, links and copied root files
    around them are task.py's (`worktree` makes them, `merged` and `drop` remove them). In a task's worktree of the
    knowledge repo, its hub and its own files are a copy: the hub is written in the main checkout."""
    for p in paths:
        kind, place = ws.in_knowledge(p)
        made = place and (ws.view_dir(place) / ws.knowledge.name / ".git").is_file()  # setups 2 and 3 have none
        if place and kind in ("hub", "own") and made:
            return (f"polyrepo gate: {WORKTREES}/{place}/{ws.knowledge.name}/ is task {place}'s worktree of the "
                    f"knowledge repo, for its code: the hub and the knowledge repo's own files there are a copy. Write "
                    f"them in the main checkout, {ws.hub_path}/ (task files, lessons, service pages).")
        if ws.in_views(p) and not ws.locate(p)[0] and (not kind or kind == "loose" and not ws.units() or not made):
            return (f"polyrepo gate: {WORKTREES}/ is made by `task.py worktree` and removed by `task.py merged` or "
                    f"`drop`; write only inside a worktree, and change shared files in their own checkout (the "
                    f"knowledge repo's in {ws.knowledge.name}/).")
    return None


def protected_reason(name: str) -> str:
    return PROTECTED_REASON.get(name.casefold(), SELF_APPROVAL_REASON)


def folded(path: Path) -> str:
    """A resolved path as the file system compares it: case and Unicode form don't make another folder."""
    return unicodedata.normalize("NFC", str(path.resolve())).casefold().rstrip(os.sep) + os.sep


def peer_places(home) -> List[tuple]:
    """(team, folded folder) for each peer hub in `peers` and the repos its polyrepo.json lists (beside its knowledge
    repo, or inside it in a monorepo); never a folder that holds our workspace, our hub or one of our repos, nor anything
    inside them (a peers entry can't block us). An entry that can't be read is skipped."""
    peers = home.config.get("peers")
    root = folded(home.root)
    ours = [folded(home.hub)] + [folded(home.checkout(n)) for n in home.repo_names()]
    out = []
    for rel in peers if isinstance(peers, list) else []:
        try:
            hub = (home.hub / str(rel)).resolve()
            try:
                cfg = json.loads((hub / "polyrepo.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cfg = None
            cfg = cfg if isinstance(cfg, dict) else {}
            repos = cfg.get("repos") if isinstance(cfg.get("repos"), list) else []
            places = [hub] + [hub.parent.parent / str(r.get("path") or r["name"])  # from the peer's workspace root
                              for r in repos if isinstance(r, dict) and r.get("name")]
            team = peer_label(hub, cfg, home.hub.name)
            for place in map(folded, places):
                if not root.startswith(place) and not any(place.startswith(o) or o.startswith(place) for o in ours):
                    out.append((team, place))
        except (OSError, ValueError, RuntimeError):
            continue  # a NUL in a path, a symlink loop: that entry protects nothing, and blocks nothing of ours
    return out


def decide_file(payload: dict) -> Optional[str]:
    tool_input = payload.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = Path(payload.get("cwd") or ".") / path
    ws = find_workspace(path)
    if (payload.get("agent_type") or "").endswith("service-analyst"):
        try:  # an analyst writes its service page and nothing else, whatever the gate settings
            path.resolve().relative_to((ws.hub / "services").resolve()) if ws else path.relative_to("/nowhere")
            ok = path.suffix == ".md"
        except ValueError:
            ok = False
        if not ok:
            return (f"polyrepo gate: the service analyst writes only its page in {ws.hub_path if ws else 'hub'}/"
                    "services/<repo>.md.")
    # The session's own workspace: where it started (a `cd` later doesn't move it), else its current folder.
    started = os.environ.get("CLAUDE_PROJECT_DIR")
    home = find_workspace(Path(started) if started else Path(payload.get("cwd") or "."))
    if home and home.enforce_plan:
        target = folded(path)
        if ws and not folded(ws.root).startswith(folded(home.root)):  # a marked workspace inside ours is a fixture
            team = peer_label(ws.hub, ws.config, "") if ws.config.get("name") else ws.root.name or str(ws.root)
        else:  # a peer team's hub, or one of its repos, cloned without a workspace marker of its own
            team = next((t for t, place in peer_places(home) if target.startswith(place)), None)
        if team:
            return (f"polyrepo gate: {path} belongs to another team's workspace ({team}). polyrepo only reads another "
                    "team's hub and repos: name the change in your plan as a dependency on that team and agree it "
                    "with them; their own session makes it.")
    if not ws or not ws.enforce_plan:
        return None
    if is_protected(ws, path) or (path.is_symlink() and is_protected(ws, path.resolve())):
        return protected_reason(path.resolve().name if path.is_symlink() else path.name)
    loose = ws.in_knowledge(path)[0] == "loose"
    shown = "/".join(ws.relative(path) or (path.name,)) if loose else ""
    return view_reason(ws, [path]) or gate_reason(ws, repos_for_paths(ws, [path]), shown)




# ---- shell commands: plain forms only -----------------------------------------
INTERPRETER = re.compile(r"^(?:python|pypy|node|ruby|perl|php)[\d.]*$")
HOOKS = {"approve_prompt.py", "review_record.py"}
NESTED_USER_ONLY = re.compile(r"/(?:polyrepo:)?(?:approve|override-review)\b")
SCHEDULED_USER_ONLY = re.compile(r"(?:^|\s)/(?:polyrepo:)?(?:approve|override-review)(?=\s|$)")  # `/loop 5m /approve`
# PowerShell cmdlets that only read: in the PowerShell tool, a command naming a record must be one of these.
PS_READS = {"get-content", "gc", "cat", "type", "select-string", "sls", "get-childitem", "gci", "ls", "dir",
            "test-path", "get-item", "convertfrom-json", "jq", "grep", "rg", "findstr", "where-object", "where",
            "select-object", "select", "sort-object", "measure-object", "format-list", "fl", "format-table", "ft",
            "out-string", "write-output", "write-host", "echo"}
PS_READ_CALL = re.compile(r"^\[(?:system\.)?io\.(?:file|path|directory)\]::(?:read\w*|exists|get\w*)$", re.I)
STATIC_CALL = re.compile(r"\[[\w.]+\]::\w+\(")  # a .NET call in PowerShell: `[IO.File]::ReadAllText(`
DELIMITER = re.compile(r"(-?)[ \t]*\\?(['\"]?)([^\s'\"\\;&|()<>]+)\2")  # a heredoc's: EOF, 'PR-BODY', \EOF
# Options with which `git apply`, `git am`, `git restore` and `patch` change no file in the hub.
HUB_GIT_READS = {"--check", "--stat", "--numstat", "--summary", "--dry-run", "--abort", "--quit",
                 "--show-current-patch"}
# git's global options that change nothing a push carries; any other (-c, --git-dir, --work-tree) blocks a push.
GIT_FLAGS = {"--no-pager", "-P", "--no-optional-locks"}
GIT_VALUED = {"-c", "--git-dir", "--work-tree", "--namespace"}  # their value may be the next word
# Before a push in the same command, only these may run: they add or move no commit.
SAFE_BEFORE_PUSH = {"cd", "pushd", "popd", "pwd", "true", ":", "echo", "printf", "ls", "cat", "test", "["}
GIT_SAFE_BEFORE_PUSH = {"status", "log", "diff", "show", "fetch", "rev-parse", "branch", "remote", "ls-files",
                        "describe", "add", "push"}
OVERRIDE_REASON = ("polyrepo gate: only the user overrules the reviewer. Tell them why and ask them to type "
                   "/polyrepo:override-review ...; don't run it yourself.")
NESTED_REASON = ("polyrepo gate: a nested Claude session can't type the user's commands. Ask the user to type "
                 "/polyrepo:approve or /polyrepo:override-review themselves.")
UNREADABLE_REASON = ("polyrepo gate: the gate can't read this command: a quote or an escape doesn't close where the "
                     "gate's reader expects. Split it into plain commands, or write a long message to a file first.")
HUB_GIT_REASON = ("polyrepo gate: in {hub}/, `git restore`, `git checkout <rev> -- <path>`, `git apply`, `git am` and "
                  "`patch` could set a task's records back or forge them. Edit hub files with the file tools, or ask "
                  "the user to run it.")
ROOT_APPLY_REASON = ("polyrepo gate: at the workspace root, `git apply` and `patch` follow the patch's own paths, so "
                     "they could set a task's records back or forge them in {kr}/. Run it in the repo the patch is for, "
                     "or ask the user to.")
KNOWLEDGE_GIT_REASON = ("polyrepo gate: in {kr}/, `git clean` and `git stash -u` or `-a` take away untracked files: task "
                        "files not committed yet, and the workspace's marker if its ignore line goes. Name the files to "
                        "remove, or ask the user to run it.")
KNOWLEDGE_REASON = ("polyrepo gate: {kr}/ is this workspace's knowledge repo: its .polyrepo.json marks this workspace "
                    "and holds its active task. Moving or removing either is the user's to do, in their own terminal.")
KNOWLEDGE_COPY_REASON = ("polyrepo gate: a copy of {kr}/ inside the workspace takes its marker along and makes a workspace "
                         "of its own where it lands. Copy it out of the workspace, clone it (git leaves the marker out), "
                         "or ask the user.")
RECORDS_REASON = ("polyrepo gate: task records (approvals, test evidence, review verdicts) live in {path}, and only "
                  "polyrepo's scripts write them. Moving or removing it is the user's to do, in their own terminal. "
                  "To stop a task, `task.py drop --reason <why>` keeps it as a record.")
USER_WAY = ("(polyrepo's hooks check Claude's tool calls only: the user can always do this themselves, in their own "
            "terminal.)")
SCHEDULED_REASON = ("polyrepo gate: a scheduled prompt can't carry the user's commands: /polyrepo:approve and "
                    "/polyrepo:override-review count only when the user types them, and a prompt CronCreate or a /loop "
                    "sends later looks typed to the hooks. Ask the user to type it.")
LOST_REASON = ("polyrepo gate: after `{what}` the gate can't tell which folder this runs in, so it can't tell what the "
               "push carries. Write the folder out: `cd <path> && git push ...` or `git -C <path> push ...`.")
REMOVERS = ("mv", "git mv", "rm", "rmdir", "trash", "unlink", "git rm")
CD = {"cd", "pushd", "popd", "chdir", "set-location", "sl", "push-location", "pushl", "pop-location", "popl"}


MARK = "\x00"  # where plain_text left text out: MARK, the index of that text in its `dropped` list, MARK
MARKED = re.compile(MARK + r"(\d+)" + MARK)


def plain_text(command: str, dropped: Optional[List[str]] = None) -> str:
    """The command as the checks read it, as bash reads it: `#` comments left out, line continuations joined, `$'…'`
    as a plain quoted string, and arithmetic as `0`. Heredoc bodies (text, not commands) and `$(…)` inside double
    quotes (the tokenizer can't nest quotes) are left out too: each goes into `dropped`, marked where it was."""
    return _scan(command, 0, [] if dropped is None else dropped)[0]


def _arithmetic_end(command: str, i: int) -> int:
    """The index after the `))` that closes the `((` or `$((` at i."""
    depth, i = 0, i + (1 if command[i] == "$" else 0)
    while i < len(command):
        depth += {"(": 1, ")": -1}.get(command[i], 0)
        i += 1
        if depth == 0:
            break
    return i


def _scan(command: str, i: int, dropped: List[str], closing: bool = False) -> Tuple[str, int]:
    """plain_text from index i; with `closing`, up to the `)` that closes a `$(`, returning the index after it."""
    out, n, quote, bodies, depth, cases = [], len(command), "", [], 0, 0
    while i < n:
        c = command[i]
        if quote == "'":
            quote = "" if c == "'" else quote
        elif command.startswith("$((", i) or not quote and command.startswith("((", i) and (
                i == 0 or command[i - 1] in " \t\n;&|("):  # arithmetic: `$((1 << 3))` is no heredoc
            out.append("0")
            i = _arithmetic_end(command, i)
            continue
        elif quote == '"' and command.startswith("$(", i):  # "$(cat <<'EOF' … EOF)": a commit or PR message
            end = _scan(command, i + 2, dropped, closing=True)[1]
            dropped.append(command[i:end])
            out.append(f"$({MARK}{len(dropped) - 1}{MARK})")
            i = end
            continue
        elif quote == '"':
            if c == "\\" and i + 1 < n:
                out.append(command[i:i + 2])
                i += 2
                continue
            quote = "" if c == '"' else quote
        elif c == "\\":
            out.append("" if command[i + 1:i + 2] in ("\n", "") else command[i:i + 2])  # a continuation, or a last `\`
            i += 2
            continue
        elif command.startswith("$'", i):  # $'it\'s': as "it's", which the tokenizer reads
            j, text = i + 2, ""
            while j < n and command[j] != "'":
                escaped = command[j] == "\\" and j + 1 < n and command[j + 1] in "'\"\\"
                text += command[j + 1] if escaped else command[j]
                j += 2 if escaped else 1
            if j >= n:  # it doesn't close: the tokenizer says so
                out.append(command[i:])
                break
            out.append('"' + re.sub(r'(["\\])', r"\\\1", text) + '"')
            i = j + 1
            continue
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|()"):
            i = command.find("\n", i) if "\n" in command[i:] else n
            continue
        elif closing and re.match(r"(case|esac)\b", command[i:]) and (i == 0 or command[i - 1] in " \t\n;&|("):
            cases += 1 if command.startswith("case", i) else -1  # a pattern's `)` closes nothing
        elif closing and c in "()":
            if c == ")" and depth == 0 and not cases:
                return "".join(out), i + 1
            depth += 0 if c == ")" and depth == 0 else 1 if c == "(" else -1
        elif command.startswith("<<", i) and not command.startswith("<<<", i) and command[i - 1:i] != "<":
            m = DELIMITER.match(command, i + 2)
            if m:
                dropped.append("")
                bodies.append((bool(m.group(1)), m.group(3), len(dropped) - 1))
                out.append(command[i:m.end()] + MARK + str(len(dropped) - 1) + MARK)
                i = m.end()
                continue
        elif c == "\n" and bodies:  # the bodies start on the next line and end at a line that is their word
            out.append(c)
            i += 1
            for tabs, word, k in bodies:
                lines = []
                while i < n:
                    end = command.find("\n", i) if "\n" in command[i:] else n
                    line, i = command[i:end], end + 1
                    if (line.lstrip("\t") if tabs else line) == word:
                        break
                    lines.append(line)
                dropped[k] = "\n".join(lines)
            bodies = []
            continue
        out.append(c)
        i += 1
    return "".join(out), n


def resolve(arg: str) -> str:
    """~, $HOME and other variables the hook can see, expanded; anything else is left as it is."""
    arg = os.path.expanduser(arg) if arg.startswith("~") else arg
    return os.path.expandvars(arg) if "$" in arg else arg


def at_path(base: Path, value: str) -> Path:
    """`value` as a path from `base`; a word a command computes (`$(…)`) leaves `base` as it is."""
    if MARK in value:
        return base
    value = resolve(value)
    return Path(value) if Path(value).is_absolute() else base / value


def cd_to(folder: str, cwd: Path) -> Optional[Path]:
    """Where `cd <folder>` goes when the folder is written out; None for one a variable or a command computes."""
    if MARK in folder or "$" in resolve(folder) or "`" in folder:
        return None
    return at_path(cwd, folder)


def move(state: dict, word: str, args: List[str], powershell: bool) -> None:
    """Follow cd, pushd, popd and `cd -` (PowerShell: Set-Location, Push-Location, Pop-Location, `cd -`): the folder
    stack and the folder before. A move the gate can't follow (a computed folder, popd with nothing pushed, a stack
    rotation) leaves the folder unknown: `state["lost"]` names it, and a push after it is blocked."""
    word, cwd = word.lower(), state["cwd"]
    pop, push = word in ("popd", "pop-location", "popl"), word in ("pushd", "push-location", "pushl")
    words = [a for a in args if a in ("-", "+") or not a.startswith("-")]  # -P, -L, -Path: options

    def lose():
        state["lost"] = " ".join([word] + args)

    if pop:
        if args or not state["stack"]:
            return lose()
        state["prev"], state["cwd"] = cwd, state["stack"].pop()
        return None
    if push and not words:  # pushd alone swaps the folder and the top of the stack
        if args or not state["stack"]:
            return lose()
        top = state["stack"].pop()
        state["stack"].append(cwd)
        state["prev"], state["cwd"] = cwd, top
        return None
    target = words[0] if words else "~"  # cd alone goes home
    if target == "-":  # bash goes to the folder before, PowerShell one step back in its history
        dest = (state["history"].pop() if state["history"] else None) if powershell else state["prev"]
    elif target == "+" or push and re.match(r"^[+-]\d+$", target):
        dest = None
    else:
        dest = cd_to(target, cwd)
    if dest is None:
        return lose()
    if os.path.isabs(resolve(target)):
        state["lost"] = ""  # a folder written out in full is known again; one relative to an unknown folder isn't
    if push:
        state["stack"].append(cwd)
    if not (powershell and target == "-"):
        state["history"].append(cwd)
    state["prev"], state["cwd"] = cwd, dest
    return None


def record_name(arg: str) -> Optional[str]:
    """The record a path names by its whole file name, in any letter case: approval.json, not preview.json."""
    name = re.split(r"[/\\]", resolve(arg))[-1]
    name = unicodedata.normalize("NFC", name).casefold()
    return name if name in PROTECTED else None


def expanded(words: List[str], base: Path) -> List[str]:
    """Words with their glob patterns expanded in `base`, as the shell does (`*` leaves dot files out, `.*` takes
    them); a pattern that matches nothing stays as written."""
    out = []
    for w in words:
        if MARK not in w and any(c in w for c in "*?[") and "$" not in w:
            pattern = resolve(w)
            found = sorted(glob.glob(pattern if os.path.isabs(pattern) else str(base / pattern)))
            out += [f if os.path.isabs(pattern) else os.path.relpath(f, str(base)) for f in found] or [w]
        else:
            out.append(w)
    return out


def fold(path: str) -> str:
    """A path as the file system compares names: in any letter case and Unicode form on macOS and Windows."""
    return unicodedata.normalize("NFC", path).casefold() if sys.platform in ("darwin", "win32") else path


def written_target(base: Path, word: str) -> str:
    """What a command acts on when given `word`: a link itself, but its target when written with a trailing slash
    (`rm -rf link/` empties the folder it points to); as the file system compares names."""
    path = at_path(base, word)
    if word.endswith(("/", "/.")) or path.name in (".", ".."):
        real = os.path.realpath(str(path))
    else:
        real = os.path.join(os.path.realpath(str(path.parent)), path.name)
    return fold(real)


def is_knowledge(ws: Workspace, base: Path, word: str, above: bool = False) -> bool:
    """`word` names the knowledge repo itself or its marker; with `above`, a folder that holds the knowledge repo
    counts too (removing it removes the knowledge repo)."""
    kr = ws.knowledge
    if MARK in word:
        return False
    target = written_target(base, word)
    home = written_target(kr.parent, kr.name)
    return (any(target == written_target(kr.parent, name) for name in (kr.name, f"{kr.name}/{MARKER}"))
            or above and home.startswith(target.rstrip(os.sep) + os.sep))


def holding_records(ws: Workspace, base: Path, word: str) -> Optional[str]:
    """The workspace-relative folder `word` names when moving or removing it takes task records with it: the hub's
    tasks/ folder or a folder above it (the hub), or a folder inside tasks/ that holds an approval, evidence or review
    record; None otherwise."""
    if MARK in word:
        return None
    target = written_target(base, word).rstrip(os.sep)
    kr = written_target(ws.knowledge.parent, ws.knowledge.name)
    places = {written_target(ws.tasks_dir.parent, ws.tasks_dir.name), fold(os.path.realpath(str(ws.tasks_dir)))}
    real = os.path.realpath(str(at_path(base, word)))
    shown = lambda: "/".join(ws.relative(at_path(base, word)) or (word,))
    if any(target == tasks or (tasks.startswith(target + os.sep) and target.startswith(kr + os.sep))
           for tasks in places):
        return shown()
    if any(target.startswith(tasks + os.sep) for tasks in places) and os.path.isdir(real):
        names = {n.casefold() for n in (APPROVAL, EVIDENCE, REVIEW)}
        for _, _, files in os.walk(real):
            if any(f.casefold() in names for f in files):
                return shown()
    return None


def target_directory(word: str, args: List[str]) -> Tuple[Optional[str], Optional[int]]:
    """The folder `-t`/`--target-directory` names for mv, cp, ln and install (also `-t<dir>`, `--target-directory=<dir>`
    and a short-option cluster ending in t, `-rt <dir>`), and the index of the argument it took, if separate. rsync's
    and git mv's `-t` are something else."""
    if word not in ("mv", "cp", "ln", "install"):
        return None, None
    for i, a in enumerate(args):
        if a == "--":
            break
        if a == "--target-directory" or re.match(r"^-[a-zA-Z]*t$", a):
            return (args[i + 1], i + 1) if i + 1 < len(args) else (None, None)
        if a.startswith("--target-directory="):
            return a.split("=", 1)[1], None
        if re.match(r"^-t.", a):
            return a[2:], None
    return None, None


PS_REMOVE = {"remove-item", "rm", "del", "erase", "rd", "rmdir", "ri"}
PS_MOVE = {"move-item", "mv", "move", "mi", "rename-item", "ren", "rni"}
PS_COPY = {"copy-item", "cp", "copy", "cpi"}


def ps_knowledge_reason(ws: Workspace, word: str, args: List[str], cwd: Path) -> Optional[str]:
    """In PowerShell, removing, moving or renaming the knowledge repo or its marker, or copying the knowledge repo into
    the workspace: Remove-Item, Move-Item, Rename-Item, Copy-Item and their usual aliases, with -Path, -LiteralPath,
    -Destination and -NewName (or a prefix of three letters or more) or positional paths."""
    word = word.lower()
    if word not in PS_REMOVE | PS_MOVE | PS_COPY:
        return None
    named = lambda a, *full: len(a) >= 3 and any(f.startswith(a) for f in full)
    sources, positional, dest, i = [], [], None, 0
    while i < len(args):
        a = args[i]
        name, _, inline = a.lower().partition(":")
        value = (inline and a.split(":", 1)[1]) or (args[i + 1] if i + 1 < len(args) else "")
        step = 1 if inline else 2
        if not a.startswith("-") or len(a) == 1:
            positional += [p for p in a.split(",") if p]
            i += 1
        elif named(name, "-path", "-literalpath", "-pspath") or name == "-lp":
            sources += [p for p in value.split(",") if p]
            i += step
        elif named(name, "-destination", "-newname"):
            dest, i = value, i + step
        elif named(name, "-filter", "-include", "-exclude", "-credential", "-stream"):
            i += step
        else:  # a switch: -Recurse, -Force
            i += 1
    if word in PS_REMOVE:
        sources += positional
    else:
        sources += positional[:1]
        dest = dest or (positional[1] if len(positional) > 1 else None)
    sources = expanded(sources, cwd)
    kr = ws.knowledge
    if word in PS_COPY:
        into = at_path(cwd, dest) if dest else cwd
        if ws.contains(into) and any(is_knowledge(ws, cwd, s) for s in sources):
            return KNOWLEDGE_COPY_REASON.format(kr=kr.name)
        return None
    if any(is_knowledge(ws, cwd, s, above=word in PS_REMOVE) for s in sources):
        return KNOWLEDGE_REASON.format(kr=kr.name)
    held = next((h for s in sources for h in [holding_records(ws, cwd, s)] if h), None)
    return RECORDS_REASON.format(path=held) if held else None


def record_reason(ws: Workspace, tokens: List[str], cwd: Path, powershell: bool = False) -> Optional[str]:
    """A plain write onto a record of this workspace that this part of a command names: a redirect onto it; cp, ln,
    install, rsync, mv or git mv onto it, or into a workspace folder under its name; mv, rm, unlink or truncate of it,
    git mv or git rm too; tee, sed -i or perl -i on it. Moving or removing the knowledge repo or its marker, or a folder
    holding task records (mv, rm, rmdir, trash, git mv, git rm), and copying the knowledge repo into the workspace (cp,
    rsync), with globs expanded in the folder the command runs in. In PowerShell, any cmdlet but a reading one, in a part that names a record in
    the workspace or moves one into a workspace folder."""
    word, args = command_word(tokens)

    def named(words: List[str], base: Path = cwd) -> Optional[str]:  # a copy out, to /tmp/review.json, isn't one
        return next((n for w in words for n in [record_name(w)] if n and ws.contains(at_path(base, w))), None)

    record = named(list(redirect_targets(tokens)))  # `cat a.json > hub/tasks/<id>/evidence.json`, in either shell
    if record:
        return protected_reason(record)
    if powershell and word.lower() != "git":  # the knowledge repo; a record it names, or one it moves or copies in
        reason = ps_knowledge_reason(ws, word, args, cwd)
        if reason:
            return reason
        # a list is one word with commas (`Remove-Item a.json, b`), a .NET call's arguments too (`('a.json', '{}')`)
        words = [w for t in tokens for w in (re.split(r"[,()]", t) if not re.search(r"\s", t) else [t]) if w]
        into = [t for t in words[1:] if (t.endswith(("/", "\\")) or at_path(cwd, t).is_dir())
                and ws.contains(at_path(cwd, t))]
        record = named(words) or (next((n for n in map(record_name, words) if n), None) if into else None)
        calls = [w for w in words if w.startswith("[") and "]::" in w]  # every .NET call in it, not only the first
        reads = ((word.lower() in PS_READS or PS_READ_CALL.match(word)) and all(PS_READ_CALL.match(c) for c in calls)
                 and not any("{" in t for t in tokens))  # a script block runs any command
        return protected_reason(record) if record and not reads else None
    hits, base, args = [], cwd, without_redirects(args)
    if word == "git":  # git mv and git rm, in the folder -C names
        folders, args = git_parts(args)[:2]
        base, (word, args) = git_where(cwd, folders), (("git " + args[0], args[1:]) if args else ("git", []))
    into, taken = target_directory(word, args)
    operands = [a for i, a in enumerate(args) if not a.startswith("-") and i != taken]
    if word in REMOVERS + ("cp", "rsync"):
        operands = expanded(operands, base)
    kr = ws.knowledge
    if word in REMOVERS and not (word == "git rm" and "--cached" in args):
        moves = word in ("mv", "git mv")
        sources = operands[:-1] if moves and not into else operands  # a move's last operand is where it lands
        if any(is_knowledge(ws, base, o, above=not moves) for o in sources):
            return KNOWLEDGE_REASON.format(kr=kr.name)
        held = next((h for o in sources for h in [holding_records(ws, base, o)] if h), None)
        if held:
            return RECORDS_REASON.format(path=held)
    if word in ("cp", "rsync") and (len(operands) > 1 or into and operands):
        sources = operands if into else operands[:-1]
        target = into or operands[-1]
        remote = word == "rsync" and (re.match(r"^[^/]*:", target) or target.startswith("rsync://"))
        if not remote and ws.contains(at_path(base, target)) and any(is_knowledge(ws, base, o) for o in sources):
            return KNOWLEDGE_COPY_REASON.format(kr=kr.name)
    if word in ("mv", "git mv"):  # a record moved away is gone; one moved in lands as the target below
        hits += operands
    if word in ("rm", "tee", "unlink", "truncate", "git rm", "trash", "rmdir"):
        hits += operands
    elif word in ("sed", "perl") and in_place(word, args):
        hits += operands
    elif word in ("cp", "ln", "install", "rsync", "mv", "git mv"):
        target = into
        if target is None and len(operands) > 1:
            target = operands[-1]
        elif target is None and word == "ln" and operands:  # `ln -s /tmp/approval.json`: into this folder
            target = "."
        if target:
            hits.append(target)
            folder = at_path(base, target)
            if (target.endswith("/") or folder.is_dir()) and ws.contains(folder):  # lands under the source's name
                hits += [at_path(folder, Path(o).name).as_posix() for o in operands if o != target]
    record = named(hits, base)
    return protected_reason(record) if record else None


def in_place(word: str, args: List[str]) -> bool:
    """`sed -i`, `sed -ni.bak`, `perl -pi -e`, `--in-place`; not `perl -Mstrict` or `-Ilib`, whose `i` is a value."""
    takes_rest = {"perl": "MmIeEdDxF", "sed": "efl"}[word]
    for a in args:
        if a.startswith("--in-place"):
            return True
        if not a.startswith("-") or a.startswith("--"):
            continue
        rest = a[1:]
        while rest:
            ch, rest = rest[0], rest[1:]
            if ch == "i":
                return True
            if ch in takes_rest:
                break
            if word == "perl" and ch in "l0":  # an optional number, then more switches: -lpi, -0777pi
                rest = rest.lstrip("0123456789")
    return False


def user_only_reason(tokens: List[str]) -> Optional[str]:
    """task.py approve or override-review written out (after `--root <path>` or `--`), or the approval or review
    hook run directly."""
    word, args = command_word(tokens)
    hook = word if word in HOOKS else next((Path(a).name for a in args if Path(a).name in HOOKS), None)
    if hook and (word in HOOKS or INTERPRETER.match(word)):
        return protected_reason(REVIEW) if hook == "review_record.py" else SELF_APPROVAL_REASON
    for i, t in enumerate(tokens):
        if Path(t).name != "task.py":
            continue
        rest = tokens[i + 1:]
        while rest and (rest[0].startswith("--r") or rest[0] == "--"):  # --root <path>, or a prefix argparse takes
            rest = rest[1:] if "=" in rest[0] or rest[0] == "--" else rest[2:]
        if rest[:1] == ["approve"]:
            return SELF_APPROVAL_REASON
        if rest[:1] == ["override-review"]:
            return OVERRIDE_REASON
    return None


def git_parts(args: List[str]) -> Tuple[List[str], List[str], bool]:
    """git's global options: the -C folders, then the subcommand and its arguments, and whether every other global
    option is one of GIT_FLAGS."""
    folders, rest, plain = [], list(args), True
    while rest and rest[0].startswith("-"):
        if rest[0] == "-C" and len(rest) > 1:
            folders.append(rest[1])
            rest = rest[2:]
            continue
        plain = plain and rest[0] in GIT_FLAGS
        rest = rest[2:] if rest[0] in GIT_VALUED else rest[1:]
    return folders, rest, plain


def git_where(cwd: Path, folders: List[str]) -> Path:
    for folder in folders:
        cwd = at_path(cwd, folder)
    return cwd


def push_revs(args: List[str]) -> Tuple[List[str], str]:
    """What `git push <args>` carries: the source of each refspec (HEAD when none), or ["--all"] for every ref; and
    the task a `polyrepo/<id>` refspec names."""
    if any(a.split("=")[0] in ("--all", "--branches", "--mirror", "--tags") for a in args):
        return ["--all"], ""
    valued = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}  # options that take the next word
    plain = [a for i, a in enumerate(args) if not a.startswith("-") and (i == 0 or args[i - 1] not in valued)]
    specs = [x for k, x in enumerate(plain[1:]) if not (x == "tag" and k + 2 < len(plain))]  # `tag v1` is v1
    if any(a in ("--delete", "-d") for a in args):
        return [], ""  # it deletes branches on the remote: no commits leave
    revs = [s.lstrip("+").split(":", 1)[0] for s in specs if not s.lstrip("+").startswith(":")] if specs else ["HEAD"]
    named = next((m.group(1) for spec in specs for m in [re.search(r"polyrepo/([^:\s]+)", spec)] if m), "")
    return revs, named


def may_commit(tokens: List[str]) -> bool:
    """Whether a part of a command could add or move commits before a push later in the same command."""
    word, args = command_word(tokens)
    if redirect_targets(tokens):
        return True  # echo <sha> > .git/refs/heads/<branch>
    if word in SAFE_BEFORE_PUSH:
        return False
    if word == "git":
        rest, plain = git_parts(without_redirects(args))[1:]
        if rest[:1] == ["branch"] and any(not a.startswith("-") for a in rest[1:]):
            return True  # branch -f safe evil: moves the branch the push then names
        if rest[:1] == ["fetch"] and any(":" in a for a in rest[1:]):
            return True  # fetch . evil:safe
        return not plain or not rest or rest[0] not in GIT_SAFE_BEFORE_PUSH
    return not (word == "gh" and args[:1] == ["pr"])


def publish_reason(ws: Workspace, tokens: List[str], cwd: Path, alone: bool = True) -> Optional[str]:
    """`git push` and `gh pr create|merge|ready` from a service repo come after `task.py close`, with the code close
    saw: the code that leaves the machine is the code that was verified and reviewed. While a task is in progress,
    a repo outside its scope isn't pushed either (git would no longer see the commits close looks for)."""
    word, args = command_word(tokens)
    args = without_redirects(args)  # `git push origin <branch> 2>&1`: the `2` and `1` aren't refspecs
    if word == "git":
        folders, rest, plain = git_parts(args)
        where = git_where(cwd, folders)
        if not plain and "push" in rest[:2] and not (hub_git(ws, where) and not ws.units()):  # not `commit -m push`
            return ("polyrepo gate: in a workspace, run `git push` without global options other than -C, -P, "
                    "--no-pager or --no-optional-locks, so the gate "
                    "can tell which repo it pushes and what it carries.")
        if rest[:1] != ["push"]:
            return None
        revs, named_task = push_revs(rest[1:])
    elif word == "gh" and args[:1] == ["pr"] and args[1:2] in (["create"], ["new"], ["merge"], ["ready"]):
        where = cwd
        head = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--head", "-H")), None)
        head = head or next((a.split("=", 1)[1] for a in args if a.startswith("--head=")), None)
        revs = [head] if head and ":" not in head else ["HEAD"]
        named_task = (re.search(r"polyrepo/(\S+)", head or "") or [None, ""])[1]
    else:
        return None
    repo, place = ws.locate(where)
    kind, kplace = ws.in_knowledge(where)
    if kind and not kplace:  # the knowledge repo's main checkout: its branch is the hub's
        return knowledge_push_reason(ws, revs, named_task, where, alone)
    if kind:  # a task's worktree of it: one branch for the task's units, whichever folder the push runs in
        repo, place = knowledge_unit(ws, kplace), kplace
    if not repo:
        return None
    active = ws.active_task_id()
    # a refspec naming polyrepo/<id> is that task's push, whether it is closed, parked or active
    named = named_task if valid_task_id(named_task) and (ws.task_dir(named_task) / "README.md").is_file() else ""
    task_id = place or named or active
    owners = [t for t, state in open_tasks(ws) if state == "awaiting merge" and repo in plan_state(ws, t)[1]
              and (place == t or not place and not ws.builds_in_worktree(repo, t))]
    if not place and not named and owners:
        task_id = owners[0]  # the checkout of a repo a closed task built in place
    if not task_id:
        return None
    status, scope = plan_state(ws, task_id)
    if status == "closed":
        if not alone:
            return (f"polyrepo gate: {repo} belongs to task {task_id}, which is closed. Push it, or open its PR, in a "
                    "command of its own (a `cd` before it is fine), so the gate checks the commits that leave, not "
                    "the ones before a commit in the same command.")
        return next((r for r in (released_reason(ws, task_id, repo, where, rev) for rev in revs) if r), None)
    if not place and repo not in scope:
        return (f"polyrepo gate: task {task_id} is in progress and {repo} isn't in its scope. Its changes would leave "
                "the machine without a plan; ask the user to push it themselves.")
    return (f"polyrepo gate: {repo} is part of task {task_id}, which isn't closed. Pushing it or opening its PR comes "
            "after /polyrepo:verify and `task.py close`, with the texts in the task README › Release, on the user's yes.")


def hub_git(ws: Workspace, where: Path) -> bool:
    """Whether `where` is in the hub's git: the knowledge repo's main checkout."""
    kind, place = ws.in_knowledge(where)
    return bool(kind) and not place


def knowledge_push_reason(ws: Workspace, revs: List[str], named_task: str, where: Path, alone: bool) -> Optional[str]:
    """From the knowledge repo's main checkout a push is the hub's, allowed; with units in it, not when it carries
    commits to their code that no remote has: a unit's code leaves on its task's branch, after close. A refspec
    naming polyrepo/<id> is that task's push."""
    units, kr = ws.units(), ws.knowledge.name
    if not units:
        return None  # a knowledge repo without code: the hub's pushes
    mine = [u for u in units if u in plan_state(ws, named_task)[1]] if valid_task_id(named_task) else []
    if mine:
        if plan_state(ws, named_task)[0] != "closed":
            return (f"polyrepo gate: polyrepo/{named_task} is the branch of task {named_task}, which isn't closed. "
                    "Pushing it or opening its PR comes after /polyrepo:verify and `task.py close`, with the texts in "
                    "the task README › Release, on the user's yes.")
        if not alone:
            return (f"polyrepo gate: push polyrepo/{named_task}, or open its PR, in a command of its own (a `cd` "
                    "before it is fine), so the gate checks the commits that leave.")
        return next((r for r in (released_reason(ws, named_task, mine[0], where, rev) for rev in revs) if r), None)
    if revs == ["--all"]:
        return (f"polyrepo gate: {kr}/ holds the code of {', '.join(units)}: push its branches by name (the hub's, or "
                "a closed task's polyrepo/<id>), not every ref.")
    if not alone and revs:
        return (f"polyrepo gate: {kr}/ holds the code of {', '.join(units)}: push from it in a command of its own (a "
                "`cd` before it is fine), so the gate checks the commits that leave, not the ones before a commit in "
                "the same command.")
    spec = code_pathspec(ws, ws.knowledge)
    closed = next((t for t, state in open_tasks(ws) if state == "awaiting merge"
                   and any(u in plan_state(ws, t)[1] for u in units)), "")
    branch = f" (task {closed}'s: `git push -u origin HEAD:polyrepo/{closed}`)" if closed else ""
    for rev in revs:
        if MARK in rev or not git_out(where, "rev-parse", "--verify", "-q", rev + "^{commit}"):
            return (f"polyrepo gate: write out a branch of {kr}/ that git knows, so the gate can check that it "
                    "carries no code a task hasn't closed.")
        if git_out(where, "rev-list", rev, "--not", "--remotes", "--", *spec):
            return (f"polyrepo gate: {rev} in {kr}/ carries commits to the code of its units ({', '.join(units)}) "
                    f"that no remote has. A unit's code leaves on its task's branch, polyrepo/<id>{branch}, after "
                    "/polyrepo:verify and `task.py close`; push the hub from a branch without them, or ask the user (a "
                    "new repo's first push, with no remote yet, is theirs).")
    return None


def released_reason(ws: Workspace, task_id: str, repo: str, where: Path, rev: str = "HEAD") -> Optional[str]:
    """After close, a commit takes only what close saw: each file the commits since close change, and each tracked
    file close saw changed but not yet committed, must hold the content it had then (recorded by task.py close in
    this workspace's .polyrepo.json). `rev` is what the push or PR carries."""
    if MARK in rev:
        return (f"polyrepo gate: write out what {repo} pushes (`git push -u origin HEAD` in the task's worktree): the "
                "gate can't check a branch a command computes.")
    record = ws.task_state("released", task_id)
    if not record:
        return None  # closed in another checkout: nothing recorded here to compare with
    seen = record.get(repo)
    again = reopen_hint(task_id).replace("If a PR review asked for changes, reopen it", "Reopen the task to change it")
    if not isinstance(seen, dict):
        return (f"polyrepo gate: {repo} isn't in what task {task_id} closed with: it left the task's scope at a later "
                "approval, so close, its tests and its review saw none of its commits. Bring it back in scope ("
                f"`task.py reopen {task_id} --reason \"...\"`, then the user approves the plan with it), or start a "
                "task for it.")
    folder = where if where.is_dir() else ws.code_dir(repo, task_id)
    top = git_out(folder, "rev-parse", "--show-toplevel")  # git diff names files from the top, not from a subfolder
    folder = Path(top.strip()) if top and top.strip() else folder
    if rev == "--all":  # --all, --mirror, --tags: more than the task's branch
        return (f"polyrepo gate: push only the task's branch (`git push -u origin HEAD` in its worktree), not every "
                f"ref of {repo}.")
    if not seen.get("tree") or git_try(folder, "cat-file", "-e", seen["tree"] + "^{tree}") is None:
        return (f"polyrepo gate: the code task {task_id} closed with is no longer in {repo}'s git (pruned), so the gate "
                "can't check what this push carries. " + again)
    if rev != "HEAD" and not git_out(folder, "rev-parse", "--verify", "-q", rev + "^{commit}"):
        differs = rev  # a revision the gate can't read
    else:
        quiet = ("-c", "core.quotePath=false")
        spec = ["--", *code_pathspec(ws, folder)] if ws.is_unit(repo) else []  # a monorepo: its code, not the hub
        if seen.get("head"):
            changed = git_try(folder, *quiet, "diff", "--name-only", seen["head"], rev, *spec)
            # a tracked file close tested with a change no commit carries: the push would publish it untested
            pending = git_try(folder, *quiet, "diff", "--name-only", "--diff-filter=MDT", seen["head"], seen["tree"],
                              *spec)
            names = sorted(set((changed or "").splitlines()) | set((pending or "").splitlines()))
            changed = None if changed is None or pending is None else "\n".join(names)
            differs = changed and git_try(folder, *quiet, "diff", "--name-only", seen["tree"], rev, "--",
                                          *[":(top,literal)" + n for n in names])
        else:  # no commit at close (a new repo): everything it carries must be what close saw
            changed = differs = git_try(folder, *quiet, "diff", "--name-only", seen["tree"], rev, *spec)
        if changed is None or differs is None:  # git failed: an error is no empty diff
            return (f"polyrepo gate: git couldn't compare what {repo} pushes with the code task {task_id} closed with, "
                    "so the push can't be checked. " + again)
    if not differs:
        return None
    return (f"polyrepo gate: {repo} has commits since `task.py close` that change code close didn't see, or a change "
            f"close tested isn't committed ({', '.join(differs.splitlines()[:5])}). Commit what close saw, as it was. "
            + again)


def checkout_paths(where: Path, args: List[str]) -> bool:
    """Whether `git checkout <args>` puts paths back rather than switching branch: paths after `--`, a commit and a
    path, or one word that is a file or folder here."""
    if "--" in args:
        return bool(args[args.index("--") + 1:])
    words, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ("-b", "-B", "--orphan"):
            skip = True
        elif not a.startswith("-"):
            words.append(a)
    return len(words) > 1 or bool(words) and at_path(where, words[0]).exists()


def untracked_loss(sub: str, rest: List[str]) -> bool:
    """`git clean` but a dry run, or `git stash` with untracked or ignored files (-u, -a, in any bundle of short
    flags): both take away files git doesn't track."""
    short = [a[1:] for a in rest[1:] if a.startswith("-") and not a.startswith("--")]
    if sub == "clean":
        return not ("--dry-run" in rest or any("n" in f for f in short))
    return sub == "stash" and rest[1:2] not in (["show"], ["list"]) and bool(
        {"--include-untracked", "--all"} & {a.split("=")[0] for a in rest}
                                   or any(set(f.split("m")[0]) & {"u", "a"} for f in short))


def hub_git_reason(ws: Workspace, tokens: List[str], cwd: Path) -> Optional[str]:
    """In the hub's git (the knowledge repo's main checkout), `git restore`, a
    `git checkout` of paths, `git apply`, `git am` and `patch` are blocked; at the workspace root `git apply` and
    `patch` too, since there they follow the patch's own paths. In the knowledge repo `git clean` and
    `git stash -u|-a` too."""
    word, args = command_word(tokens)
    args = without_redirects(args)
    if word == "patch":
        folder = None
        for i, a in enumerate(args):  # -d <dir>, --directory <dir>, -d<dir>, --directory=<dir>
            if a in ("-d", "--directory") and i + 1 < len(args):
                folder = args[i + 1]
            elif a.startswith("--directory="):
                folder = a.split("=", 1)[1]
            elif re.match(r"^-d.", a):
                folder = a[2:]
        where, sub, rest = (at_path(cwd, folder) if folder else cwd), "apply", []
    elif word == "git":
        folders, rest, _ = git_parts(args)
        where, sub = git_where(cwd, folders), (rest[0] if rest else "")
    else:
        return None
    in_hub = hub_git(ws, where)
    if in_hub and word == "git" and untracked_loss(sub, rest):
        return KNOWLEDGE_GIT_REASON.format(kr=ws.knowledge.name)
    try:
        at_root = where.resolve() == ws.root.resolve()
    except OSError:
        at_root = False
    opts = {a.split("=", 1)[0] for a in rest[1:] if a.startswith("-")} | ({"--dry-run"} if word == "patch" and
                                                                          "--dry-run" in args else set())
    if opts & HUB_GIT_READS and "--apply" not in opts or sub == "restore" and opts & {"--staged", "-S"} and not opts & {
            "--worktree", "-W", "--source", "-s"}:
        return None  # `git apply --check`, `git am --abort`, `git restore --staged <path>`: no file changes
    risky = (in_hub and (sub in ("restore", "am") or sub == "checkout" and checkout_paths(where, rest[1:]))
             or sub == "apply" and (in_hub or at_root))
    if risky and not in_hub:
        return ROOT_APPLY_REASON.format(kr=ws.knowledge.name)
    return HUB_GIT_REASON.format(hub=ws.knowledge.name) if risky else None


def unwrap_calls(command: str) -> str:
    """PowerShell: a .NET call's parentheses hold its arguments (`[IO.File]::ReadAllText('a.json')`), not a
    subexpression: they become spaces, so the call and the paths it names are read as one part."""
    out = list(command)
    for m in STATIC_CALL.finditer(command):
        depth, quote, j = 0, "", m.end() - 1
        while j < len(command):
            c = command[j]
            if quote:
                quote = "" if c == quote else quote
            elif c in "'\"":
                quote = c
            elif c in "()":
                depth += 1 if c == "(" else -1
                if not depth:
                    out[m.end() - 1] = out[j] = " "
                    break
            j += 1
    return "".join(out)


def shell_reason(ws: Workspace, command: str, cwd: Path, powershell: bool = False) -> Optional[str]:
    """Each part of the command (split at `;`, `&&`, `||`, `|`, parentheses and newlines), in the folder a
    written-out `cd` before it moved to; a `cd` inside `( … )` ends at its `)`."""
    dropped: List[str] = []
    if powershell:  # pwsh reads `\` as a path separator on every system (its escape is the backtick)
        command = unwrap_calls(command.replace("\\", "/"))
    try:
        tokens = shell_tokens(plain_text(command, dropped), strict=True)
    except ValueError:
        return UNREADABLE_REASON
    state = {"cwd": cwd, "prev": None, "stack": [], "history": [], "lost": "", "before_push": False, "piped": [],
             "after": ""}
    places = ("cwd", "prev", "stack", "history", "lost")
    folders: List[dict] = []  # the folder state at each open `(`
    part: List[str] = []
    for t in tokens + [";"]:
        if is_separator(t):
            reason = part and part_reason(ws, part, state, dropped, powershell)
            if reason:
                return reason
            part, state["after"] = [], t if part else state["after"]
        else:
            part.append(t)
        for ch in t if set(t) <= set("();<>|&\n") else "":  # `(`, `$(`, `<(` open a subshell; `)` ends it
            if ch == "(":
                folders.append({k: list(state[k]) if isinstance(state[k], list) else state[k] for k in places})
            elif ch == ")" and folders:
                state.update(folders.pop())
    return None


def publishes(tokens: List[str]) -> Tuple[bool, bool]:
    """(whether a part of a command pushes or opens a PR, whether it names its folder: `git -C <absolute path>`)."""
    word, args = command_word(tokens)
    args = without_redirects(args)
    if word == "git":
        folders, rest, _ = git_parts(args)
        return rest[:1] == ["push"], any(os.path.isabs(resolve(f)) for f in folders)
    return word == "gh" and args[:1] == ["pr"] and args[1:2] in (["create"], ["new"], ["merge"], ["ready"]), False


def part_reason(ws: Workspace, tokens: List[str], state: dict, dropped: List[str], powershell: bool) -> Optional[str]:
    after = state["after"]
    state["piped"] = (state["piped"] if "|" in after and "||" not in after else []) + tokens  # and what feeds it
    if powershell and tokens:  # `$r = Get-Content …`, `$r=gc …`, `[string]$r = …`: the command is the one assigned
        m = re.match(r"^(?:\[[\w.]+\])?\$[\w:]+(=(.*))?$", tokens[0])
        if m and m.group(2):
            tokens = [m.group(2)] + tokens[1:]
        elif m and m.group(1):  # `$r= Get-Content …`
            tokens = tokens[1:]
        elif m and len(tokens) > 2 and tokens[1] == "=":
            tokens = tokens[2:]
    word, args = command_word(tokens)
    cwd = state["cwd"]
    if word in ("cd", "pushd", "popd") or powershell and word.lower() in CD:
        move(state, word, without_redirects(args), powershell)
        return None
    pushing, named_folder = publishes(tokens)
    if state["lost"] and pushing and not named_folder:
        return LOST_REASON.format(what=state["lost"])
    fed = " ".join(state["piped"])
    fed += "".join(dropped[int(k)] for k in MARKED.findall(fed))
    reason = (user_only_reason(tokens)
              or (NESTED_REASON if word == "claude" and NESTED_USER_ONLY.search(fed) else None)
              or record_reason(ws, tokens, cwd, powershell)
              or publish_reason(ws, tokens, cwd, alone=not state["before_push"])
              or hub_git_reason(ws, tokens, cwd))
    state["before_push"] = state["before_push"] or may_commit(tokens)
    return reason


def shell_workspace(command: str, cwd: Path) -> Optional[Workspace]:
    """The workspace of the shell's directory or, from outside it, of any path the command names (`cd ws && ...`,
    `git -C ws/repo push`, `~/ws/...`)."""
    ws = find_workspace(cwd)
    if ws:
        return ws
    for tokens, _ in shell_segments(command):
        for t in tokens[:64]:
            t = t.split("=", 1)[1] if t.startswith("-") and "=" in t else t
            if not t or t.startswith("-") or "\n" in t:
                continue
            path = Path(resolve(t))
            path = path if path.is_absolute() else cwd / path
            try:
                if path.is_absolute() and (path.exists() or str(t).startswith(("/", "~"))):
                    ws = find_workspace(path)
            except OSError:
                ws = None
            if ws:
                return ws
    return None


def decide_shell(payload: dict) -> Optional[str]:
    command = (payload.get("tool_input") or {}).get("command") or ""
    cwd = Path(payload.get("cwd") or ".")
    ws = shell_workspace(command, cwd)
    if not ws or not ws.enforce_plan:
        return None
    return shell_reason(ws, command, cwd, powershell=payload.get("tool_name") == "PowerShell")


def decide_schedule(payload: dict) -> Optional[str]:
    """A prompt scheduled in a workspace that carries one of the user's commands."""
    ti = payload.get("tool_input") or {}
    texts = [v for v in ti.values() if isinstance(v, str)] if isinstance(ti, dict) else []
    if not any(SCHEDULED_USER_ONLY.search(t) for t in texts):
        return None
    places = [p for p in (os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd")) if p] or ["."]
    homes = [find_workspace(Path(p)) for p in places]  # the prompt may fire in either; the approval hook reads cwd
    return SCHEDULED_REASON if any(h and h.enforce_plan for h in homes) else None


def decide(payload: dict) -> Optional[str]:
    tool = payload.get("tool_name")
    if tool in FILE_TOOLS:
        return decide_file(payload)
    if tool in SHELL_TOOLS:
        return decide_shell(payload)
    if tool in SCHEDULE_TOOLS:
        return decide_schedule(payload)
    return None


def touches_workspace(payload: dict) -> bool:
    """Whether a call the gate couldn't check runs in, or names a path in, a polyrepo workspace."""
    cwd = Path(payload.get("cwd") or ".")
    ti = payload.get("tool_input") or {}
    try:
        if find_workspace(cwd):
            return True
        for key in ("file_path", "notebook_path", "path"):
            if isinstance(ti.get(key), str) and ti[key] and find_workspace(cwd / ti[key]):
                return True
        return bool(shell_workspace(ti.get("command") or "", cwd)) if isinstance(ti.get("command"), str) else False
    except Exception:
        return True  # can't tell either: block


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)  # never break the session on a malformed payload
    if not isinstance(payload, dict):
        sys.exit(0)  # not a hook payload
    cache_lookups()  # each folder is looked up once in this call
    try:
        reason = decide(payload)
    except WorkspaceError as e:  # two markers, an unreadable one: the workspace can't be told, so nothing is checked
        reason = f"polyrepo gate: {e} Until that is fixed, this call is blocked; tell the user."
    except Exception as e:  # a gate that crashes must not let the write through
        reason = (f"polyrepo gate: could not check this call ({type(e).__name__}: {e}), so it is blocked. "
                  "Tell the user; a hub file may be malformed.")
        if not touches_workspace(payload):
            reason = None  # outside a workspace the plugin has nothing to protect
    if reason:
        print(f"{reason}\n{USER_WAY}", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
