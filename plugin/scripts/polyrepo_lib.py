"""Shared helpers for polyrepo scripts and hooks.

Standard library only, Python 3.8+. Every function is side-effect free unless
its name says otherwise, so hooks stay fast and predictable.

Layout of a polyrepo workspace (what `workspace.py scaffold` sets up):

    <root>/                     # the workspace: the folder init runs in, with every repo side by side
      polyrepo/                 # the knowledge repo, a git repo the team shares (its name is asked at init)
        .polyrepo.json          # marks the workspace; this checkout's own state, git-ignored by .gitignore:
                                #   {"version": 1, "root": "..", "hub": "hub", "name": "<system>", "active": "<id>", ...}
        .gitignore              # /.polyrepo.json
        CLAUDE.md  AGENTS.md    # load hub/CLAUDE.md; point other AI tools at hub/AGENTS.md
        hub/
          polyrepo.json         # the team's config: repos (role, test command), gates, peers, extensions
          tasks/<id>/intent.md, spec.md, plan.md   # what the user approves, as one package
          tasks/<id>/verify.md    # criteria with evidence, test runs, review
          tasks/<id>/approval.json  # written only by the user's /polyrepo:approve
          tasks/<id>/evidence.json  # written only by `task.py run` and `task.py check`
          tasks/<id>/review.json    # written only by the reviewer's SubagentStop hook or the user's /polyrepo:override-review
          tasks/<id>/plans/plan-NN-<context>.md  # each approved version once a plan is revised
          skills/<name>/        # the team's extensions: SKILL.md (a step) or RULE.md (a rule)
        points-api/ ...         # a monorepo's code, each folder a unit of scope (`path`: polyrepo/points-api)
      AGENTS.md                 # optional: points other AI tools started here at polyrepo/hub/AGENTS.md
      .claude/skills/<name>     # links to polyrepo/hub/skills/<name>, so Claude Code loads them
      .worktrees/<id>/          # the task's view of the workspace: each scoped repo as a git worktree on
                                # branch polyrepo/<id> (a monorepo's units share one); other repos linked, loose files copied
      service-a/  service-b/ ...

find_workspace walks up from a path: a folder is the workspace when a folder just below it holds a marker that names
it as the root (the knowledge repo's, `root` "..").
"""

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MARKER = ".polyrepo.json"
MAX_ROUNDS = 3  # gates.maxRounds when the hub's polyrepo.json doesn't set it
MARKER_VERSION = 1  # the marker's format; a marker without `version` is version 1
CONFIG = "polyrepo.json"
WORKTREES = ".worktrees"
TEMPLATE_MARKER = "<!-- polyrepo:template -->"
# The knowledge repo's own files beside the hub: never code, whatever the setup.
KNOWLEDGE_FILES = (MARKER, "CLAUDE.md", "AGENTS.md", ".gitignore")
SCAN_LIMIT = 5000  # entries read per folder when looking for a knowledge repo just below it


class WorkspaceError(ValueError):
    """Markers that can't say which workspace this is: two claim one folder, one names a root it can't have, or one
    can't be read. Scripts print it as a message; the gate blocks on it inside a workspace."""


