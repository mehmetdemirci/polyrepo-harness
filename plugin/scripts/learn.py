#!/usr/bin/env python3
"""The learning loop's bookkeeping: lesson ids, repeat counts, and when pruning is due.

The agent drafts lessons and the user decides; this script owns the state so it
can't drift:

    learn.py add "<lesson>" --source <task id>/<stage>[, repo/path] --target <rules.md#Section|services/<repo>.md#Gotchas>
        (with no task id in --source, the active task's, or the one awaiting merge, is put in front of it)
        new row in learnings.md, or, if the same lesson is already open, its `seen` count goes up
        and it is reported as ready to promote. `--again Lesson-003` names the repeat explicitly; `--new` records one apart.
        A rule in rules.md, or in the target section (Gotchas) of a service page, that already says it is named.
    learn.py mark Lesson-003 promoted|rejected [--reason "..."]
    learn.py check             prune candidates: files over budget, finished rows, citations of
                            files or lines that no longer exist.

Run from anywhere inside a polyrepo workspace (or pass --root).
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import (WORKTREES, Workspace, WorkspaceError, find_workspace, git_out, open_tasks,  # noqa: E402
                          over_budget, peer_label, today, valid_task_id)

HEADER = "| id | date | lesson | source | target | seen | status |"
STOP = {"the", "and", "for", "with", "that", "this", "from", "into", "when", "before", "after", "are", "not",
        "its", "it's", "use", "always", "never", "must", "should", "only"}
GENERATED = {"dist", "bin", "obj", "build", "node_modules", "out", "target"}
LESSON_ID = re.compile(r"^(?:Lesson|L)-(\d+)$", re.IGNORECASE)  # `L-003`: the earlier spelling, as in docs/demo-run
CITED_ID = re.compile(r"\bLesson-(\d+)\b|\(L-(\d{3})\)")  # in a hub page: `Lesson-006`, or `(L-006)` as rules cited it
ROW_ID = re.compile(r"^[ +-]?\|\s*(?:Lesson|L)-(\d+)\s*\|", re.IGNORECASE | re.MULTILINE)  # a table row, also in a diff


def same_lesson(a: str, b: str) -> bool:
    """`Lesson-004` and `L-004` name the same lesson."""
    ma, mb = LESSON_ID.match(a.strip()), LESSON_ID.match(b.strip())
    return bool(ma and mb) and int(ma.group(1)) == int(mb.group(1))
CITATION = re.compile(r"(?<![\w/.-])([\w.-]+/[\w./…-]*\.\w+)(?::(\d+))?")
PEER_BEFORE = re.compile(r"\b([\w.-]+):(?:[\w.-]+`?[\s`]*)?$")  # `ticketing:booking-api` right before (or
# `ticketing:booking-api/src/X.cs` in one): a peer's if its label is one


def highest_id(ws: Workspace, table) -> int:
    """The highest lesson id given here so far: an id is never given again, so a rule's `(Lesson-006)` and the
    history keep naming one lesson after its row is pruned. From the table, any hub page that cites one, and the
    history of learnings.md."""
    ids = [int(LESSON_ID.match(c[0]).group(1)) for _, c in table]
    for f in ws.hub.rglob("*.md"):
        try:
            text = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
        except OSError:
            continue
        ids += [int(a or b) for a, b in CITED_ID.findall(text)]
    ids += [int(n) for n in ROW_ID.findall(git_out(ws.hub, "log", "--all", "-p", "--format=", "--", "learnings.md"))]
    return max(ids or [0])


def die(msg: str, code: int = 1) -> None:
    print(f"polyrepo: {msg}", file=sys.stderr)
    sys.exit(code)


def count(cell: str, default: int = 1) -> int:
    """A number cell of a hand-edited table: anything that isn't a number counts as `default`."""
    return int(cell) if cell.strip().isdigit() else default


