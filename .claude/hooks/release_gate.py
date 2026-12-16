#!/usr/bin/env python3
"""This repo's own release gate, for contributors' Claude Code sessions (not part of the plugin).

A commit here waits for the `release-reviewer` agent to approve the code as it will be committed: the plugin's
reviewer record, applied to the plugin's own development. A fix made after a review changes the code, so the review
runs again, on what changed since the last approval.

- SubagentStart (release-reviewer): notes the working tree as the reviewer starts.
- SubagentStop (release-reviewer): a first run whose last line is `Verdict: approve`, on a tree that stayed still
  while it read, is recorded as the approved tree in the repo's common git dir (`release-review.json`), which every
  checkout of the repo shares: a tree id is the same code in any of them. What it says
  reaches the user only, so it is kept there too, and PostToolUse on the Agent call that ran the reviewer hands it to
  the model.
- PreToolUse (Bash, PowerShell): a plain `git commit` in any checkout of this repo needs that checkout's working
  tree, and the staged code it commits, to be the approved one (a `git add -A` before it in the same command stages
  the working tree), with no path or `--only` that commits part of it; each part runs in the folder a written-out
  `cd`, `pushd` or `popd` moved to. Before it in the same command, only such a move and a plain `git add -A` (or
  `git add .`) may come: anything else may write (a redirect, `--output`, `git add -f` or `--chmod`), so a commit
  after it goes to a command of its own, as does one after a move to a folder the command computes; and the commit
  itself writes to no file.
  Heredoc bodies and comments are text, not commands, as the plugin gate reads them. A tag or push carries commits
  made this way, so it isn't checked. The user's own terminal is not checked.
- `release_gate.py diff [git diff options]`: what the next review reads, from this checkout's last approved tree (or,
  with none, the last release tag) to the working tree, new files included.

Limits, as one class: anything but a plain `git commit` written out in the command (a nested shell, a substitution,
an alias, a commit that merge, cherry-pick, revert, rebase or am makes, a move that fails, such as a `cd` to a
missing folder, after which the shell runs the next part where it was), a tool
that writes the state file, and the prompt the reviewer is given.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugin" / "scripts"))
import polyrepo_lib as lib  # noqa: E402  the plugin gate's shell parser: VAR=x, env and keywords are skipped
from plan_gate import CD, move, plain_text  # noqa: E402  and its reading of a command (heredoc bodies and comments
# left out) and of a move to another folder

AGENT = "release-reviewer"
STATE = "release-review.json"
VERDICT = re.compile(r"[\s*_`#]*verdict\W{0,4}\s*(approve|changes requested)[\s*_`.]*", re.I)  # as the plugin's
GIT_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}  # git's global options that take the next word
COMMIT_VALUED = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--reuse-message", "--reedit-message",  # with
                 "--template", "--author", "--date", "--cleanup", "--fixup", "--squash", "--trailer"}  # the next word
OWN_TERMINAL = " (This guards the agent's commands only: the user's own terminal is not checked.)"


def git(cwd: Path, *args: str, env=None) -> str:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
    return r.stdout.strip() if r.returncode == 0 else ""


def tree_now(top: Path) -> str:
    """The tree a `git add -A` and commit would make, from a copy of the checkout's own index: tracked and new files,
    ignored ones left out unless already staged (a `git add -f` before)."""
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(d) / "index")}
        index = Path(git(top, "rev-parse", "--git-path", "index") or top / ".git" / "index")
        index = index if index.is_absolute() else top / index
        if index.is_file():
            shutil.copy2(index, env["GIT_INDEX_FILE"])  # its time kept: git rechecks a file written as late as it
        elif git(top, "rev-parse", "--verify", "-q", "HEAD"):
            git(top, "read-tree", "HEAD", env=env)
        git(top, "add", "-A", env=env)
        return git(top, "write-tree", env=env)


def common_dir(top: Path) -> str:
    """The git dir every checkout of the repo shares (a linked worktree's own git dir is inside it)."""
    found = git(top, "rev-parse", "--git-common-dir")
    return str((top / found).resolve()) if found else ""


def own_dir(top: Path) -> str:
    """This checkout's own git dir: a linked worktree's, or the main checkout's."""
    return git(top, "rev-parse", "--absolute-git-dir") or str(top / ".git")


def state_file(top: Path) -> Path:
    return Path(common_dir(top) or top / ".git") / STATE


def load(top: Path) -> dict:
    try:
        data = json.loads(state_file(top).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(top: Path, data: dict) -> None:
    state_file(top).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def last_text(transcript: str) -> str:
    text = ""
    try:
        for line in Path(transcript).read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            content = (entry.get("message") or {}).get("content") if entry.get("type") == "assistant" else None
            parts = [(c.get("input") or {}).get("message", "") if c.get("type") == "tool_use"
                     and c.get("name") == "SubagentHandback" else c.get("text", "")
                     for c in content if isinstance(c, dict)] if isinstance(content, list) else []
            if any(isinstance(x, str) and x for x in parts):
                text = "\n".join(x for x in parts if isinstance(x, str))
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    return text


def verdict(message: str) -> str:
    lines = [line.strip() for line in (message or "").splitlines() if line.strip()]
    m = VERDICT.fullmatch(lines[-1]) if lines else None
    return m.group(1).lower() if m else ""


def say(text: str, top: Path) -> None:
    """Shown to the user; kept for the PostToolUse hook, which hands it to the model that ran the reviewer."""
    print(json.dumps({"systemMessage": text}))
    data = load(top)
    data["note"] = text
    save(top, data)


def hand_over(payload: dict, top: Path) -> None:
    """PostToolUse on the Agent call that ran the release reviewer: what SubagentStop said, for the main session."""
    if (payload.get("tool_input") or {}).get("subagent_type") != AGENT:
        return
    data = load(top)
    note = data.pop("note", None)
    if isinstance(note, str) and note:
        save(top, data)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))