class Workspace:
    def __init__(self, root: Path, hub: Path, config: Dict, marker_dir: Path):
        self.root = root
        self.hub = hub
        self.config = config
        self.marker_dir = marker_dir  # where .polyrepo.json is: the knowledge repo
        for x in config.get("repos", []) if isinstance(config.get("repos"), list) else []:
            if isinstance(x, dict) and "base" in x:  # 0.3.0 as first published named it `base`: read, then saved, as
                x.setdefault("baseBranch", x.pop("base"))  # baseBranch

    # ---- layout ----------------------------------------------------------
    @property
    def knowledge(self) -> Path:
        """The knowledge repo: the folder with the marker and the hub."""
        return self.marker_dir

    @property
    def hub_path(self) -> str:
        """The hub as a path from the workspace root, for messages: `polyrepo/hub`."""
        try:
            return self.hub.relative_to(self.root).as_posix()
        except ValueError:
            return self.hub.name

    def own_folders(self) -> Tuple[str, ...]:
        """Folders at the root that are polyrepo's, never a service repo (casefolded): the knowledge repo and the task
        views."""
        return (self.knowledge.name.casefold(), WORKTREES)

    # ---- repos -----------------------------------------------------------
    @property
    def repos(self) -> List[Dict]:
        repos = self.config.get("repos", [])
        return [r for r in repos if isinstance(r, dict) and isinstance(r.get("name"), str)] if isinstance(repos, list) else []

    def repo_names(self) -> List[str]:
        return [r["name"] for r in self.repos]

    def repo(self, name: str) -> Dict:
        return next((r for r in self.repos if r["name"] == name), {"name": name})

    def repo_parts(self, name: str) -> Tuple[str, ...]:
        return Path(str(self.repo(name).get("path") or name)).parts

    def git_folder(self, name: str) -> str:
        """The folder at the root whose git holds the repo: itself, or for a unit the knowledge repo."""
        parts = self.repo_parts(name)
        return parts[0] if parts else name

    def is_unit(self, name: str) -> bool:
        """A unit of scope inside another repo's git (a monorepo's service folder in the knowledge repo)."""
        return len(self.repo_parts(name)) > 1

    def counted(self) -> str:
        """The repos and a monorepo's units, counted apart: "6 repos", "2 units", "1 repo and 2 units"."""
        units = len(self.units())
        repos = len(self.repos) - units
        word = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
        return " and ".join(([word(repos, "repo")] if repos or not units else []) + ([word(units, "unit")] if units else []))

    def units(self) -> List[str]:
        """The knowledge repo's units: the code inside it, each folder registered as a repo of its own."""
        kr = self.knowledge
        return [r for r in self.repo_names() if kr and self.is_unit(r) and self.git_folder(r) == kr.name]

    def state_key(self, name: str) -> str:
        """The repo's entry in checkout_states: its own, or for a unit its git folder's."""
        return self.git_folder(name) if self.is_unit(name) else name

    def contains(self, path: Path) -> bool:
        return inside(path, self.root)

    def relative(self, path: Path) -> Optional[Tuple[str, ...]]:
        """`path` as parts below the root: resolved, or as written when a link leads out of the root
        (a linked .worktrees is still the workspace's). None outside the workspace."""
        try:
            return path.resolve().relative_to(self.root.resolve()).parts
        except ValueError:
            pass
        root, parts = os.path.realpath(str(self.root)), Path(os.path.abspath(str(path))).parts
        for i in range(1, len(parts)):
            if os.path.realpath(os.path.join(*parts[:i])) == root:
                return tuple(parts[i:])
        return None

    def in_views(self, path: Path) -> bool:
        """Inside .worktrees/, in any letter case (macOS ignores it)."""
        rel = self.relative(path)
        return bool(rel) and rel[0].casefold() == WORKTREES

    def where(self, path: Path) -> Tuple[Tuple[str, ...], str]:
        """(parts below the checkouts' folder, task): `path` below the root, or below the task's view when it is in
        .worktrees/<task>/. ((), "") outside the workspace or in .worktrees/ itself."""
        parts = self.relative(path)
        if not parts:
            return (), ""
        if parts[0].casefold() == WORKTREES:
            if len(parts) < 3 or not valid_task_id(parts[1].casefold()):
                return (), ""
            return tuple(parts[2:]), parts[1].casefold()
        return tuple(parts), ""

    def locate(self, path: Path) -> Tuple[Optional[str], str]:
        """(repo, task): the workspace repo that contains `path`, and the task whose worktree it is in
        ("" for the repo's own checkout). (None, "") outside any repo; a unit inside the knowledge repo is a repo."""
        parts, task = self.where(path)
        if not parts:
            return None, ""
        base = self.view_dir(task) if task else self.root
        folded = tuple(p.casefold() for p in parts)  # BOOKING-API on macOS too
        best = max(((len(rp), r["name"]) for r in self.repos for rp in [tuple(p.casefold() for p in self.repo_parts(
            r["name"]))] if rp and folded[:len(rp)] == rp), default=None)  # the longest: a unit before its repo
        if best:
            return best[1], task
        first = parts[0]
        # Registered repos, and any git repo cloned next to them since (unregistered is not ungated).
        if first in self.repo_names() or (first.casefold() not in self.own_folders() and (base / first / ".git").exists()):
            return first, task
        return None, ""

    def in_knowledge(self, path: Path) -> Tuple[Optional[str], str]:
        """(what, task) for a path in the knowledge repo, its main checkout ("") or a task's worktree of it: "hub", "own"
        (its files beside the hub), "unit" (a unit's code) or "loose" (any other file of it). (None, "") elsewhere."""
        kr = self.knowledge
        parts, task = self.where(path)
        if not kr or not parts or parts[0].casefold() != kr.name.casefold():
            return None, ""
        rest = [p.casefold() for p in parts[1:]]
        if not rest:
            return "own", task
        if rest[0] == self.hub.name.casefold():
            return "hub", task
        repo = self.locate(path)[0]
        if repo and self.is_unit(repo):
            return "unit", task
        if len(rest) == 1 and rest[0] in {f.casefold() for f in KNOWLEDGE_FILES}:
            return "own", task
        return "loose", task

    def checkout(self, repo: str) -> Path:
        """The repo's own checkout, next to the hub (a unit's folder in the knowledge repo)."""
        return self.root / Path(*self.repo_parts(repo))

    def view_dir(self, task_id: str) -> Path:
        """The task's view of the workspace, where it builds."""
        return self.root / WORKTREES / task_id

    def worktree(self, task_id: str, repo: str) -> Path:
        return self.view_dir(task_id) / Path(*self.repo_parts(repo))

    def code_dir(self, repo: str, task_id: Optional[str]) -> Path:
        """Where the task's code of `repo` is: its worktree once made (for a unit, its folder in the knowledge repo's
        worktree), else the checkout (a new repo)."""
        if task_id:
            top = self.view_dir(task_id) / self.git_folder(repo)
            if (top / ".git").is_file() and not top.is_symlink():
                return self.worktree(task_id, repo)
        return self.checkout(repo)

    def git_top(self, repo: str, task_id: Optional[str]) -> Path:
        """The git checkout that holds code_dir: the repo's own folder, or for a unit the knowledge repo's."""
        folder = self.code_dir(repo, task_id)
        return folder.parents[len(self.repo_parts(repo)) - 2] if self.is_unit(repo) else folder

    def builds_in_worktree(self, repo: str, task_id: Optional[str] = None) -> bool:
        """Every repo with a commit builds in a worktree; a planned repo the task creates (or one without a commit) has
        nothing to branch from and is built in place. A unit, planned or not, builds in the knowledge repo's worktree
        once that repo has a commit. For an approved task, as decided at its first approval, so a first commit made in
        place doesn't move it."""
        if task_id and valid_task_id(task_id):
            try:
                decided = json.loads((self.task_dir(task_id) / APPROVAL).read_text(encoding="utf-8")).get("worktrees")
            except (OSError, ValueError):
                decided = None
            if isinstance(decided, list):
                return repo in decided
        if self.repo(repo).get("planned") and not self.is_unit(repo):
            return False
        folder = self.root / self.git_folder(repo)
        return is_git_repo(folder) and subprocess.run(
            ["git", "-C", str(folder), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True).returncode == 0

    def in_hub(self, path: Path) -> bool:
        """In the hub, in any letter case where the file system ignores it: `polyrepo/HUB/tasks/...` on macOS is the
        hub's folder."""
        return inside(path, self.hub)

    # ---- gates -----------------------------------------------------------
    @property
    def enforce_plan(self) -> bool:
        return bool(self.config.get("gates", {}).get("enforcePlan", True))

    @property
    def max_rounds(self) -> int:
        """How many times in a row a repo's tests, a required check or the review may fail in one approval round
        before the agent stops and asks the user (`gates.maxRounds`, default 3; 0: no limit)."""
        gates = self.config.get("gates")
        value = gates.get("maxRounds", MAX_ROUNDS) if isinstance(gates, dict) else MAX_ROUNDS
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else MAX_ROUNDS

    # ---- tasks -----------------------------------------------------------
    @property
    def tasks_dir(self) -> Path:
        return self.hub / "tasks"

    def active_task_id(self) -> Optional[str]:
        value = read_marker(self.marker_dir).get("active")
        return value if isinstance(value, str) and valid_task_id(value) else None  # never a path out of the hub

    def set_active(self, task_id: str) -> None:
        """Record the active task in the marker (side effect: writes .polyrepo.json). "" clears it."""
        self.update_marker(active=task_id or None)

    def update_marker(self, **fields) -> None:
        """Set fields of this workspace's own state (side effect: writes .polyrepo.json); None removes one."""
        state = read_marker(self.marker_dir)
        head = {"version": state.pop("version", MARKER_VERSION), "root": "..", "hub": self.hub.name}
        for key in ("root", "hub", "name"):
            state.pop(key, None)
        name = self.config.get("name")
        if isinstance(name, str) and name:
            head["name"] = name  # the system's name, as the hub's polyrepo.json gives it now
        state = {**head, **state}
        for key, value in fields.items():
            if value is None:
                state.pop(key, None)
            else:
                state[key] = value
        write_marker(self.marker_dir, state)

    def task_state(self, key: str, task_id: str) -> dict:
        """This checkout's own record for a task, kept in the marker: `baseline`, `released` or `starts`."""
        value = (read_marker(self.marker_dir).get(key) or {})
        value = value.get(task_id) if isinstance(value, dict) else None
        return value if isinstance(value, dict) else {}

    def has_task_state(self, key: str, task_id: str) -> bool:
        """Whether this checkout keeps that record for the task at all (an empty one counts)."""
        value = read_marker(self.marker_dir).get(key)
        return isinstance(value, dict) and isinstance(value.get(task_id), dict)

    def set_task_state(self, key: str, task_id: str, value: Optional[dict]) -> None:
        records = read_marker(self.marker_dir).get(key)
        records = records if isinstance(records, dict) else {}
        if value is None:
            records.pop(task_id, None)
        else:
            records[task_id] = value
        self.update_marker(**{key: records or None})

    def task_dir(self, task_id: str) -> Path:
        if not valid_task_id(task_id):
            raise ValueError(f"not a task id: {task_id!r}")
        return self.tasks_dir / task_id


_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def own_repo(path: Path) -> bool:
    """A repo of its own, as init counts and registers repos: a real folder (not a link, whose files resolve outside
    the workspace) with its own .git folder (not a worktree's or a submodule's .git file)."""
    return not path.is_symlink() and path.is_dir() and (path / ".git").is_dir()


def valid_task_id(value: str) -> bool:
    """A task id is one folder name under hub/tasks: no slashes, no `..`."""
    return bool(value) and bool(_TASK_ID.match(value)) and ".." not in value


def read_marker(folder: Path) -> dict:
    """<folder>/.polyrepo.json as a dict; {} when it is missing or doesn't parse."""
    try:
        state = json.loads((folder / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def write_marker(folder: Path, state: dict) -> None:
    """Write <folder>/.polyrepo.json whole (side effect), so a hook reading it never sees half of it."""
    write_json(folder / MARKER, state)


def write_text(path: Path, text: str, newline: Optional[str] = None) -> None:
    """Write a file whole (side effect): a temporary file beside it, then a rename, so a kill mid-write or a full disk
    leaves the old file, never half of the new one."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(str(tmp), "w", encoding="utf-8", newline=newline) as f:
            f.write(text)
        os.replace(str(tmp), str(path))
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2) + "\n")


def _folded(path) -> str:
    """A path with links resolved, as the file system compares names: in any letter case and Unicode form on macOS
    and Windows."""
    real = os.path.realpath(str(path))
    return unicodedata.normalize("NFC", real).casefold() if sys.platform in ("darwin", "win32") else real


def inside(path, folder) -> bool:
    """`path` is `folder` or below it, links resolved, compared as the file system compares names (see _folded)."""
    p, f = _folded(path), _folded(folder)
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


def same_folder(a, b) -> bool:
    """Two paths to one folder, links resolved; in any letter case where the file system ignores it (macOS, Windows)."""
    return _folded(a) == _folded(b)


def _marker_state(file: Path) -> dict:
    try:
        state = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise WorkspaceError(f"{file} can't be read ({type(e).__name__}), so which workspace this is can't be told: "
                             "the user restores it, or removes it if that folder is no workspace's.")
    if not isinstance(state, dict):
        raise WorkspaceError(f"{file} isn't a JSON object, so which workspace this is can't be told: the user restores "
                             "it, or removes it if that folder is no workspace's.")
    where = state.get("root", ".")
    if where not in (".", ".."):
        raise WorkspaceError(f"{file}: \"root\" is {where!r}; a knowledge repo's marker names the folder above it "
                             "(\"..\"), the workspace, nothing else. The user fixes it.")
    return state


_OUTER = None  # folders never scanned below: the file system's root, the home folder and the folders above it
_LOOKUPS = None  # per folder, the markers that make it a workspace; a hook turns it on to read each folder once


def cache_lookups() -> None:
    """For one hook call: each folder's markers are read once, however many paths it looks up."""
    global _LOOKUPS
    _LOOKUPS = {}


def scanned(folder: Path) -> bool:
    """Whether the folders just below `folder` are read for a knowledge repo's marker: not below the file system's
    root, the home folder or a folder above it, where a workspace isn't made (one just below `/` is still found)."""
    global _OUTER
    if _OUTER is None:
        try:
            home = Path.home().resolve()
            _OUTER = {_folded(p) for p in (home, *home.parents)}
        except (RuntimeError, KeyError, OSError):
            _OUTER = set()
    real = _folded(folder)
    return real != _folded(Path(real).anchor) and real not in _OUTER


def _holds_hub(folder: Path) -> bool:
    """Whether a folder looks like a knowledge repo: a folder just below it holds a hub's polyrepo.json."""
    try:
        with os.scandir(str(folder)) as it:
            for i, e in enumerate(it):
                if i >= SCAN_LIMIT:
                    break
                if not e.name.startswith(".") and e.is_dir() and os.path.isfile(os.path.join(e.path, CONFIG)):
                    return True
    except OSError:
        return True  # can't tell: count it, so the lookup fails closed
    return False


def _markers_at(folder: Path) -> List[Tuple[Path, dict]]:
    """(marker folder, state) for each marker that makes `folder` a workspace: one in a real folder just below it (not
    a link or a dot folder), a knowledge repo's. Its own marker counts in the folder above, not in itself.

    A marker that can't be read, or names another root, raises only in a folder that holds a hub; elsewhere a file of
    that name is no workspace's. A marker naming its own folder is that folder's, so it is skipped from outside it, and
    inside it (`folder`'s own) raises: it is not the knowledge repo's layout, and the gate must not go quiet there."""
    out = []
    own = folder / MARKER
    if os.path.lexists(str(own)):
        try:
            state = json.loads(own.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {"root": ".."}  # the folder above judges it
        if isinstance(state, dict) and state.get("root", ".") == ".":
            raise WorkspaceError(f"{own} names its own folder as the workspace, which polyrepo-harness doesn't read: "
                                 "the marker sits in the knowledge repo and names the folder above it. The user moves "
                                 "this one away and runs /polyrepo:init in this folder.")
    if not scanned(folder):
        return out
    try:
        with os.scandir(str(folder)) as it:
            for i, e in enumerate(it):
                if i >= SCAN_LIMIT:
                    break
                try:
                    if e.name.startswith(".") or not e.is_dir(follow_symlinks=False):
                        continue
                except OSError:
                    continue
                if os.path.lexists(os.path.join(e.path, MARKER)):
                    try:
                        state = _marker_state(Path(e.path) / MARKER)
                    except WorkspaceError:
                        if _holds_hub(Path(e.path)):
                            raise
                        continue  # a file of that name next to no hub: no workspace's
                    if state.get("root") == "..":  # one naming its own folder is that folder's (see above)
                        out.append((Path(e.path), state))
    except OSError:
        pass
    return out


def _workspace(root: Path, marker_dir: Path, state: dict) -> Workspace:
    hub_name = state.get("hub", "hub")
    if not isinstance(hub_name, str) or not valid_task_id(hub_name):
        hub_name = "hub"  # never a path out of the marker's folder: the gate stays on with the defaults
    hub = marker_dir / hub_name
    try:
        config = json.loads((hub / CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}  # a missing or broken config keeps the defaults: the gate stays on
    return Workspace(root, hub, config if isinstance(config, dict) else {}, marker_dir=marker_dir)


def find_workspace(start: Path) -> Optional[Workspace]:
    """Walk up from `start` to the nearest folder a marker makes a workspace (see the module docstring): from where it
    resolves to, then, if a link leads out of the workspace (a linked .worktrees), from the path as written. Raises
    WorkspaceError where two markers claim one folder, or one can't be read or names another root."""
    current = start.resolve()
    if current.is_file():
        current = current.parent
    written = Path(os.path.abspath(str(start)))
    seen = set()
    for candidate in [current, *current.parents, written, *written.parents]:
        if candidate in seen:
            continue
        seen.add(candidate)
        key = str(candidate)
        found = _LOOKUPS.get(key) if _LOOKUPS is not None else None
        if found is None:
            found = _markers_at(candidate)
            if _LOOKUPS is not None:
                _LOOKUPS[key] = found
        if len(found) > 1:
            raise WorkspaceError(f"more than one marker claims the workspace at {candidate}: "
                                 + ", ".join(str(folder / MARKER) for folder, _ in found)
                                 + ". The user keeps the one with the active task and removes the other.")
        if found:
            return _workspace(candidate, *found[0])
    return None


# ---- front matter -----------------------------------------------------------
_FM = re.compile(r"\A---\n(.*?)\n---\n?", re.S)


def read_front_matter(path: Path) -> Tuple[Dict[str, str], str]:
    """Parse a minimal `key: value` front matter block. Lists are comma separated."""
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    m = _FM.match(text)
    if not m:
        return {}, text
    data = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data, text[m.end():]


def write_front_matter(path: Path, data: Dict[str, str], body: str) -> None:
    lines = ["---"] + [f"{k}: {v}" for k, v in data.items()] + ["---", ""]
    path.write_text("\n".join(lines) + body.lstrip("\n"), encoding="utf-8")


def split_list(value: str) -> List[str]:
    value = value.strip().strip("[]")
    return [v.strip().strip("'\"") for v in value.split(",") if v.strip()]


def today() -> str:
    return date.today().isoformat()


def now() -> str:
    """The local time to the second, as records keep it: 2026-12-07T10:42:05."""
    return datetime.now().isoformat(timespec="seconds")


APPROVAL = "approval.json"
EVIDENCE = "evidence.json"
REVIEW = "review.json"
# Written only by polyrepo's scripts. The plan gate blocks the agent's own writes to them (any letter case).
PROTECTED = {MARKER, CONFIG, APPROVAL, EVIDENCE, REVIEW}

# Line budgets that keep the always-read files small; over budget means `/polyrepo:curate prune` is due.
BUDGETS = {"CLAUDE.md": 30, "AGENTS.md": 60, "rules.md": 100, "services/*.md": 120}


TASK_RECORDS = {APPROVAL, EVIDENCE, REVIEW}  # they live in hub/tasks/; a service repo may have files so named


def is_protected(ws: "Workspace", path: Path) -> bool:
    """A record of polyrepo's: the task records in the hub, and the marker and config anywhere in the workspace
    (one written inside a repo would make a workspace of its own there, with its own gate settings)."""
    name = path.name.casefold()
    if name in TASK_RECORDS:
        return ws.in_hub(path)
    return name in PROTECTED and ws.contains(path)


def over_budget(ws: "Workspace") -> List[str]:
    out = []
    for pattern, limit in BUDGETS.items():
        for f in sorted(ws.hub.glob(pattern)):
            n = len(f.read_text(encoding="utf-8", errors="replace").splitlines())
            if n > limit:
                out.append(f"{f.relative_to(ws.hub)} {n}/{limit}")
    return out


# What the user approves: the task's intent, spec and plan, as one package.
PACKAGE = ("intent.md", "spec.md", "plan.md")
STAGES = ["intent", "spec", "plan", "build", "verify", "review", "release"]


def package_hash(task_dir: Path) -> str:
    """Hash of intent.md, spec.md and plan.md: approval is bound to exactly this text. Front matter counts too, but
    plan.md's `repos:` line, which approval itself writes (the scope is in approval.json)."""
    h = hashlib.sha256()
    for name in PACKAGE:
        f = task_dir / name
        text = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
        m = _FM.match(text)
        body = (text[m.end():] if m else text).strip()
        h.update(f"{name}\0{body}\0".encode("utf-8"))
        extra = [line for line in (m.group(1).splitlines() if m else [])
                 if line.strip() and not (name == "plan.md" and line.startswith("repos:"))]
        if extra:  # any other front matter: an edit there voids the approval like one below it
            h.update(("\n".join(extra) + "\0").encode("utf-8"))
    return h.hexdigest()


def without_scope_line(plan_text: str) -> str:
    """plan.md without its front matter's `repos:` line: the plan as the user approved it, whatever scope was typed."""
    m = _FM.match(plan_text)
    if not m:
        return plan_text
    kept = [line for line in m.group(1).splitlines() if not line.startswith("repos:")]
    return "---\n" + "".join(line + "\n" for line in kept) + "---\n" + plan_text[m.end():]


# "- AC-1: ...", also with a note before the separator: "- AC-10 (PR review): ...", "- **AC-2** [new] — ..."
AC_START = r"^\s*(?:[-*+]|\d+[.)])\s*(?:\[[ xX]\]\s*)?\**"  # a list item, numbered or a checkbox too
AC_LINE = re.compile(AC_START + r"(AC-\d+)\**(?:[ \t]*[(\[][^)\]\n]*[)\]])?[ \t]*(?:[:)\-\u2013\u2014]|\.(?!\d))[ \t]*\**"
                     r"[ \t]*(\S.*)$", re.M)  # not `AC-4.1:`, which would read as AC-4
# anything that opens with a criterion id (a heading, a table row, a quote, `code`, [AC-2], (AC-3), other case or hyphen)
AC_LIKE = re.compile(r"^\s*(?:>\s*)*(?:#{1,6}\s*|\|\s*|[-*+]\s*|\d+[.)]\s*)?(?:\[[ xX]\]\s*)?[*_`(\[]*AC[\s\-\u2010\u2011]?\d+",
                     re.M | re.I)
AC_ROW = re.compile(r"^\|\s*\**(AC-\d+)\**(?:\s*[(\[][^)\]|\n]*[)\]])?\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|", re.M)


def acceptance_criteria(plan_body: str) -> List[Tuple[str, str]]:
    """Acceptance criteria (they live in spec.md): lines like `- AC-1: <observable outcome>`."""
    return AC_LINE.findall(plan_body)


def unreadable_criteria(spec_body: str) -> List[str]:
    """List items that start with an AC id but don't read as `- AC-n: ...` (`- [AC-2]`, `- AC-4.1:`), and an id given
    twice; counting them silently as nothing, or as one, would let a task close without their evidence, so approval
    and close refuse them."""
    out, seen = [], set()
    for line in spec_body.splitlines():
        m = AC_LINE.match(line)
        if AC_LIKE.match(line) and not m:
            out.append(line.strip())
        elif m and m.group(1) in seen:
            out.append(f"{line.strip()} ({m.group(1)} a second time)")
        elif m:
            seen.add(m.group(1))
    return out


def criteria_results(verify_text: str) -> Dict[str, Tuple[str, str]]:
    """verify.md rows `| AC-1 | yes | evidence |` → {id: (met, evidence)}; the last row per id wins."""
    return {i: (met, ev) for i, met, ev in AC_ROW.findall(verify_text)}


def is_git_repo(path: Path) -> bool:
    """A repo folder with its own .git (a new repo has one after `git init`)."""
    return (path / ".git").exists()


def code_pathspec(ws: "Workspace", folder: Path) -> List[str]:
    """The git pathspec of a checkout's code: all of it, or in the knowledge repo all but the hub and its own files
    (task records written during a task are no code change). Anchored at the repo's top, so git run in a subfolder
    (the hub) reads the same files."""
    kr = ws.knowledge
    if not kr or folder.name.casefold() != kr.name.casefold():
        return []
    return [":(top)"] + [f":(top,exclude){name}" for name in (ws.hub.name,) + KNOWLEDGE_FILES]


def repo_fingerprint(path: Path, with_head: bool = True, pathspec: Optional[List[str]] = None) -> str:
    """The repo's code as it is now: HEAD, uncommitted changes and untracked files (without HEAD: only the changes
    not committed). A unit's folder (not the top of its git) counts only its own files, and its HEAD is its folder's
    tree there, so a commit elsewhere in the repo (the hub's) doesn't change it; `pathspec` narrows a checkout the
    same way (the knowledge repo without its hub).

    Test runs and the code review count only while the code still has this fingerprint. Without its own
    .git (or a unit's repo), git would describe a parent folder (or nothing), so callers refuse such a folder first.
    """
    def git(*a) -> bytes:
        return subprocess.run(["git", "-C", str(path), *a], capture_output=True).stdout

    unit = bool(git("rev-parse", "--show-prefix").strip()) if pathspec is None else False
    spec = ["--", *(pathspec or (["."] if unit else []))] if (pathspec or unit) else []
    h = hashlib.sha256()
    head = subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True)
    if head.returncode == 0:
        if with_head:
            h.update(git("rev-parse", "-q", "--verify", "HEAD:./") if unit else head.stdout)
        h.update(git("diff", "HEAD", "--binary", *spec))
        listing = ("ls-files", "--others", "--exclude-standard", "-z", *spec)
    else:  # no commit yet: nothing to diff against, so every file counts, staged or not
        listing = ("ls-files", "--cached", "--others", "--exclude-standard", "-z", *spec)
    for name in sorted(set(git(*listing).split(b"\0"))):
        f = path / name.decode("utf-8", "replace")
        if name and f.is_file():
            h.update(name + b"\0" + f.read_bytes())
    # What `git diff` leaves out: a submodule's own changes (a second edit, its untracked files: its fingerprint), and
    # files git is told to ignore changes to (assume-unchanged, skip-worktree: their content).
    for entry in git("ls-files", "-v", "-s", "-z", *spec).split(b"\0"):
        meta, _, name = entry.partition(b"\t")
        tag, mode = meta[:1], meta[2:8]
        f = path / name.decode("utf-8", "replace")
        if mode == b"160000" and (f / ".git").exists():
            h.update(b"submodule\0" + name + b"\0" + repo_fingerprint(f).encode())
        elif (tag == b"S" or tag.islower()) and f.is_file():
            h.update(b"flagged\0" + name + b"\0" + f.read_bytes())
    return h.hexdigest()


def git_out(path: Path, *args: str, env: Optional[Dict[str, str]] = None) -> str:
    proc = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, env=env)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def git_try(path: Path, *args: str) -> Optional[str]:
    """git's output, or None when git fails: for a check that must not read an error as "nothing"."""
    proc = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def content_tree(path: Path) -> str:
    """The git tree of the repo's files as they are now, committed or not (git-ignored files aside): the same
    content gives the same id, whatever was committed."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        if git_out(path, "rev-parse", "--verify", "-q", "HEAD"):
            subprocess.run(["git", "-C", str(path), "read-tree", "HEAD"], capture_output=True, env=env)
        subprocess.run(["git", "-C", str(path), "add", "-A"], capture_output=True, env=env)
        return git_out(path, "write-tree", env=env)


def checkout_states(ws: "Workspace") -> Dict[str, Dict[str, str]]:
    """Each service repo's own checkout (registered, or a git repo cloned next to them): its HEAD and a fingerprint
    of what isn't committed. Approval records it; close compares, to catch writes the shell check doesn't read.
    The knowledge repo counts only with code inside it (its units), without its hub and its own files, and with
    `code`, the tree of that code at HEAD, so a commit of task files moves no code."""
    from concurrent.futures import ThreadPoolExecutor
    by_path = {r.get("path", r["name"]): r["name"] for r in ws.repos}
    own = ws.own_folders()
    entries = [e for e in sorted(ws.root.iterdir())
               if e.name.casefold() not in own and e.is_dir() and is_git_repo(e)]
    kr = ws.knowledge
    if kr and ws.units() and is_git_repo(kr):
        entries.append(kr)

    def state(entry: Path) -> Dict[str, str]:
        spec = code_pathspec(ws, entry)
        # the fingerprint counts files git is told to ignore changes to (skip-worktree, assume-unchanged) too
        out = {"head": git_out(entry, "rev-parse", "--verify", "-q", "HEAD"),
               "changes": hashlib.sha256(repo_fingerprint(entry, with_head=False, pathspec=spec).encode()).hexdigest()}
        if spec:
            out["code"] = code_tree(ws, entry)
        return out

    # One repo at a time, a large workspace on a busy machine took most of a hook's time limit: approval waits on it.
    with ThreadPoolExecutor(max_workers=max(1, min(8, len(entries)))) as pool:
        states = list(pool.map(state, entries))
    return {by_path.get(e.name, e.name): s for e, s in zip(entries, states)}


def code_tree(ws: "Workspace", folder: Path, rev: str = "HEAD") -> str:
    """A hash of the code at `rev` in the knowledge repo: its top-level entries without the hub and its own files."""
    skip = {n.casefold() for n in (ws.hub.name,) + KNOWLEDGE_FILES}
    rows = [line for line in git_out(folder, "ls-tree", rev).splitlines()
            if line.split("\t", 1)[-1].casefold() not in skip]
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def only_from_a_remote(folder: Path, head: str) -> bool:
    """A checkout holding only what a remote has, as a fresh clone does: a HEAD on a remote, nothing uncommitted,
    and no file git is told to ignore changes to."""
    if not head:
        return False
    status = subprocess.run(["git", "-C", str(folder), "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True)
    local = subprocess.run(["git", "-C", str(folder), "rev-list", head, "--not", "--remotes"], capture_output=True, text=True)
    flagged = any(line[:1] == "S" or line[:1].islower() for line in git_out(folder, "ls-files", "-v").splitlines())
    return not (status.returncode or status.stdout.strip() or local.returncode or local.stdout.strip() or flagged)


def changed_checkouts(ws: "Workspace", before: Dict[str, Dict[str, str]], skip=()) -> List[str]:
    """Repos whose checkout changed since `before`, as "<repo> (<what>)". A HEAD that moved only to commits a
    remote has (a pull) is not a change, nor is a repo cloned since that holds only what a remote has; a commit the
    agent made is."""
    out = []
    for repo, now in checkout_states(ws).items():
        if repo in skip:
            continue
        was = before.get(repo)
        folder = ws.checkout(repo) if repo in ws.repo_names() else ws.root / repo
        if not isinstance(was, dict):
            if not only_from_a_remote(folder, now["head"]):
                out.append(f"{repo} (new since then)")
            continue
        what = []
        if now["changes"] != was.get("changes"):
            what.append("uncommitted changes differ")
        if now["head"] != was.get("head") and not ("code" in now and now["code"] == was.get("code")):
            # a pull brings commits a remote has (a merge commit it makes is new, so it counts); anything else, or a check git can't
            # make (the old HEAD gone), is a change. In the knowledge repo, only commits that change its code count.
            spec = code_pathspec(ws, folder)
            local = subprocess.run(["git", "-C", str(folder), "rev-list",
                                    f"{was.get('head')}..{now['head']}", "--not", "--remotes",
                                    *(["--", *spec] if spec else [])],
                                   capture_output=True, text=True) if was.get("head") and now["head"] else None
            if local is None or local.returncode or local.stdout.strip():
                what.append("new commits no remote has")
        if what:
            out.append(f"{repo} ({', '.join(what)})")
    return out


# ---- extensions ----------------------------------------------------------------
# A team extends a polyrepo step with a skill named <step>-<anything> in hub/skills/ (verify-secrets runs
# during /polyrepo:verify), or adds a rule with RULE.md. The user makes one required in polyrepo.json
# `extensions`, with a command; required checks are fixed at approval and `task.py close` needs them passing.
STEP_SKILLS = ("init", "task", "verify", "curate", "refresh")


def extensions(ws: "Workspace") -> Dict[str, Dict]:
    """Every extension in hub/skills/ with its settings: kind (skill|rule), step, required, command, scope."""
    cfg = ws.config.get("extensions") or {}
    cfg = cfg if isinstance(cfg, dict) else {}  # a hand edit; approval and doctor say what is wrong with it
    out = {}
    root = ws.hub / "skills"
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        if not d.is_dir():
            continue
        kind = "skill" if (d / "SKILL.md").is_file() else "rule" if (d / "RULE.md").is_file() else ""
        if not kind:
            continue
        step = d.name.split("-", 1)[0] if kind == "skill" and d.name.split("-", 1)[0] in STEP_SKILLS else ""
        entry = cfg.get(d.name) if isinstance(cfg.get(d.name), dict) else {}
        out[d.name] = {"kind": kind, "step": step, "required": bool(entry.get("required")) and bool(entry.get("command")),
                       "command": entry.get("command", ""), "scope": entry.get("scope", "repo"), "path": d}
    return out


def extension_hash(path: Path) -> str:
    """The extension's files as they are now: a required check counts only while they are unchanged."""
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(path)).encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def expand_command(ws: "Workspace", command: str, root: Optional[Path] = None) -> str:
    """`{hub}` and `{root}` in an extension's command become absolute, quoted paths; `{root}` is the task's
    view when it has one, so a workspace check sees the task's code."""
    return command.replace("{hub}", shlex.quote(str(ws.hub))).replace("{root}", shlex.quote(str(root or ws.root)))


def workspace_fingerprint(ws: "Workspace", repos: List[str], task_id: Optional[str] = None) -> str:
    """The code of several repos at once, for a check that runs across the workspace (an e2e suite)."""
    h = hashlib.sha256()
    for r in sorted(repos):
        h.update(f"{r}={repo_fingerprint(ws.code_dir(r, task_id))}\0".encode())
    return h.hexdigest()


def plan_state(ws: Workspace, task_id: str) -> Tuple[str, List[str]]:
    """(status, repos) of a task's plan.

    status: 'missing' (no plan.md), 'draft', 'approved' (approval.json matches intent + spec + plan),
    'changed' (approved once, but one of them was edited since) or 'closed' (task.py close ran).
    Front matter alone never approves.
    """
    plan = ws.task_dir(task_id) / "plan.md"
    if not plan.is_file():
        return "missing", []
    fm, _ = read_front_matter(plan)
    approval = ws.task_dir(task_id) / APPROVAL
    if approval.is_file():
        try:
            data = json.loads(approval.read_text(encoding="utf-8"))
        except ValueError:
            return "draft", split_list(fm.get("repos", ""))
        repos = data.get("repos") or []
        if data.get("task") != task_id:  # copied from another task: not an approval of this plan
            return "draft", split_list(fm.get("repos", ""))
        if data.get("closed_at"):
            return "closed", repos
        if data.get("approved_sha256") == package_hash(ws.task_dir(task_id)):
            return "approved", repos
        return "changed", repos
    return "draft", split_list(fm.get("repos", ""))


def current_stage(ws: Workspace, task_id: str) -> str:
    """The stage, read from the records rather than set by hand: drafting (intent, spec, plan, by which files are
    still the template), build, verify (a test run on the code as it is), review (a review of it), release (closed).
    It reads the records' contents, not file times, so a hub cloned or pulled from git shows the same stage, and
    it fingerprints no code, so it stays cheap at session start."""
    d = ws.task_dir(task_id)
    fm = read_front_matter(d / "README.md")[0]
    if fm.get("dropped"):
        return "dropped"
    if fm.get("merged_at"):
        return "merged"
    status = plan_state(ws, task_id)[0]
    if status == "closed":
        return "release"
    if status == "approved":
        approved, reopens = package_hash(d), reopen_count(ws, task_id)

        def current(record: dict) -> bool:  # recorded for this approved package, since the last reopen
            return record.get("approved_sha256") == approved and record.get("reopens", 0) == reopens

        def load(name: str) -> dict:
            try:
                data = json.loads((d / name).read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                return {}
        if current(load(REVIEW)):
            return "review"
        if any(isinstance(run, dict) and current(run) for run in load(EVIDENCE).get("runs", [])):
            return "verify"
        return "build"
    for name, stage in (("intent.md", "intent"), ("spec.md", "spec")):
        f = d / name
        if not f.is_file() or TEMPLATE_MARKER in f.read_text(encoding="utf-8", errors="replace"):
            return stage
    return "plan"


def reopen_count(ws: Workspace, task_id: str) -> int:
    """How many times a PR review reopened the task: test runs and reviews record it, so the stage knows which
    came after the last reopen."""
    try:
        approval = json.loads((ws.task_dir(task_id) / APPROVAL).read_text(encoding="utf-8"))
        return len(approval.get("reopened") or []) if isinstance(approval, dict) else 0
    except (OSError, ValueError):
        return 0


def approval_round(ws: Workspace, task_id: str) -> int:
    try:
        approval = json.loads((ws.task_dir(task_id) / APPROVAL).read_text(encoding="utf-8"))
        return approval.get("round", 0) if isinstance(approval, dict) else 0
    except (OSError, ValueError):
        return 0


def current_round(ws: Workspace, task_id: str) -> dict:
    """The approval round and reopen count a run or review belongs to: failures are counted within one."""
    return {"round": approval_round(ws, task_id), "reopens": reopen_count(ws, task_id)}


def failures_in_a_row(records: list, this_round: dict, failed=lambda r: r.get("exit_code") != 0) -> int:
    """How many of the latest records of this round failed one after another."""
    n = 0
    for r in reversed(records):
        if not isinstance(r, dict) or r.get("round") != this_round["round"] or r.get("reopens", 0) != this_round["reopens"]:
            break
        if not failed(r):
            break
        n += 1
    return n


def limit_text(ws: Workspace, n: int, what: str, review: bool = False) -> str:
    """What the agent is told once `what` failed gates.maxRounds times in a row: stop, and let the user decide."""
    return (f"polyrepo: {what} failed {n} times in a row in this approval round (gates.maxRounds: {ws.max_rounds}, in "
            f"{ws.hub_path}/polyrepo.json). Stop and ask the user how to go on: what was tried, what failed, and what "
            f"you would change. The user types /polyrepo:approve to allow another {ws.max_rounds} tries (after a change "
            "to the plan, if the approach changes)"
            + (", or /polyrepo:override-review <reason> to overrule the reviewer." if review else "."))


def open_tasks(ws: Workspace) -> List[Tuple[str, str]]:
    """Unfinished tasks, newest id first: 'in progress' or 'awaiting merge' (closed; its lessons and PR texts
    come next, then the merge). Dropped and merged tasks are done."""
    out = []
    if not ws.tasks_dir.is_dir():
        return out
    for d in sorted(ws.tasks_dir.iterdir(), reverse=True):
        if not d.is_dir() or d.name.startswith("_") or not valid_task_id(d.name):
            continue  # a folder named `old notes` is no task
        fm = read_front_matter(d / "README.md")[0]
        if fm.get("dropped") or fm.get("merged_at"):
            continue
        if plan_state(ws, d.name)[0] != "closed":
            out.append((d.name, "in progress"))
        else:
            out.append((d.name, "awaiting merge"))
    return out


def peer_label(hub: Path, config: dict, own_hub_name: str = "hub") -> str:
    """A peer team's label, as `<team>:<repo>` shows it: the `name` in its hub's polyrepo.json (both teams' knowledge
    repos are often named polyrepo); without one, the peer hub's folder, or its workspace's (the folder above its
    knowledge repo) when the hub is named like ours."""
    name = config.get("name") if isinstance(config, dict) else None
    if isinstance(name, str) and name.strip() and "{{" not in name:
        return re.sub(r"[\s:/]+", "-", name.strip())
    return hub.parent.parent.name if hub.name == own_hub_name else hub.name


def env_project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


# ---- shell commands ----------------------------------------------------------
_SEPARATOR = re.compile(r"^[;&|()\n]+$")
# Everyday prefixes that run the program after them, with flags and a number at most (`timeout 60 git push`); one
# with an option that takes a value (`env -u X git`), and any other launcher, is outside what the gate reads.
WRAPPERS = {"sudo", "env", "command", "builtin", "exec", "time", "nice", "nohup", "timeout"}
# Shell keywords that start a segment without being its program: `if true; then rm x; fi`.
KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}", "case", "esac"}
_WRAPPER_VALUE = re.compile(r"^\d+(?:\.\d+)?[smhd]?$")  # timeout 5, nice -n 5


def _operators(token: str) -> List[str]:
    """An operator token shlex merged, split as the shell reads it: `)>` is `)` then `>`, `;>` is `;` then `>`;
    `<(` and `>(` (a process substitution) stay whole."""
    if len(token) < 2 or not set(token) <= set("();<>|&\n") or not (set(token) & set("<>") and set(token) & set(";()\n")):
        return [token]
    out, run = [], ""
    for ch in token:
        if ch in "<>&|":
            run += ch
        elif ch == "(" and run[-1:] in ("<", ">"):
            out.append(run + ch)
            run = ""
        else:
            out += [run, ch] if run else [ch]
            run = ""
    return out + ([run] if run else [])


def shell_tokens(command: str, strict: bool = False) -> List[str]:
    """A shell command's words and operators. Quotes are respected ("a > b" stays one token); `;`, `&&`, `||`,
    `|`, parentheses and newlines are operator tokens, and so are redirections ('>', '>>', '&>', '>&'). A quote that
    doesn't close raises ValueError when `strict`; otherwise the command is split at whitespace."""
    lex = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return [part for token in lex for part in _operators(token)]
    except ValueError:
        if strict:
            raise
        return command.split()


def is_separator(token: str) -> bool:
    return bool(_SEPARATOR.match(token))


def shell_segments(command: str, strict: bool = False) -> List[Tuple[List[str], str]]:
    """Split a shell command into simple commands: [(tokens, separator_after), ...] (see shell_tokens)."""
    segs, cur = [], []
    for t in shell_tokens(command, strict):
        if _SEPARATOR.match(t):
            if cur:
                segs.append((cur, t))
            cur = []
        else:
            cur.append(t)
    if cur:
        segs.append((cur, ""))
    return segs


def command_word(tokens: List[str]) -> Tuple[str, List[str]]:
    """The program a segment runs and its args, skipping VAR=x prefixes, shell keywords and wrappers like sudo."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if t and set(t) <= set("<>&|") and ("<" in t or ">" in t):  # a redirect before the program: `< f cmd`
            i += 2
        elif t.isdigit() and nxt and set(nxt) <= set("<>&|") and ("<" in nxt or ">" in nxt):  # `2>&1 cmd`
            i += 1
        elif t in ("<(", ">("):  # a process substitution's command: `diff <(jq . a) <(jq . b)`
            i += 1
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t) or t in KEYWORDS:
            i += 1
        elif os.path.basename(t) in WRAPPERS:  # also /usr/bin/env
            i += 1
            while i < len(tokens) and (tokens[i].startswith("-") or _WRAPPER_VALUE.match(tokens[i])):
                i += 1
        else:
            return os.path.basename(t), tokens[i + 1:]
    return "", []


def without_redirects(tokens: List[str]) -> List[str]:
    """A segment's args without its redirects (`> f`, `2>&1`, `2> err`), which aren't arguments to the program."""
    out, i = [], 0
    while i < len(tokens):
        t, nxt = tokens[i], tokens[i + 1] if i + 1 < len(tokens) else ""
        if t and set(t) <= set("<>&|") and ("<" in t or ">" in t):
            i += 2
        elif t.isdigit() and nxt and set(nxt) <= set("<>&|") and ("<" in nxt or ">" in nxt):
            i += 1
        else:
            out.append(t)
            i += 1
    return out


def redirect_targets(tokens: List[str]) -> List[str]:
    """Files a segment writes through > / >> / &> (not fd duplication, not /dev/null)."""
    out = []
    for i, t in enumerate(tokens[:-1]):
        if ">" in t and set(t) <= set("<>&|"):
            target = tokens[i + 1]
            if t == ">&" and (target.isdigit() or target == "-"):
                continue
            if target != "/dev/null":
                out.append(target)
    return out



HUB_TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "hub"
# <version>/<file>: a released version's text of each hub template a later version changed, the base of a three-way
# merge into a copy the team edited
TEMPLATE_HISTORY = HUB_TEMPLATES.parent / "history"


def plugin_version() -> str:
    try:
        manifest = HUB_TEMPLATES.parent.parent / ".claude-plugin" / "plugin.json"
        return str(json.loads(manifest.read_text(encoding="utf-8")).get("version", ""))
    except (OSError, ValueError):
        return ""


def version_key(v: str) -> Tuple[int, ...]:
    """0.1 == 0.1.0, and a pre-release (0.2.0-rc1) ranks below its release."""
    m = re.match(r"\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(.*)", str(v or ""))
    if not m:
        return (0, 0, 0, 0)
    return tuple(int(x or 0) for x in m.group(1, 2, 3)) + (0 if m.group(4).strip() else 1,)


TEAM_OWNED = ("CLAUDE.md", "AGENTS.md")  # the team may edit these: never written over, only merged into


def template_files(owned_only: bool = True) -> List[str]:
    """Hub-relative paths of the template files a hub carries: the plugin-owned ones (workflow.md, tasks/_template/),
    and with owned_only=False also hub/CLAUDE.md and hub/AGENTS.md."""
    folder = HUB_TEMPLATES / "tasks" / "_template"
    files = ["workflow.md"] + sorted(f"tasks/_template/{f.name}" for f in folder.iterdir() if f.is_file())
    return files if owned_only else files + list(TEAM_OWNED)


def template_text(ws: "Workspace", rel: str) -> str:
    """This plugin version's text of a hub template, as scaffold writes it."""
    return (HUB_TEMPLATES / rel).read_text(encoding="utf-8").replace("{{NAME}}", str(ws.config.get("name", "")))


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def hub_text(ws: "Workspace", rel: str) -> Optional[str]:
    """The hub's copy, or None when it is missing or can't be read."""
    try:
        return (ws.hub / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def template_base(ws: "Workspace", rel: str, recorded) -> Optional[str]:
    """The released template text a hub file was written from, found by the hash the hub recorded, or None."""
    if not isinstance(recorded, str):
        return None
    for f in sorted(TEMPLATE_HISTORY.glob(f"*/{rel}")):
        try:
            text = f.read_text(encoding="utf-8").replace("{{NAME}}", str(ws.config.get("name", "")))
        except (OSError, UnicodeDecodeError):
            continue
        if text_hash(text) == recorded:
            return text
    return None


def merge_template(ws: "Workspace", rel: str, ours: str, base: str) -> Tuple[Optional[str], int]:
    """The plugin's change to a template (base to this version's text) merged into the hub's copy, which keeps every
    line the team wrote: (text, conflicts), by `git merge-file --diff3`. Where both changed the same lines the text
    carries conflict markers. (None, 0) when git can't merge."""
    import tempfile
    try:
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, text in (("hub", ours), ("base", base), ("plugin", template_text(ws, rel))):
                (Path(tmp) / name).write_text(text, encoding="utf-8")
                paths.append(str(Path(tmp) / name))
            r = subprocess.run(["git", "merge-file", "-p", "--diff3", "-L", f"your team's {rel}", "-L",
                                "as the hub got it", "-L", f"plugin {plugin_version()}"] + paths,
                               capture_output=True, encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return None, 0
    if not 0 <= r.returncode <= 127:
        return None, 0
    return r.stdout, r.returncode


CONFLICT_MARK = re.compile(r"^(?:<{7} your team's |\|{7} as the hub got it|>{7} plugin )", re.M)  # an unresolved merge


def template_record(ws: "Workspace", rels: List[str], old: Optional[dict] = None) -> dict:
    """What `templates` in polyrepo.json keeps: the plugin version, and a hash of the template text each hub file
    was written from. A hub file still equal to that hash is untouched, so an update may replace it."""
    files = dict((old or {}).get("files") or {})
    for rel in rels:
        try:
            files[rel] = text_hash(template_text(ws, rel))
        except (OSError, UnicodeDecodeError):
            pass
    return {"version": plugin_version(), "files": files}


def template_state(ws: "Workspace") -> Tuple[bool, Dict[str, List[str]]]:
    """(newer, {"update": [...], "merge": [...], "edited": [...], "review": [...]}), for templates this plugin changed
    since the hub got them. "update": the hub's copy is untouched, so it can be replaced. "merge": the team edited
    it and the text it was written from ships with the plugin, so the plugin's change can be merged in. "edited":
    the team changed, emptied or deleted it, with no such text, so only a person merges it. "review": the same for
    hub/CLAUDE.md or AGENTS.md, only reported. newer: the hub's
    templates came from a newer plugin than this one, so nothing is updated (teammates on two versions would
    otherwise swap them back and forth)."""
    rec = ws.config.get("templates")
    rec = rec if isinstance(rec, dict) else {}
    seen = rec.get("files") if isinstance(rec.get("files"), dict) else {}
    mine_v, theirs_v = plugin_version(), str(rec.get("version") or "")
    newer = bool(mine_v and theirs_v and version_key(theirs_v) > version_key(mine_v))
    out = {"update": [], "merge": [], "edited": [], "review": []}  # type: Dict[str, List[str]]
    for rel in template_files(owned_only=False):
        try:
            mine = template_text(ws, rel)
        except (OSError, UnicodeDecodeError):
            continue  # a broken install: nothing to compare with
        if seen.get(rel) == text_hash(mine):
            continue  # this template hasn't changed since the hub got it
        theirs = hub_text(ws, rel)
        if theirs == mine:
            continue
        untouched = theirs is not None and seen.get(rel) == text_hash(theirs)
        if rel in TEAM_OWNED and untouched and not str(ws.config.get("name") or "").strip():
            continue  # no system name to write into it: left as it is
        if untouched or (rel not in seen and rel not in TEAM_OWNED
                         and not (ws.hub / rel).exists()):  # untouched, or new in this version
            out["update"].append(rel)
        elif theirs and theirs.strip() and "\x00" not in theirs and template_base(ws, rel, seen.get(rel)) is not None:
            out["merge"].append(rel)
        elif rel in TEAM_OWNED:
            if rel in seen:
                out["review"].append(rel)
        else:
            out["edited"].append(rel)
    return newer, out
