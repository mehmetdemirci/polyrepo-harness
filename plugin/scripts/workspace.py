#!/usr/bin/env python3
"""Create and refresh a polyrepo workspace.

    workspace.py scaffold <root> [--name ticketing] [--repo polyrepo] [--monorepo] [--agents-md]
        Set up the knowledge repo <root>/<repo> (default `polyrepo`; an existing repo of that name becomes it):
        the hub template in <repo>/hub (never overwrites existing files), the marker <repo>/.polyrepo.json,
        git-ignored by <repo>/.gitignore, CLAUDE.md and AGENTS.md beside the hub; git-init it, then discover.
        --monorepo (setup 1): the system's code is inside the knowledge repo, and each folder there is a unit of
        scope. --agents-md also writes <root>/AGENTS.md for other AI tools started at the root. A re-run keeps
        the workspace's knowledge repo, and a teammate's clone of it (with no marker yet) becomes this
        workspace's. It checks that the workspace is found again from the root and from a repo.

    workspace.py discover [<root>]
        Register every git repo directly under <root> in the hub's polyrepo.json, and in a monorepo each
        folder of the knowledge repo as a unit (keeps roles you already wrote).

    workspace.py repo-pointer <root> <repo> [--write]
        Print the short CLAUDE.md a service repo can carry to point at the hub (it loads the hub's CLAUDE.md
        where no CLAUDE.md above the repo does); --write creates it (never overwrites). The user asks for it
        during /polyrepo:init.

    workspace.py estimate [<root>]
        Source size of the repos (tracked text files, without lockfiles) and the expected
        time of /polyrepo:init, scaled by repo count from rates measured on the demo
        (INIT_RATES); the setup it proposes from what the folder holds.

    workspace.py set-repo <repo> [--role ...] [--test ...] [--base-branch <branch>] [--planned]
        Record a repo's role and test command; --base-branch the branch its tasks start from (asked
        once per repo; "" clears it, and its next task asks again). --planned registers a repo a task will create
        (greenfield; in a monorepo, a unit): it is gated and scoped like the others before its folder exists.

    workspace.py stale [<root>]
    workspace.py tbd [<root>]       the open [TBD]s by repo, with each repo's default owners from CODEOWNERS

    workspace.py add-extension <folder> [--required --command "<cmd>" [--scope repo|workspace]]
        Copy a team extension into hub/skills/<name>/ and link it for Claude Code. A folder with
        SKILL.md named <step>-<what> (verify-secrets) runs during that polyrepo step; RULE.md is added
        to hub/rules.md. --required makes `task.py close` need the command passing; never downgrades.
        To make one optional again or remove it, the user edits hub/polyrepo.json.

    workspace.py extensions [--step verify]      list them; link-extensions re-creates the links

    workspace.py reference <skill>
        Print a skill's reference.md. A skill's own folder is outside the session's working directory, so
        a skill loads its detail through this pre-approved script, not by reading the file.

    workspace.py doctor [<root>] [--update-templates] [--merged <file> ...]
        Check the setup: Python and git, the hub's config, each repo's folder and test command, peer
        hubs, required extensions, and whether the hub's templates (workflow.md, tasks/_template/,
        CLAUDE.md, AGENTS.md) are this plugin version's. --update-templates writes this version's over
        each copy still as the plugin wrote it, and merges the plugin's change into one the team edited,
        keeping the team's lines; where both changed the same lines it writes nothing and prints the
        merge with conflict markers to resolve. --merged records that a person merged this
        version's template into the hub's copy (e.g. workflow.md), so doctor stops naming it. Exit code 1 if
        something needs fixing.
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import (APPROVAL, CONFIG, CONFLICT_MARK, HUB_TEMPLATES, MARKER, MARKER_VERSION, TEAM_OWNED,  # noqa: E402
                          WorkspaceError, git_out,
                          extensions, find_workspace, hub_text, merge_template, own_repo, plugin_version,
                          read_front_matter, read_marker, same_folder, scanned, template_base, template_files,
                          template_record, template_state, template_text, valid_task_id, write_marker, write_text)

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
# Measured on the demo system (6, 8 and 18 repos: 1.2, 2.5 and 2.6 minutes); estimate() scales them by repo count.
INIT_RATES = {
    "measured": "Sonnet 5.5 on the demo system",
    "minutes_per_batch_of_6": (0.8, 1.3),
    "demo_lines_per_repo": 870,
}
SKIP = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "packages.lock.json", "go.sum", "Cargo.lock", "poetry.lock"}
HUB_TEMPLATE = PLUGIN_ROOT / "templates" / "hub"
REPO_POINTER = PLUGIN_ROOT / "templates" / "repo-CLAUDE.md"


def copy_missing(src: Path, dst: Path) -> list:
    created = []
    for item in src.rglob("*"):
        target = dst / item.relative_to(src)
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            created.append(str(target.relative_to(dst)))
    return created


def fail(message: str) -> None:
    sys.exit(f"polyrepo: {message}")


def scaffold(root: Path, name: str, repo: str = "", monorepo: bool = False, agents_md: bool = False) -> None:
    """Set up the workspace at `root` (see the module docstring). `repo` is "" when not given."""
    root = root.resolve()
    if not root.is_dir():
        fail(f"{root} is not a directory")
    outer = find_workspace(root)
    if outer and outer.root != root:
        fail(f"{root} is inside the polyrepo workspace {outer.root}: run init there.")
    if outer:  # a re-run keeps the workspace's knowledge repo and hub
        if repo and repo != outer.knowledge.name:
            fail(f"this workspace's knowledge repo is {outer.knowledge.name}/ (its marker is in it), not {repo}/. To "
                 "rename it, the user moves the folder: nothing else needs to change.")
        repo = outer.knowledge.name
    repo = repo or "polyrepo"
    if not valid_task_id(repo) or repo.startswith("."):
        fail(f"--repo takes a folder name in {root}, not a path or a dot folder: {repo}")
    home = root / repo
    if not outer:
        if home.is_symlink() or home.exists() and not home.is_dir():
            fail(f"{home} is a link or a file; the knowledge repo is a folder of the workspace.")
        if not scanned(root):
            fail(f"{root} is your home folder, a folder above it or the file system's root: a workspace there isn't "
                 "found from its knowledge repo. Set it up in the folder that holds your repos.")
    existing = not outer and (home / ".git").exists()
    hub_name = outer.hub.name if outer else "hub"
    hub = home / hub_name
    clone = existing and (hub / CONFIG).is_file()  # a teammate's clone of the team's knowledge repo
    if (hub / ".git").exists() and not (hub / CONFIG).exists():
        fail(f"{hub} is a git repo of its own inside {home.name}/; the hub is a folder of the knowledge repo. Move it "
             "away, or name the knowledge repo otherwise with --repo <name>.")
    if hub.exists() and not (hub / CONFIG).exists() and any(hub.iterdir()):
        fail(f"{home.name}/{hub_name}/ exists and isn't a hub (no {CONFIG}): " + (
             "the hub goes in that folder of the repo, so the team renames that folder first." if existing else
             "name the knowledge repo otherwise with --repo <name>."))
    created = copy_missing(HUB_TEMPLATE, hub)
    wrote_marker = not os.path.lexists(str(home / MARKER))
    if wrote_marker:
        state = {"version": MARKER_VERSION, "root": "..", "hub": hub_name}
        (home / MARKER).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    cfg_file = hub / CONFIG
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    cfg.setdefault("name", name or root.name)
    if cfg.get("name") in ("", "{{NAME}}"):
        cfg["name"] = name or root.name
    if monorepo:
        cfg["monorepo"] = True  # setup 1: discover registers the knowledge repo's folders as units
    cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    for rel in created:  # only the files just made: the team's pages and approved task files keep their text
        f = hub / rel
        text = f.read_text(encoding="utf-8") if f.suffix == ".md" else ""
        if "{{NAME}}" in text:
            f.write_text(text.replace("{{NAME}}", cfg["name"]), encoding="utf-8")
    ignore_marker(home)
    created += write_pointers(home, "knowledge-CLAUDE.md", "pointer-AGENTS.md", hub_name)
    if not (home / ".git").exists():
        subprocess.run(["git", "init", "-q", "-b", "main", str(home)], check=False)
    ws = find_workspace(root)
    if not ws or ws.root != root or not same_folder(ws.marker_dir, home) or not lookup_works(ws):
        if wrote_marker:
            (home / MARKER).unlink()
        fail(f"the workspace at {root} isn't found again from its repos with its marker in {home.name}/; set it up in "
             "the folder that holds your repos (not your home folder), with a knowledge repo whose name doesn't start "
             "with a dot.")
    if not isinstance(cfg.get("templates"), dict):  # what the hub's templates were written from
        cfg["templates"] = template_record(ws, [rel for rel in template_files(owned_only=False) if rel in TEAM_OWNED
                                                or (hub / rel).is_file() and (hub / rel).read_bytes()
                                                == template_text(ws, rel).encode("utf-8")])
        cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        ws.config = cfg
    ws.update_marker()  # the marker's format version and the system's name; its other fields stay
    if agents_md and not (root / "AGENTS.md").exists():
        (root / "AGENTS.md").write_text(pointer_text("pointer-AGENTS.md", ws.hub_path), encoding="utf-8")
        created.append("../AGENTS.md")
    print(f"knowledge repo ready at {home}, with the hub in {ws.hub_path}/ ({len(created)} files created, existing "
          "files kept)")
    if clone:
        print(f"{home.name}/ is the team's knowledge repo, cloned: this checkout's marker is written and its files "
              "are kept; the rest is a re-run.")
    elif existing:
        print(f"{home.name}/ was a git repo already: it is the knowledge repo now, and its files stay as they are"
              + (f"; its folders are the system's code, each a unit of scope." if cfg.get("monorepo") else
                 f"; outside {hub_name}/ the gate leaves them alone, as the team's own files."))
    discover(root)
    link_extensions(root)  # a cloned hub may bring the team's extensions


def lookup_works(ws) -> bool:
    """Whether the workspace is found again from inside it: from its hub and from each of a few repos."""
    places = [ws.hub] + [d for d in repo_dirs(ws.root, ws.own_folders())[:3]]
    for place in places:
        if not place.is_dir():
            continue
        found = find_workspace(place)
        if not found or not same_folder(found.root, ws.root) or not same_folder(found.marker_dir, ws.marker_dir):
            return False
    return True


def pointer_text(template: str, hub_path: str) -> str:
    return (PLUGIN_ROOT / "templates" / template).read_text(encoding="utf-8").replace("{{HUB}}", hub_path)


def write_pointers(home: Path, claude: str, agents: str, hub_path: str) -> list:
    """CLAUDE.md and AGENTS.md beside the hub (side effect): written where missing; an existing CLAUDE.md only gets
    the hub's import line."""
    created = []
    for template, dst in ((claude, "CLAUDE.md"), (agents, "AGENTS.md")):
        if not (home / dst).exists():
            (home / dst).write_text(pointer_text(template, hub_path), encoding="utf-8")
            created.append(dst)
    target, hub_import = home / "CLAUDE.md", f"@{hub_path}/CLAUDE.md"
    if hub_import not in target.read_text(encoding="utf-8"):  # an existing CLAUDE.md must still load the hub
        with target.open("a", encoding="utf-8") as f:
            f.write(f"\n{hub_import}\n")
        print(f"added `{hub_import}` to your existing {home.name}/CLAUDE.md, so every "
              "session there loads the hub")
    return created