def on_subagent(payload: dict, top: Path) -> None:
    agent = str(payload.get("agent_id") or "")
    data = load(top)
    runs, answered = data.setdefault("runs", {}), data.setdefault("answered", [])
    if payload.get("hook_event_name") == "SubagentStart":
        data.pop("note", None)  # a note no Agent call took (a reviewer run in the background) is not this run's
        if agent and agent not in answered:
            run = runs.get(agent) or {"tree": tree_now(top), "starts": 0}
            run["starts"] += 1
            runs[agent] = run
            data["runs"] = dict(list(runs.items())[-10:])
        save(top, data)
        return
    found = verdict(payload.get("last_assistant_message") or "") or verdict(last_text(
        payload.get("agent_transcript_path") or ""))
    if not found:
        if payload.get("stop_hook_active"):
            say("release gate: no verdict recorded: the release reviewer ended without a verdict line. Run it again.",
                top)
            return
        print("End with exactly one line: `Verdict: approve` or `Verdict: changes requested`.", file=sys.stderr)
        sys.exit(2)
    run = runs.pop(agent, None) if agent else None
    if agent:
        data["answered"] = (answered + [agent])[-200:]
    problem = ""
    if not run or run.get("starts", 0) != 1 or agent in answered:
        problem = "only a release reviewer's first run counts; start a new one"
    elif run.get("tree") != tree_now(top):
        problem = "the code changed while the reviewer read it; run it again, with no edits until it answers"
    if found == "approve" and not problem:
        data["approved_tree"] = run["tree"]
        bases = data.setdefault("bases", {})  # where this checkout's next review starts: each its own, since an
        bases[own_dir(top)] = run["tree"]  # approval elsewhere (another branch) isn't this checkout's last
        data["bases"] = dict(list(bases.items())[-20:])
        save(top, data)
        say("release gate: the release reviewer approved this tree; a commit may go ahead while it stays as it is.",
            top)
        return
    withdrawn = found != "approve" and data.pop("approved_tree", None)
    save(top, data)
    if problem:
        say(f"release gate: verdict not recorded: {problem}."
            + (" The earlier approval is withdrawn all the same: a review asked for changes." if withdrawn else ""),
            top)
    else:
        say("release gate: recorded: the release reviewer asked for changes"
            + ("; the earlier approval is withdrawn" if withdrawn else "") + ".", top)


def commit_paths(args: list) -> str:
    """What makes a `git commit` carry only some files (a path, `--`, `--only`, `--pathspec-from-file`), else ''."""
    rest = list(args)
    while rest:
        a = rest.pop(0)
        if a == "--":
            return a if rest else ""  # paths follow it; alone it ends the options and names none
        if a in ("-o", "--only") or a.startswith("--pathspec-from-file"):
            return a
        if a.startswith("--"):
            rest = rest[1:] if a in COMMIT_VALUED else rest  # `--message=x` carries its value
        elif a.startswith("-") and len(a) > 1:
            for i, c in enumerate(a[1:], 1):  # a cluster such as `-am`: a valued letter takes the rest, else the next
                if f"-{c}" in COMMIT_VALUED:
                    rest = rest if i < len(a) - 1 else rest[1:]
                    break
                if c in "Su":  # `-uno`, `-S<key>`: the rest is their own value
                    break
                if c == "o":
                    return a
        else:
            return a
    return ""