def rows(ws: Workspace):
    """(lines of learnings.md, list of (line index, cells))."""
    f = ws.hub / "learnings.md"
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines() if f.is_file() else ["# Learnings", ""]
    if HEADER not in lines:
        lines += ["", HEADER, "|---|---|---|---|---|---|---|"]
    out = []
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and LESSON_ID.match(cells[0]) and len(cells) == 7:
            out.append((i, cells))
    return lines, out


def save(ws: Workspace, lines: List[str]) -> None:
    (ws.hub / "learnings.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9._-]+", text.lower()) if len(w) > 2 and w not in STOP}


def similar(a: str, b: str) -> bool:
    wa, wb = words(a), words(b)
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.5


def task_of(source: str) -> str:
    """The task a source names (`feature-001/build`, `tasks/feature-001`, `web/x.ts, feature-001/verify`), else ''."""
    for item in source.split(","):
        parts = [x for x in item.strip().split("/") if x and x != "hub"]
        if "tasks" in parts[:2]:  # `tasks/feature-001`, `polyrepo/hub/tasks/feature-001`
            parts = parts[parts.index("tasks") + 1:]
        if parts and valid_task_id(parts[0]) and re.match(r"[a-z]+-\d{3,}(-|$)", parts[0]):  # `bug-002`, not `booking-api`
            return parts[0]
    return ""


def target_of(target: str) -> str:
    """A target as the hub names it: `rules.md#Conventions`, `services/web.md#Gotchas`, without a leading `hub/`
    (or `polyrepo/hub/`, the knowledge repo's)."""
    return re.sub(r"^(?:[^/#]+/)?hub/", "", target.strip())


BULLET = re.compile(r"^\s*(?:(?:[-*+]|\d+\.)\s+(.*)|(Decision-\d+\b.*))$")  # a list item, or an entry as rules.md's template writes it
SOURCE = re.compile(r"\s*·\s*(?:\d{4}-\d{2}-\d{2}|source:).*$")  # a rule's date, source, why and consequence
DATED = re.compile(r"\s*·\s*(?:\d{4}-\d{2}-\d{2}|source:[^·]*?)(?=\s*·|\s*$)")  # its date and source: as quoted
CITES = re.compile(r"\s*·\s*source:[^·]*|\((?:[^()]*/[^()]*|(?:Lesson|L)-\d+)\)")  # sources: not the rule's words
EXTENSION = re.compile(r"<!--\s*(/?)extension:([\w.-]+)\s*-->")


def rule_bullets(lines: List[str], wanted: str):
    """(bullet text, extension name or '') for each bullet, a wrapped one joined to its continuation lines: all of
    them, or those in the section a heading starting with `wanted` opens (its subheadings included). Front matter and
    fenced code are left out."""
    if lines and lines[0].strip() == "---":
        lines = lines[next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), len(lines)) + 1:]
    wanted = wanted.replace("-", " ").strip().lower()
    out, inside, level, fenced, extension, wrapping = [], not wanted, 0, False, "", False
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = EXTENSION.search(line)
        if m:
            extension = "" if m.group(1) else m.group(2)
            continue
        if line.startswith("#"):
            wrapping = False
            depth = len(line) - len(line.lstrip("#"))
            if wanted and line.lstrip("#").strip().lower().startswith(wanted):
                inside, level = True, depth
            elif wanted and inside and depth <= level:
                inside = False
            continue
        b = BULLET.match(line)
        if inside and b:
            out.append([(b.group(1) or b.group(2)).strip(), extension])
        elif inside and wrapping and line.startswith((" ", "\t")) and line.strip():
            out[-1][0] += " " + line.strip()  # a wrapped bullet: indented, right after it
        wrapping = bool(inside and line.strip() and (b or wrapping and line.startswith((" ", "\t"))))
    return out


NEGATION = re.compile(r"\b(?:not|no|never|without|cannot)\b|n['\u2019]t\b", re.I)


OPPOSITES = [("before", "after"), ("first", "last"), ("run", "skip"), ("add", "remove"), ("allow", "block"),
             ("enable", "disable"), ("include", "exclude"), ("sync", "async")]