def marker_ignored(home: Path) -> bool:
    """Whether the knowledge repo's git leaves the marker out: it is this checkout's own state, not the team's."""
    return subprocess.run(["git", "-C", str(home), "check-ignore", "-q", MARKER], capture_output=True).returncode == 0


def ignore_marker(home: Path) -> None:
    """Add the marker to the knowledge repo's .gitignore (side effect), so no commit shares it."""
    gitignore = home / ".gitignore"
    text = gitignore.read_text(encoding="utf-8") if gitignore.is_file() else ""
    if f"/{MARKER}" not in text.splitlines():
        gitignore.write_text(text + ("\n" if text and not text.endswith("\n") else "") + f"/{MARKER}\n", encoding="utf-8")


def is_repo(path: Path) -> bool:
    return (path / ".git").exists()


def repo_dirs(root: Path, own=()) -> list:
    """The git repos side by side in root, as scaffold registers them and the session hint counts them: repos of their
    own, no dot folders, not the workspace's own folders (`own`, casefolded); a folder that can't be read is skipped."""
    return [d for d in sorted(root.iterdir()) if d.name.casefold() not in own and not d.name.startswith(".")
            and readable(own_repo, d)]


def ignored_dir(repo: Path, name: str) -> bool:
    """A folder the repo's git ignores (node_modules, dist): build output, never a unit."""
    return subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", name], capture_output=True).returncode == 0