def blocked(command: str, cwd: Path, top: Path, powershell: bool = False) -> str:
    """A plain `git commit` in any checkout of this repo, read with the plugin gate's shell parser: that checkout's
    working tree must be the approved one. A part before it other than a move or a plain `git add -A` (or `git add .`)
    sends it to a command of its own: the check reads the tree as the command starts."""
    try:
        segments = lib.shell_segments(plain_text(command))
    except ValueError:
        return ""
    ours, before, staged = common_dir(top), "", set()
    where = {"cwd": cwd, "stack": [], "prev": None, "history": [], "lost": ""}
    for tokens, _sep in segments:
        word, raw = lib.command_word(tokens)
        word, args, writes = word.lower(), lib.without_redirects(raw), lib.redirect_targets(raw)
        part = " ".join([word] + raw)[:60]
        if word in ("cd", "pushd", "popd") or powershell and word in CD:
            move(where, word, args, powershell)
            if where["lost"] or writes:  # a folder the command computes: the commit's checkout is unknown
                before = before or part
            continue
        if word not in ("git", "git.exe"):
            before = before or part
            continue
        target, rest = Path(where["cwd"]), list(args)
        while rest and rest[0].startswith("-"):
            if rest[0] == "-C" and len(rest) > 1:
                target = (target / os.path.expanduser(rest[1])).resolve()
            rest = rest[2:] if rest[0] in GIT_VALUED else rest[1:]
        sub, rest = (rest[0], rest[1:]) if rest else ("", [])
        probe = target
        while not probe.exists() and probe != probe.parent:  # a folder the command makes: it is where its parent is
            probe = probe.parent
        found = git(probe, "rev-parse", "--show-toplevel")
        here = Path(found).resolve() if found else None
        whole = set(rest) & {"-A", "--all"} and set(rest) <= {"-A", "--all", "."} or rest == ["."]
        if sub != "commit" or "--dry-run" in rest:
            if sub == "add" and whole and not writes:  # the one part a commit may follow: it stages files as they
                if here and ("." not in rest or target.resolve() == here):  # are, and changes none; `.` is the
                    staged.add(here)  # folder it runs in, so the whole tree only at the top; `-A` from any folder
            else:  # anything else may write (a redirect, `--output`, `add -f` or `--chmod`): a command of its own
                before = before or part
            continue
        if not here or common_dir(here) != ours:
            continue  # another repo: its own gate
        if before:
            return (f"`git commit` after `{before}` in the same command: run it in a command of its own, so the gate "
                    "checks the code it carries.")
        if writes:
            return (f"`git commit` writing to `{writes[0]}`: the shell writes it as the commit starts, so the commit "
                    "may carry it; leave the redirect out.")
        only = commit_paths(rest)
        if only:
            return (f"`git commit` with `{only}` commits only some files, a tree the release reviewer didn't see: "
                    "`git add -A && git commit -m ...` commits the reviewed one.")
        approved = load(top).get("approved_tree")
        if not approved:
            return ("`git commit` waits for the release reviewer: run the release-check skill, whose independent "
                    "review (the release-reviewer agent) approves the final diff.")
        if tree_now(here) != approved:
            return ("`git commit` blocked: the code changed since what the release reviewer approved. A fix after a "
                    "review is a change too: run the release-check review again (it reads `release_gate.py diff`).")
        if here not in staged and git(here, "write-tree") != approved:
            return ("`git commit` blocked: the staged code isn't what the release reviewer approved, though the files "
                    "are. Stage them all in the same command: `git add -A && git commit ...`.")
    return ""


def diff(top: Path, options: list) -> int:
    base = (load(top).get("bases") or {}).get(own_dir(top), "")
    if not base or not git(top, "cat-file", "-t", base):
        base = git(top, "describe", "--tags", "--abbrev=0") or git(top, "rev-list", "--max-parents=0", "HEAD")
    print(f"# release gate: the diff from {base} (this checkout's last approved tree, else the last release tag) to "
          "the working tree, new files included", flush=True)
    return subprocess.run(["git", "-C", str(top), "diff", base, tree_now(top), *options]).returncode


def main() -> None:
    if sys.argv[1:2] == ["diff"]:
        top = Path(git(Path.cwd(), "rev-parse", "--show-toplevel") or ".").resolve()
        sys.exit(diff(top, sys.argv[2:]))
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
    top = Path(git(project, "rev-parse", "--show-toplevel") or project).resolve()
    event = payload.get("hook_event_name")
    if event == "PostToolUse":
        hand_over(payload, top)
        sys.exit(0)
    if event in ("SubagentStart", "SubagentStop"):
        if payload.get("agent_type") == AGENT:
            on_subagent(payload, top)
        sys.exit(0)
    reason = blocked(str((payload.get("tool_input") or {}).get("command") or ""), Path(payload.get("cwd") or project),
                     top, payload.get("tool_name") == "PowerShell")
    if reason:
        print(reason + OWN_TERMINAL, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