def opposed(rule: str, lesson: str) -> bool:
    """One says a word of a pair (`before`), the other its opposite (`after`) and not the word itself."""
    side = lambda text: {w[:-1] if w.endswith("s") and w[:-1] in dict(OPPOSITES + [(b, a) for a, b in OPPOSITES])
                         else w for w in re.findall(r"[a-z]+", text.lower())}
    r, l = side(rule), side(lesson)
    return any(a in l and b in r and a not in r or b in l and a in r and b not in r for a, b in OPPOSITES)


FRAMING = {"task", "tasks", "get", "make", "sure"}  # the words a lesson names its situation with ("when a task …")


def stems(text: str) -> set:
    """The words of `text` as a rule and a lesson share them: a dotted name by its parts (`ticketing.outbox`), each
    word with a plain ending cut (`changes`, `changed` and `change` alike), the framing words left out."""
    out = set()
    for w in words(text):
        for part in w.split("."):
            if len(part) > 2 and part not in STOP and part not in FRAMING:
                cut = next((part[:-len(e)] for e in ("ing", "ed", "es", "s", "e")
                            if part.endswith(e) and len(part) - len(e) >= 3), part)
                out.add(cut)
    return out


def says(rule: str, lesson: str) -> bool:
    """The rule holds nearly every word of the lesson (a rule is often a paragraph, the lesson one line of it), and
    neither denies what the other says: "never" and "not" are stop words to the count, so they are checked apart, as
    are a few opposite pairs ("before" and "after", "run" and "skip"). It is read twice, the rule alone and with its
    why and consequence: either one, all three checks on the same text."""
    lesson = CITES.sub("", lesson)  # sources aside, on both sides
    wl = stems(lesson)

    def holds(text: str) -> bool:
        return (len(wl) >= 3 and len(wl & stems(text)) / len(wl) >= 0.8
                and bool(NEGATION.search(text)) == bool(NEGATION.search(lesson)) and not opposed(text, lesson))
    return holds(CITES.sub("", SOURCE.sub("", rule))) or holds(CITES.sub("", rule))


def rule_in_place(ws: Workspace, targets: List[str], lesson: str) -> str:
    """A rule that already says this lesson, as `page: "text"` (and, for a team extension's rule, where to change it),
    else '': a bullet of rules.md, or of the section a service page target names (Gotchas by default). Other pages and
    anything outside the hub aren't read."""
    pages = []
    for target in targets:
        page, _, section = target.partition("#")
        if page.startswith("services/"):
            pages.append((page, section or "Gotchas"))
    for name, wanted in dict.fromkeys(pages + [("rules.md", "")]):
        f = ws.hub / name
        try:
            f.resolve().relative_to(ws.hub.resolve())
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines() if f.is_file() else []
        except (ValueError, OSError):
            continue
        for text, extension in rule_bullets(lines, wanted):
            if says(text, lesson):
                where = f'{name}: "{DATED.sub("", text).strip()}"'
                return where + (f", from the team's extension {extension}: change hub/skills/{extension}/RULE.md, "
                                "not rules.md" if extension else "")
    return ""