def unit_dirs(ws) -> list:
    """In a monorepo, the knowledge repo's folders that are no unit yet: real folders, no dot folders, not the hub,
    and none a registered path already covers (a team that splits otherwise registers `polyrepo/services/a`)."""
    kr = ws.knowledge
    if not kr or not ws.config.get("monorepo") or not kr.is_dir():
        return []
    paths = [str(r.get("path") or r["name"]) for r in ws.repos]
    out = []
    for d in sorted(kr.iterdir()):
        rel = f"{kr.name}/{d.name}"
        if d.name.startswith(".") or d.name == ws.hub.name or d.is_symlink() or not d.is_dir() or ignored_dir(kr, d.name):
            continue
        if any(p == rel or p.startswith(rel + "/") or rel.startswith(p + "/") for p in paths):
            continue
        out.append(d)
    return out


def readable(check, path: Path) -> bool:
    try:
        return check(path)
    except OSError:
        return False


def head_of(ws, repo: str) -> str:
    """The commit a repo's service page is analysed at: its HEAD, or for a unit the last commit that changed it."""
    folder = ws.root / ws.git_folder(repo)
    if ws.is_unit(repo):
        rel = Path(*ws.repo_parts(repo)[1:]).as_posix()
        return subprocess.run(["git", "-C", str(folder), "rev-list", "-1", "HEAD", "--", rel],
                              capture_output=True, text=True).stdout.strip()
    rev = subprocess.run(["git", "-C", str(folder), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True)
    return rev.stdout.strip() if rev.returncode == 0 else ""


def discover(root: Path) -> None:
    ws = find_workspace(root)
    if not ws:
        fail("no .polyrepo.json here. Run scaffold first.")
    if not (ws.hub / CONFIG).is_file():
        fail(f"no {ws.hub_path}/{CONFIG}: the hub isn't there. Restore it, or run scaffold.")
    known = {r["name"]: r for r in ws.repos}
    on_disk = {d.name: d.name for d in repo_dirs(ws.root, ws.own_folders())}
    units = {d.name: f"{ws.knowledge.name}/{d.name}" for d in unit_dirs(ws)}
    taken = [n for n in units if n in known or n in on_disk]
    for n in taken:
        print(f"  {units.pop(n)}: not registered as a unit, since a repo named {n} is; the user registers it by hand")
    on_disk.update(units)
    # The team's order, so clones that differ between machines don't reorder the file. A planned repo (greenfield,
    # not created yet) or one not cloned on this machine stays: the config is the team's.
    found = list(known.values()) + [{"name": n, "role": "[TBD]"} for n in on_disk if n not in known]
    present = set()
    for entry in found:
        path = str(entry.get("path") or "")
        if path and (ws.root / path).is_dir() and (ws.is_unit(entry["name"]) or path in on_disk.values()):
            present.add(entry["name"])
        elif entry["name"] in on_disk:
            entry["path"] = on_disk[entry["name"]]
            present.add(entry["name"])
        if entry["name"] in present:
            entry.pop("planned", None)  # a planned repo that now exists is an ordinary one
    missing = [n for n in known if n not in present and not known[n].get("planned")]
    ws.config["repos"] = found
    (ws.hub / CONFIG).write_text(json.dumps(ws.config, indent=2) + "\n", encoding="utf-8")

    print(f"{ws.counted()} registered in {ws.hub_path}/{CONFIG}")
    for r in found:
        if r.get("planned"):
            print(f"  - {r['name']:<28} planned by a task, not created yet")
            continue
        if r["name"] in missing:
            print(f"  - {r['name']:<28} not cloned here")
            continue
        head = head_of(ws, r["name"]) or "(no commits)"
        print(f"  - {r['name']:<28} {'unit ' + r['path'] + ', last commit' if ws.is_unit(r['name']) else 'HEAD'} {head}")
    if missing:
        print(f"registered but not cloned here (kept in {CONFIG}): {', '.join(missing)}. Clone them next to the others, "
              f"or remove them from {ws.hub_path}/{CONFIG} if the system no longer has them.")


def repo_pointer(root: Path, repo: str, write: bool = False) -> None:
    """Print the pointer, or with --write create <repo>/CLAUDE.md (never overwrites an existing one). It imports the
    hub's CLAUDE.md, since no CLAUDE.md above the repo does; not in a unit, where the knowledge repo's does."""
    ws = find_workspace(root)
    if not ws:
        fail("not a polyrepo workspace")
    if repo not in ws.repo_names():
        fail(f"unknown repo {repo}")
    up = "/".join([".."] * (len(ws.repo_parts(repo)) - (1 if ws.is_unit(repo) else 0)))
    hub = f"{up}/{ws.hub.relative_to(ws.root / ws.git_folder(repo)).as_posix()}" if ws.is_unit(repo) else \
        f"{up}/{ws.hub_path}"
    text = REPO_POINTER.read_text(encoding="utf-8").replace("{{HUB}}", hub).replace("{{REPO}}", repo)
    if not ws.is_unit(repo):
        text = f"@{hub}/CLAUDE.md\n\n{text}"
    if not write:
        print(text)
        return
    target = ws.checkout(repo) / "CLAUDE.md"
    if target.exists():
        print(f"{target.relative_to(ws.root)} exists; left as it is. Add the hub pointer by hand if wanted:\n{text}")
        return
    target.write_text(text, encoding="utf-8")
    print(f"wrote {target.relative_to(ws.root)} (not committed)")


def set_repo(root: Path, repo: str, role, test, planned: bool = False, base=None) -> None:
    """Record a repo's one-line role, test command (the command `task.py run` uses as evidence) and base branch (the
    one its tasks start from; "" clears it)."""
    ws = find_workspace(root)
    if not ws:
        fail("not a polyrepo workspace")
    entry = next((r for r in ws.config.get("repos", []) if r["name"] == repo), None)
    if entry is None and planned:
        inside = ws.knowledge and ws.config.get("monorepo")
        path = f"{ws.knowledge.name}/{repo}" if inside else repo
        if (not re.match(r"^[A-Za-z0-9][\w.-]*$", repo) or repo.casefold() in ws.own_folders()
                or repo.casefold() == ws.hub.name.casefold() or (ws.root / path).exists()):
            fail(f"{repo} can't be a new repo here (bad name, the hub or the knowledge repo, or the folder exists).")
        entry = {"name": repo, "path": path, "role": "[TBD]", "planned": True}
        ws.config.setdefault("repos", []).append(entry)
    if entry is None:
        fail(f"unknown repo {repo}. Known: {', '.join(ws.repo_names())}. For a repo the task will create, add --planned.")
    if role is not None:
        entry["role"] = role
    if test is not None:
        entry["test"] = test
    if base:
        folder = ws.root / ws.git_folder(repo)
        if (folder / ".git").exists() and not any(git_out(folder, "rev-parse", "--verify", "-q", ref) for ref in (
                f"refs/heads/{base}", f"refs/remotes/origin/{base}")):
            fail(f"{repo} has no branch {base} here, nor origin/{base} as last fetched.")
    if base is not None:  # a monorepo's units share one worktree, so one base branch: each of them gets it
        for x in ws.config.get("repos", []):
            if x is entry or (ws.git_folder(x["name"]) == ws.git_folder(repo) and ws.git_folder(repo) != repo):
                if base:
                    x["baseBranch"] = base
                else:
                    x.pop("baseBranch", None)
    (ws.hub / CONFIG).write_text(json.dumps(ws.config, indent=2) + "\n", encoding="utf-8")
    shared = [x["name"] for x in ws.config.get("repos", []) if x is not entry and base is not None
              and ws.git_folder(x["name"]) == ws.git_folder(repo) and ws.git_folder(repo) != repo]
    print(f"{repo}: " + ", ".join(f"{k}={entry[k]!r}" for k in ("role", "test", "baseBranch") if k in entry)
          + (f"; the base branch is shared by the units of one worktree, so {', '.join(shared)} "
             f"{'has' if len(shared) == 1 else 'have'} it too" if shared else ""))


def add_extension(root: Path, src: Path, required: bool, command: str, scope: str) -> None:
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    src = src.resolve()
    if not ((src / "SKILL.md").is_file() or (src / "RULE.md").is_file()):
        sys.exit(f"polyrepo: {src} has neither SKILL.md nor RULE.md")
    if required and not command:
        sys.exit("polyrepo: a required extension needs --command: the check close runs and records.")
    name = src.name
    dest = ws.hub / "skills" / name
    current = (ws.config.get("extensions") or {}).get(name) or {}
    if current.get("required") and required and (command != current.get("command") or scope != current.get("scope", "repo")):
        sys.exit(f"polyrepo: {name} is already a required check (`{current.get('command')}`). Only the user changes "
                 "a required check: in polyrepo.json `extensions`, by hand.")
    if src != dest.resolve():
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    cfg = ws.config.setdefault("extensions", {})
    entry = cfg.setdefault(name, {})
    if required or not entry.get("required"):  # adding never makes a required check optional
        entry.update({"required": required, "command": command, "scope": scope} if required else {"required": False})
    if (dest / "RULE.md").is_file():
        add_rule(ws, name, (dest / "RULE.md").read_text(encoding="utf-8").strip())
    (ws.hub / CONFIG).write_text(json.dumps(ws.config, indent=2) + "\n", encoding="utf-8")
    link_extensions(ws.root)
    kept = cfg[name]
    what = (f"required: `{kept.get('command')}` per "
            f"{'repo in scope' if kept.get('scope', 'repo') == 'repo' else 'task, in its view .worktrees/<id>/'}"
            if kept.get("required") else "optional")
    print(f"{name}: added to {ws.hub_path}/skills/ ({what}). Commit the hub so the team gets it.")
    active = ws.active_task_id()
    if kept.get("required") and active:
        try:
            approved = json.loads((ws.task_dir(active) / APPROVAL).read_text(encoding="utf-8")).get("checks") or {}
        except (OSError, ValueError):
            approved = None
        if approved is not None and name not in approved:
            print(f"The active task {active} was approved without it: its close doesn't require it until the user "
                  "approves again (/polyrepo:approve). Tell the user.")


def add_rule(ws, name: str, text: str) -> None:
    """Put a RULE.md into hub/rules.md between markers, so the agent and the reviewer read it with the rest."""
    rules = ws.hub / "rules.md"
    body = rules.read_text(encoding="utf-8") if rules.is_file() else "# Rules\n"
    start, end = f"<!-- extension:{name} -->", f"<!-- /extension:{name} -->"
    block = f"{start}\n{text}\n{end}"
    if start in body and end in body:
        body = body[:body.index(start)] + block + body[body.index(end) + len(end):]
    else:
        body = body.rstrip() + "\n\n" + block + "\n"
    rules.write_text(body, encoding="utf-8")


def link_extensions(root: Path) -> None:
    """Link each skill in the hub's skills/ into <root>/.claude/skills/, where Claude Code loads project skills; a
    link that leads nowhere any more (the hub moved into a knowledge repo) is made again."""
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    target = ws.root / ".claude" / "skills"
    for name, ext in extensions(ws).items():
        if ext["kind"] != "skill":
            continue
        link = target / name
        if link.is_symlink() and not link.exists():
            link.unlink()
        if link.is_symlink() or link.exists():
            continue
        target.mkdir(parents=True, exist_ok=True)
        link.symlink_to(Path("..") / ".." / ws.hub_path / "skills" / name)


def list_extensions(root: Path, step: str) -> None:
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    found = {n: e for n, e in extensions(ws).items() if not step or e["step"] == step}
    if not found:
        print(f"no extensions{' for ' + step if step else ''} in {ws.hub_path}/skills/")
        return
    for name, e in found.items():
        how = (f"required, `{e['command']}` per {e['scope']}" if e["required"] else "optional")
        what = f"skill for /polyrepo:{e['step']}" if e["step"] else ("rule in rules.md" if e["kind"] == "rule"
                                                                     else "skill")
        unlinked = e["kind"] == "skill" and not (ws.root / ".claude" / "skills" / name).exists()
        print(f"- {name}: {what}; {how}" + ("; not loaded this session: the agent runs `workspace.py link-extensions`, then the "
                                           "user starts a new session" if unlinked else ""))


def stale(root: Path) -> None:
    """Repos whose service page is missing or was written at another HEAD than the repo's current one."""
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    out, skipped, uncloned = [], [], 0
    for r in ws.repos:
        if r.get("planned"):
            continue  # not created yet
        if not ws.checkout(r["name"]).is_dir():
            uncloned += 1  # doctor names them
            continue
        if subprocess.run(["git", "-C", str(ws.root / ws.git_folder(r["name"])), "rev-parse", "--git-dir"],
                          capture_output=True).returncode:
            skipped.append(f"{r['name']} (git can't read it)")
            continue
        page = ws.hub / "services" / f"{r['name']}.md"
        fm, _ = read_front_matter(page)
        head = head_of(ws, r["name"])  # empty for a repo without commits; a unit's last commit, not the hub's
        if not page.is_file():
            out.append(f"{r['name']}: no service page yet")
        elif fm.get("status") == "planned":
            out.append(f"{r['name']}: planned page; the repo exists now, analyse it")
        elif head and not fm.get("analyzed_commit"):
            out.append(f"{r['name']}: the page names no analyzed_commit, so its age is unknown")
        elif head and not head.startswith(fm["analyzed_commit"]):
            out.append(f"{r['name']}: HEAD moved since the page was written")
    print("\n".join(out) + "\n-> /polyrepo:refresh " + " ".join(o.split(":")[0] for o in out) if out
          else "service pages: all current")
    if uncloned:
        skipped.append(f"{uncloned} registered but not cloned here (workspace.py doctor names them)")
    if skipped:
        print(f"Not checked: {', '.join(skipped)}.")


DEFAULT_OWNER_RULES = ("*", "**", "/**", "**/*")  # every file in the repo; `/*` is the root's files only


def codeowners(repo: Path):
    """A repo's default owners, as its CODEOWNERS names them for every file (GitHub reads .github/, the root, docs/);
    "" with no such rule, None with no CODEOWNERS."""
    for rel in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"):
        f = repo / rel
        if f.is_file():
            owners = ""
            for line in f.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                parts = line.split("#", 1)[0].split()
                if parts and parts[0] in DEFAULT_OWNER_RULES:
                    owners = " ".join(parts[1:])  # the last matching rule wins
            return owners
    return None


def tbd(root: Path) -> None:
    """Every open [TBD] in the hub's service pages and system files, by line and by repo, with the repo's default
    owners: whom to ask when the code doesn't say. Text inside HTML comments (the templates' hints) isn't one, nor is a
    system file init hasn't written yet (still the template)."""
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    groups = {}
    for f in [*sorted((ws.hub / "services").glob("*.md")), *sorted((ws.hub / "system").glob("*.md"))]:
        raw = f.read_text(encoding="utf-8", errors="replace")
        system = f.parent.name == "system"
        if system and (HUB_TEMPLATES / "system" / f.name).is_file() and raw == template_text(ws, f"system/{f.name}"):
            continue
        text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), raw, flags=re.S)
        key = ("system", "") if system else ("repo", f.stem)  # a repo named `system` keeps its owners
        for n, line in enumerate(text.splitlines(), 1):
            if "[TBD" in line:  # `[TBD]` or `[TBD: what is unknown]`
                groups.setdefault(key, []).append(f"  {f.relative_to(ws.hub)}:{n}  {line.strip()}")
    if not groups:
        print("no open [TBD]s")
        return
    for (kind, key), rows in groups.items():
        if kind == "system":
            key, who = "system files", "ask the user who can answer"
        elif key not in ws.repo_names() or not ws.checkout(key).is_dir():
            who = "not cloned here: ask the user who owns it"
        else:
            owners = codeowners(ws.checkout(key))
            who = (f"owners per CODEOWNERS: {owners}" if owners else "no CODEOWNERS: ask the user who owns it"
                   if owners is None else "no default (*) owner in CODEOWNERS: ask the user who owns it")
        print(f"{key} ({len(rows)} open; {who})")
        print("\n".join(rows))
    print("-> /polyrepo:refresh questions drafts a question per owner, for the user to send")