def cmd_add(ws: Workspace, args) -> None:
    # A task's own repeat must not count as a second sighting: a source without a task id gets the active task's,
    # or, after close (curate runs then), the one task awaiting merge.
    waiting = [t for t, state in open_tasks(ws) if state == "awaiting merge"]
    task = ws.active_task_id() or (waiting[0] if len(waiting) == 1 else "")
    if task and not task_of(args.source):
        first = args.source.split(",")[0].strip()
        args.source = (f"{task}, {args.source}" if "/" in first else f"{task}/{args.source}") if args.source else task
    args.target = target_of(args.target)
    lines, table = rows(ws)
    rejected = next((c for _, c in table if c[6].startswith("rejected") and similar(c[2], args.lesson)), None)
    if rejected and not args.again and not args.new:
        die(f"the user already rejected this as {rejected[0]} ({rejected[6]}): \"{rejected[2]}\". The match is by "
            "shared words, so it can be wrong: if this is another lesson, show the user both and, on their word, add "
            "it with --new; otherwise don't propose it again.")
    open_rows = [(i, c) for i, c in table if c[6] == "open"]
    match = next(((i, c) for i, c in open_rows if same_lesson(c[0], args.again)), None) if args.again else \
        None if args.new else next(((i, c) for i, c in open_rows if similar(c[2], args.lesson)), None)
    if args.again and not match:
        die(f"no open lesson {args.again}")
    rule = rule_in_place(ws, [args.target] + ([match[1][4]] if match else []), args.lesson)
    in_place = (f"A rule already says this ({rule}), matched by words: if it does say the same, it was in place and the "
                "mistake happened anyway. Propose to the user a sharper wording of that rule, or a check that enforces "
                "it, rather than one more rule.")
    if match:
        i, c = match
        task = task_of(args.source)
        if task and ws.task_dir(task).is_dir() and task in [task_of(x) for x in c[3].split(",")]:
            print(f"{c[0]} is already recorded for {task}; it counts again when another task brings it back. Matched "
                  f"by shared words with \"{c[2]}\": if this is another lesson, add it with --new.")
            return
        if rule:
            print(in_place)
        c[5] = str(count(c[5]) + 1)
        appended = args.source not in c[3]
        c[3] = f"{c[3]}, {args.source}" if appended else c[3]
        lines[i] = "| " + " | ".join(c) + " |"
        save(ws, lines)
        print(f"{c[0]} seen {c[5]} times: ready to promote; the sharper rule or the check is its promotion. Once written, run "
              f"learn.py mark {c[0]} promoted." if rule else
              f"{c[0]} seen {c[5]} times: ready to promote into {c[4]}. Propose the rule text to the user; "
              f"once written, run learn.py mark {c[0]} promoted.")
        if not args.again:
            undo = f" and remove `{args.source}` from its sources" if appended else ""
            print(f"Matched by shared words with \"{c[2]}\". If this is another lesson, set {c[0]}'s count back to "
                  f"{count(c[5]) - 1}{undo} in learnings.md, then add this one with --new.")
        return
    if rule:
        print(in_place)
    n = highest_id(ws, table) + 1
    row = f"| Lesson-{n:03d} | {today()} | {cell(args.lesson)} | {cell(args.source)} | {cell(args.target)} | 1 | open |"
    at = max([i for i, _ in table] or [lines.index(HEADER) + 1]) + 1
    lines.insert(at, row)
    save(ws, lines)
    print(f"Lesson-{n:03d} recorded (seen once). Once the sharper rule or the check is written, that is its promotion: "
          f"run learn.py mark Lesson-{n:03d} promoted." if rule else
          f"Lesson-{n:03d} recorded (seen once). It becomes a rule if it comes back.")


def cell(text: str) -> str:
    """Text for a cell of the lessons table: a `|` or a line break would split the row, which then no longer reads."""
    return text.replace("|", "/").replace("\n", " ").strip()


def cmd_mark(ws: Workspace, args) -> None:
    lines, table = rows(ws)
    for i, c in table:
        if same_lesson(c[0], args.id):
            c[6] = args.status + (f": {cell(args.reason)}" if args.reason else "")
            lines[i] = "| " + " | ".join(c) + " |"
            save(ws, lines)
            print(f"{c[0]} -> {c[6]}")
            return
    die(f"no lesson {args.id}")


def tracked_files(repo_dir: Path) -> Dict[str, List[str]]:
    """The repo's tracked files by file name (a citation's last part), as written: not quoted, whatever the name."""
    r = subprocess.run(["git", "-C", str(repo_dir), "ls-files", "-z"], capture_output=True)
    out: Dict[str, List[str]] = {}
    for name in (r.stdout.decode("utf-8", "replace").split("\0") if r.returncode == 0 else []):
        if name:
            out.setdefault(name.rsplit("/", 1)[-1], []).append(name)
    return out


def ignored(repo_dir: Path, rel: str) -> bool:
    """True if the repo's .gitignore covers `rel`: a file a build writes, not one the code can lose."""
    return subprocess.run(["git", "-C", str(repo_dir), "check-ignore", "-q", "--no-index", rel],
                          capture_output=True).returncode == 0


def cites(tracked: str, cited: str) -> bool:
    """True if `cited` names `tracked` by its trailing parts; a folder may drop a dotted project
    prefix, as in "Application/Services/X.cs" for "src/App.Application/Services/X.cs". An elided
    middle, as in ".../X.cs" or "src/…/X.cs", matches any folders: only what follows it is checked."""
    t, c = tracked.split("/"), cited.split("/")
    elided = [i for i, part in enumerate(c) if part in ("...", "…")]
    if elided:
        c = c[elided[-1] + 1:]
    if len(c) > len(t) or t[-1] != c[-1]:
        return False
    return all(a == b or a.endswith("." + b) for a, b in zip(t[-len(c):-1], c[:-1]))


def ever_tracked(repo: Path, rel: str) -> bool:
    """Whether the checkout's history has the path (a deleted file has; one only a task added hasn't)."""
    r = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%H", "--", rel], capture_output=True, text=True)
    return bool(r.stdout.strip())  # no commits yet: nothing was ever tracked