def source_lines(repo: Path) -> int:
    """Lines in the repo's tracked text files: what an analyst may read. Lockfiles and binaries don't count."""
    files = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True).stdout.split(b"\0")
    total = 0
    for name in files:
        f = repo / name.decode("utf-8", "replace")
        if not name or f.name in SKIP or not f.is_file() or f.stat().st_size > 1_000_000:
            continue
        data = f.read_bytes()
        if b"\0" not in data[:4096]:
            total += data.count(b"\n")
    return total


def knowledge_clones(root: Path) -> list:
    """Folders here that are the team's knowledge repo, cloned without this machine's marker: hub/polyrepo.json and no
    .polyrepo.json beside it."""
    return [d.name for d in sorted(root.iterdir()) if not d.name.startswith(".") and readable(
        lambda d: not d.is_symlink() and (d / "hub" / CONFIG).is_file() and not os.path.lexists(str(d / MARKER)), d)]


def estimate(root: Path) -> None:
    """Expected time of /polyrepo:init, scaled from measured rates by source size, or one line on why init stops here,
    and the setup it proposes from what the folder holds. It counts the repos as scaffold registers them (a monorepo's
    folders as its units), so a planned repo isn't one yet and a dot folder never is."""
    root = root.resolve()
    ws = find_workspace(root)
    try:
        home = Path.home().resolve()
    except (RuntimeError, KeyError, OSError):
        home = None
    if ws and ws.root != root:
        print(f"This folder is inside the polyrepo workspace {ws.root}: run /polyrepo:init there.")
        return
    if not ws:
        if root == home:
            print("This is your home folder: run /polyrepo:init in the folder that holds your repos, or in a new empty "
                  "folder to start a new system.")
            return
        if is_repo(root):
            print("This folder is itself a git repo: run /polyrepo:init from the folder that holds it (for a monorepo, "
                  "the folder above it, where it becomes the knowledge repo).")
            return
        clones = knowledge_clones(root)
        if clones:
            print(f"The team's knowledge repo {clones[0]}/ is here, without this machine's marker: a teammate's first run. "
                  f"Set this folder up with `scaffold . --repo {clones[0]}`, which keeps its files, then go on as a re-run.")
            return
    if ws:
        print(f"Already a polyrepo workspace, with its hub in {ws.hub_path}/: a re-run.")
    # a git repo with the knowledge repo's default name becomes it, if the user keeps that name: not a service repo
    adopt = not ws and is_repo(root / "polyrepo") and not (root / "polyrepo").is_symlink()
    repos = repo_dirs(ws.root if ws else root, ws.own_folders() if ws else (("polyrepo",) if adopt else ()))
    if adopt:
        print("polyrepo/ is a git repo already: with the knowledge repo's default name, it becomes the knowledge repo "
              "and keeps its files.")
    units = [ws.checkout(u) for u in ws.units() if ws.checkout(u).is_dir()] + unit_dirs(ws) if ws else []
    if adopt and not repos:  # alone, it may be a monorepo: its folders would be its units
        units = [d for d in sorted((root / "polyrepo").iterdir()) if d.is_dir() and not d.name.startswith(".")
                 and d.name != "hub" and not ignored_dir(root / "polyrepo", d.name)]
    kloc = sum(source_lines(r) for r in repos + units) / 1000
    count = len(repos) + len(units)
    print(f"{len(repos)} repo{'' if len(repos) == 1 else 's'}" + (f" and {len(units)} unit{'' if len(units) == 1 else 's'} in "
          f"the knowledge repo" if units else "") + f", {kloc:,.1f}k lines of source")
    uncloned = [r["name"] for r in (ws.repos if ws else []) if not r.get("planned") and not ws.checkout(r["name"]).is_dir()]
    if uncloned:
        print(f"Registered but not cloned here: {', '.join(uncloned)}. Clone them next to the others first; init maps "
              "only the repos on this machine.")
    if adopt and not repos:
        print(f"Setup: 1 if polyrepo/ is a monorepo (each of its {len(units)} folders a unit init analyses), else 2 (a "
              "new system, whose first task plans its repos). Ask the user which.")
    elif not ws and len(repos) == 1 and not adopt:
        folders = [d.name for d in sorted(repos[0].iterdir()) if d.is_dir() and not d.name.startswith(".")]
        print(f"Setup: one repo here, {repos[0].name}/, with {len(folders)} folder{'' if len(folders) == 1 else 's'}: "
              f"1 if it is a monorepo (it becomes the knowledge repo, each folder a unit init analyses), else 3 (a "
              "knowledge repo goes next to it). Ask the user which.")
    elif not ws and repos:
        print("Setup: 3, existing repos side by side; the knowledge repo " + ("is polyrepo/, next to them." if adopt else
                                                                             "goes next to them."))
    if not repos and not units:
        inside = next((p for p in root.parents if p != home and is_repo(p)), None)  # a dotfiles repo in ~ doesn't count
        if uncloned:
            return
        if ws:
            print("No repos yet: a new system, whose first /polyrepo:task plans them. A re-run only fills the hub's gaps.")
        elif inside:
            print(f"This folder is inside the git repo {inside}: start a new system in an empty folder outside it.")
        elif any(not p.name.startswith(".") for p in root.iterdir()):
            print("No git repos here, and the folder isn't empty: run /polyrepo:init in the folder that holds your "
                  "repos, or in an empty folder to start a new system.")
        else:
            print("No repos here: a new system. Setup 1 (its code inside the knowledge repo, a monorepo) or 2 (its "
                  "repos side by side): ask the user which. init sets up an empty hub, and the first /polyrepo:task "
                  "plans its repos.")
        return
    rates = INIT_RATES
    n = count
    batches = -(-n // 6)  # the estimate assumes six analysts at a time, as measured
    mins = [batches * m for m in rates["minutes_per_batch_of_6"]]
    lo, hi = lambda x: int(math.floor(x)), lambda x: int(math.ceil(x))
    print(f"/polyrepo:init estimate: {lo(mins[0])}–{hi(mins[1])} minutes with one analyst subagent per "
          f"{'repo or unit' if repos and units else 'unit' if units else 'repo'} "
          f"({rates['measured']}, six analysts at a time; your numbers will differ)")
    ratio = (kloc * 1000 / max(n, 1)) / rates["demo_lines_per_repo"]
    if ratio > 3:
        print(f"Your repos average {ratio:,.0f}x the demo's size; analysts read entry points and manifests, "
              "not every line, but expect the upper end or above.")


def doctor(root: Path, update: bool, merged=None) -> None:
    """Problems first, one line each; exit 1 if there are any. Notes don't fail it."""
    problems, notes = [], []
    if merged:
        mark_merged(root, merged)
    if sys.version_info < (3, 8):
        problems.append(f"Python {sys.version.split()[0]}: the scripts need 3.8 or later")
    git = subprocess.run(["git", "--version"], capture_output=True, text=True) if shutil.which("git") else None
    if not git or git.returncode:
        problems.append("git not found: the gate and close compare checkouts with git")
    try:
        ws = find_workspace(root)
    except WorkspaceError as e:
        print(f"polyrepo doctor: {e}")
        sys.exit(1)
    if not ws:
        print("polyrepo doctor: no polyrepo workspace here or above. Run /polyrepo:init in the folder that holds your "
              "repos.")
        sys.exit(1)
    try:
        json.loads((ws.hub / CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"polyrepo doctor: {ws.hub_path}/{CONFIG} can't be read: {e}")
        sys.exit(1)
    kr = ws.knowledge
    if kr and (kr / ".git").exists() and not marker_ignored(kr):
        problems.append(f"{kr.name}/{MARKER} is this checkout's own state, but {kr.name}/'s git doesn't ignore it, so a "
                        f"commit would share it: `workspace.py scaffold .` adds `/{MARKER}` to {kr.name}/.gitignore (if it "
                        f"is committed already, the user also runs `git -C {kr.name} rm --cached {MARKER}`)")
    for r in ws.repos:
        name, folder = r.get("name", "?"), ws.checkout(r.get("name", ""))
        if r.get("planned"):
            notes.append(f"{name}: planned, created by a task")
        elif not folder.exists():
            notes.append(f"{name}: registered but not cloned here; clone it next to the others to work on it")
        elif not (ws.root / ws.git_folder(name) / ".git").exists():
            problems.append(f"{name}: no git repo at {ws.git_folder(name)}; restore its .git, or remove it "
                            f"from {ws.hub_path}/{CONFIG} if the system no longer has it")
        elif not r.get("test"):
            notes.append(f"{name}: no test command yet; approval asks for one (workspace.py set-repo {name} --test ...)")
        if r.get("baseBranch") and folder.exists() and not any(
                git_out(ws.root / ws.git_folder(name), "rev-parse", "--verify", "-q", ref)
                for ref in (f"refs/heads/{r['baseBranch']}", f"refs/remotes/origin/{r['baseBranch']}")):
            notes.append(f"{name}: its base branch {r['baseBranch']} isn't here; fetch it, or record another "
                         f"(workspace.py set-repo {name} --base-branch <branch>)")
    for peer in ws.config.get("peers") or []:
        if not (ws.hub / peer / CONFIG).is_file():
            problems.append(f"peer hub {peer}: no {CONFIG} there (the path is relative to {ws.hub_path}/)")
    found = extensions(ws)
    for n, e in (ws.config.get("extensions") or {}).items():
        if isinstance(e, dict) and e.get("required") and n not in found:
            problems.append(f"required extension {n}: missing from {ws.hub_path}/skills/; approval refuses until it's back")
    newer, t = template_state(ws)
    plugin = f"the plugin's templates are in {HUB_TEMPLATES}"
    if update and not newer:
        merged = []
        for rel in t["merge"]:
            text, conflicts = merge_template(ws, rel, hub_text(ws, rel) or "",
                                             template_base(ws, rel, ws.config["templates"]["files"].get(rel)) or "")
            if text is None:
                (t["review"] if rel in TEAM_OWNED else t["edited"]).append(rel)
            elif conflicts:
                problems.append(f"{rel}: your team's edits and the plugin's change overlap in {conflicts} "
                                f"place{'s' if conflicts > 1 else ''}, so nothing was written. Resolve the merge "
                                "printed below: keep your team's text and the plugin's change where both fit, ask the "
                                f"user where they contradict, write the result to {ws.hub_path}/{rel}, then "
                                f"`workspace.py doctor --merged {rel}`\n--- {rel}, merged ---\n{text.rstrip()}\n"
                                f"--- end of {rel} ---")
            else:
                try:  # in the line endings the team's copy has; a failed write leaves it as it was
                    crlf = b"\r\n" in (ws.hub / rel).read_bytes()
                    write_text(ws.hub / rel, text, newline="\r\n" if crlf else "\n")
                    merged.append(rel)
                except OSError as e:
                    problems.append(f"{rel}: not merged, the hub's copy is as it was ({e})")
        if merged:
            cfg_file = ws.hub / CONFIG
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            cfg["templates"] = template_record(ws, merged, cfg["templates"])
            cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            ws.config = cfg
            notes.append(f"merged plugin {plugin_version()}'s changes into {', '.join(merged)}, keeping your team's "
                         "edits; check the hub's diff and commit it")
        t["merge"] = []
    if newer and (t["update"] or t["merge"]):
        problems.append(f"the hub's templates are from plugin {ws.config['templates'].get('version')}, newer than "
                        f"this one ({plugin_version()}): update the plugin, not the hub")
    elif t["update"] and update:
        for rel in list(t["update"]):
            try:
                (ws.hub / rel).parent.mkdir(parents=True, exist_ok=True)
                (ws.hub / rel).write_text(template_text(ws, rel), encoding="utf-8")
            except OSError as e:
                problems.append(f"{rel}: not updated ({e})")
                t["update"].remove(rel)
        if t["update"]:
            cfg_file = ws.hub / CONFIG
            cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
            cfg["templates"] = template_record(ws, t["update"], cfg.get("templates") if isinstance(
                cfg.get("templates"), dict) else None)
            cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            notes.append(f"updated to plugin {plugin_version()}: {', '.join(t['update'])}; commit the hub")
    elif t["update"] or t["merge"]:
        problems.append(f"hub templates from an older plugin version: {', '.join(t['update'] + t['merge'])}. "
                        "workspace.py doctor --update-templates writes this version's, merged into those your team "
                        "edited")
    if t["edited"] and not newer:
        notes.append(f"{', '.join(t['edited'])}: the plugin changed {'it' if len(t['edited']) == 1 else 'them'} "
                     f"and so did your team, so merge by hand ({plugin}), then "
                     f"`workspace.py doctor --merged {' '.join(t['edited'])}`")
    if t["review"] and not newer:
        notes.append(f"{' and '.join(t['review'])}: the plugin's template changed since init and your team edited yours, so it stays as it is; "
                     f"compare by hand if you like ({plugin}); `workspace.py doctor --merged <file>` once done")
    for line in problems:
        print(f"problem: {line}")
    for line in notes:
        print(f"note: {line}")
    if not problems:
        print(f"polyrepo doctor: {ws.config.get('name') or ws.root.name} is set up ({ws.counted()}, "
              f"hub {ws.hub_path}/).")
    sys.exit(1 if problems else 0)


def mark_merged(root: Path, rels) -> None:
    """Record this plugin version's template as seen for files a person merged by hand."""
    ws = find_workspace(root)
    if not ws:
        sys.exit("polyrepo: not a polyrepo workspace")
    rels = [r[len(prefix) + 1:] if r.startswith(prefix + "/") else r for r in rels
            for prefix in [next((p for p in (ws.hub_path, ws.hub.name) if r.startswith(p + "/")), ws.hub.name)]]
    known = template_files(owned_only=False)
    bad = [r for r in rels if r not in known]
    if bad:
        sys.exit(f"polyrepo: not a hub template: {', '.join(bad)}. Templates: {', '.join(known)}")
    newer, state = template_state(ws)
    if newer:
        sys.exit("polyrepo: the hub's templates come from a newer plugin version; update the plugin first.")
    marked = [r for r in rels if CONFLICT_MARK.search(hub_text(ws, r) or "")]
    if marked:
        sys.exit(f"polyrepo: {', '.join(marked)} still has conflict markers from the merge; resolve each one first.")
    untouched = [r for r in rels if r in state["update"]]
    if untouched:
        sys.exit(f"polyrepo: {', '.join(untouched)} is still as an older plugin wrote it: nothing to merge. "
                 "workspace.py doctor --update-templates writes this version's.")
    cfg_file = ws.hub / CONFIG
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    old = cfg.get("templates") if isinstance(cfg.get("templates"), dict) else None
    cfg["templates"] = template_record(ws, rels, old)
    cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    ws.config = cfg
    print(f"merged by hand, recorded for plugin {plugin_version()}: {', '.join(rels)}; commit the hub")


def main() -> None:
    p = argparse.ArgumentParser(prog="workspace.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scaffold"); s.add_argument("root"); s.add_argument("--name", default="")
    s.add_argument("--repo", default="", help="the knowledge repo's folder (default polyrepo)")
    s.add_argument("--monorepo", action="store_true", help="setup 1: the code is inside the knowledge repo")
    s.add_argument("--agents-md", action="store_true", help="also an AGENTS.md at the root, for other AI tools")
    d = sub.add_parser("discover"); d.add_argument("root", nargs="?", default=".")
    r = sub.add_parser("repo-pointer"); r.add_argument("root"); r.add_argument("repo")
    r.add_argument("--write", action="store_true")
    sr = sub.add_parser("set-repo"); sr.add_argument("repo"); sr.add_argument("--root", default=".")
    sr.add_argument("--role"); sr.add_argument("--test"); sr.add_argument("--planned", action="store_true")
    sr.add_argument("--base-branch", help="the branch its tasks start from (\"\" clears it)")
    ae = sub.add_parser("add-extension"); ae.add_argument("folder"); ae.add_argument("--root", default=".")
    ae.add_argument("--required", action="store_true"); ae.add_argument("--command", default="")
    ae.add_argument("--scope", choices=["repo", "workspace"], default="repo")
    rf = sub.add_parser("reference"); rf.add_argument("skill")
    le = sub.add_parser("extensions"); le.add_argument("--root", default="."); le.add_argument("--step", default="")
    lk = sub.add_parser("link-extensions"); lk.add_argument("root", nargs="?", default=".")
    st = sub.add_parser("stale"); st.add_argument("root", nargs="?", default=".")
    tb = sub.add_parser("tbd"); tb.add_argument("root", nargs="?", default=".")
    e = sub.add_parser("estimate"); e.add_argument("root", nargs="?", default=".")
    dr = sub.add_parser("doctor"); dr.add_argument("root", nargs="?", default=".")
    dr.add_argument("--update-templates", action="store_true"); dr.add_argument("--merged", nargs="+", metavar="FILE")
    args = p.parse_args()
    if args.cmd == "doctor":
        doctor(Path(args.root), args.update_templates, args.merged)
    elif args.cmd == "estimate":
        estimate(Path(args.root))
    elif args.cmd == "stale":
        stale(Path(args.root))
    elif args.cmd == "tbd":
        tbd(Path(args.root))
    elif args.cmd == "set-repo":
        set_repo(Path(args.root), args.repo, args.role, args.test, args.planned, args.base_branch)
    elif args.cmd == "add-extension":
        add_extension(Path(args.root), Path(args.folder), args.required, args.command, args.scope)
    elif args.cmd == "reference":
        ref = Path(__file__).resolve().parent.parent / "skills" / args.skill / "reference.md"
        if not re.match(r"^[a-z-]+$", args.skill) or not ref.is_file():
            sys.exit(f"polyrepo: no reference for skill {args.skill}")
        print(ref.read_text(encoding="utf-8"))
    elif args.cmd == "extensions":
        list_extensions(Path(args.root), args.step)
    elif args.cmd == "link-extensions":
        link_extensions(Path(args.root))
    elif args.cmd == "scaffold":
        scaffold(Path(args.root), args.name, args.repo, args.monorepo, args.agents_md)
    elif args.cmd == "discover":
        discover(Path(args.root))
    else:
        repo_pointer(Path(args.root), args.repo, args.write)


if __name__ == "__main__":
    try:
        main()
    except WorkspaceError as e:
        sys.exit(f"polyrepo: {e}")