def peer_labels(ws: Workspace) -> set:
    """The labels peer teams' files are cited by (`ticketing:booking-api`), as /polyrepo:ask names them; a peer hub
    that isn't cloned here is named by its path."""
    out, peers = set(), ws.config.get("peers")
    for peer in peers if isinstance(peers, list) else []:
        path = (ws.hub / str(peer)).resolve()
        try:
            cfg = json.loads((path / "polyrepo.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cfg = {}
        out.add(peer_label(path, cfg, ws.hub.name).lower())
    return out


def stale_citations(ws: Workspace) -> List[str]:
    """Citations in the hub's rules and service pages whose file is gone or is shorter than the cited line.

    A citation may be partial (see `cites`): it holds while some tracked file in that repo matches it.
    """
    repos = set(ws.repo_names()) | {ws.knowledge.name}  # the knowledge repo's own files (a compose file) are cited too
    peers = peer_labels(ws)
    files: Dict[str, Dict[str, List[str]]] = {}
    out = []
    # A citation's file name picks the few tracked files it can match, so a large repo costs one listing, not one
    # comparison per tracked file per citation.
    matches = lambda r, rel: [t for t in files[r].get(rel.rsplit("/", 1)[-1], []) if cites(t, rel)]
    for f in [ws.hub / "rules.md", *sorted((ws.hub / "system").glob("*.md")), *sorted((ws.hub / "services").glob("*.md"))]:
        if not f.is_file():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in CITATION.finditer(line):
                path, line_no = m.group(1), m.group(2)
                peer = PEER_BEFORE.search(line[:m.start()])
                if peer and peer.group(1).lower() in peers:
                    continue  # a peer team's file, named after its `<team>:<repo>`: their hub checks it
                parts = path.split("/")
                if GENERATED & set(parts) or re.search(r"\.(cs|js|ts|py|go|java|json|md)$", parts[0]) \
                        or "hub" in parts or (ws.hub / path).exists():
                    continue  # build output, prose like "A.cs/B.cs", or a hub page
                repo, rel = parts[0], "/".join(parts[1:])
                implied = repo not in repos
                if implied:
                    if f.parent.name != "services" or f.stem not in repos:
                        continue
                    repo, rel = f.stem, path  # service pages cite paths inside their own repo
                if not ws.checkout(repo).is_dir():
                    continue  # a repo not cloned on this machine, or planned: nothing here to check it against
                for r in repos if implied else [repo]:
                    if r not in files:
                        files[r] = tracked_files(ws.root / ws.repo(r).get("path", r))
                folder = ws.root / ws.repo(repo).get("path", repo)
                hits = [t for t in matches(repo, rel) if (folder / t).is_file()]  # tracked, and not deleted since
                named = [r for r in repos if r != repo and re.search(rf"\b{re.escape(r)}\b", line)]
                if not hits and implied and any(matches(r, rel) for r in named) \
                        or not hits and implied and any((ws.root / ws.repo(r).get("path", r) / rel).is_file() for r in named):
                    continue  # a page may cite a file of another repo it names on that line: "confirmed in booking-api (src/…)"
                if not hits and (ws.root / ws.repo(repo).get("path", repo) / rel).is_file():
                    hits = [rel]  # not committed yet
                if not hits and any((ws.root / WORKTREES).glob(f"*/{ws.repo(repo).get('path', repo)}/{rel}")) \
                        and not ever_tracked(ws.root / ws.repo(repo).get("path", repo), rel):
                    continue  # new in a task that isn't merged yet: its page was updated with the code
                shown = f"{repo}/{rel}"
                if not hits and ignored(ws.root / ws.repo(repo).get("path", repo), rel):
                    continue  # build output the repo ignores, as in `dist-test/x.test.js`
                if not hits and not (ws.checkout(repo) / rel).exists():
                    out.append(f"{f.relative_to(ws.hub)}:{n} cites {shown}, which no longer exists")
                elif line_no and len(hits) == 1:
                    target = ws.root / ws.repo(repo).get("path", repo) / hits[0]
                    if int(line_no) > len(target.read_text(encoding="utf-8", errors="replace").splitlines()):
                        out.append(f"{f.relative_to(ws.hub)}:{n} cites {shown}:{line_no}, past the end of the file")
    return out


def prune_candidates(ws: Workspace) -> List[str]:
    out = [f"over budget: {b}" for b in over_budget(ws)]
    _, table = rows(ws)
    done = [c[0] for _, c in table if c[6].startswith("promoted")]
    if done:  # rejected rows stay: they stop the same lesson from being proposed again
        out.append(f"promoted lessons still in learnings.md: {', '.join(done)}")
    ids = [int(LESSON_ID.match(c[0]).group(1)) for _, c in table]
    twice = sorted({c[0] for _, c in table if ids.count(int(LESSON_ID.match(c[0]).group(1))) > 1})
    if twice:  # two branches each gave one: the newer row takes the next id
        out.append(f"one id on two rows: {', '.join(twice)}; give the newer row the next free id")
    ready = [c[0] for _, c in table if c[6] == "open" and count(c[5]) >= 2]
    if ready:
        out.append(f"ready to promote: {', '.join(ready)}")
    return out + stale_citations(ws)


def cmd_check(ws: Workspace, args) -> None:
    found = prune_candidates(ws)
    print("\n".join(found) + "\n-> /polyrepo:curate prune" if found else "nothing to prune")


def main() -> None:
    p = argparse.ArgumentParser(prog="learn.py")
    p.add_argument("--root", help="workspace path (default: cwd)")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("lesson"); a.add_argument("--source", required=True)
    a.add_argument("--target", default="rules.md"); a.add_argument("--again")
    a.add_argument("--new", action="store_true", help="a lesson of its own, though its words match a recorded one")
    m = sub.add_parser("mark"); m.add_argument("id"); m.add_argument("status", choices=["promoted", "rejected"])
    m.add_argument("--reason", default="")
    sub.add_parser("check")
    args = p.parse_args()
    try:
        ws = find_workspace(Path(args.root or Path.cwd()))
    except WorkspaceError as e:
        die(str(e))
    if not ws:
        die("not inside a polyrepo workspace (no .polyrepo.json found).")
    {"add": cmd_add, "mark": cmd_mark, "check": cmd_check}[args.cmd](ws, args)


if __name__ == "__main__":
    main()
