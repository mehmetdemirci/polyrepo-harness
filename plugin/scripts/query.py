#!/usr/bin/env python3
"""Answer cross-repo questions from hub metadata instead of reading files.

Service pages carry machine-readable front matter (comma-separated lists):

    publishes:  booking.created
    consumes:   booking.created
    http:       GET /events, POST /bookings
    calls:      booking-api, notification-service
    owns_data:  bookings, events, outbox
    reads_data: events

Peer teams' hubs listed in polyrepo.json `peers` (paths relative to the hub) are
searched too; their repos print as `<team>:<repo>` (a peer page's `calls` to its own repos are read the same way,
and its calls to `<our label>:<repo>` as calls to our repo), the team being the `name` in the
peer hub's polyrepo.json (when it has none, the peer hub's folder name, or, when that is named like ours, its
workspace folder's, the one above its knowledge repo).

Commands (all print `repo  field: value  <hub>/services/<repo>.md:<line>`, the hub's path
from the workspace root):

    query.py who-consumes <event>     query.py who-publishes <event>
    query.py who-calls <repo>         query.py owner <collection>
    query.py route <text>             query.py impact <event|repo|collection>
    query.py repos                    query.py lint   (values a query can't match)
    query.py graph [focus] [--write]  Mermaid graph of calls, events and data; with a focus
                                      (repo, event or collection) only what is within two hops;
                                      --write puts the whole graph into system/ecosystem.md;
                                      near Mermaid's render limits it prints a note

Values are read forgivingly: notes in parentheses, `none`, and store prefixes such
as `mongo:` are dropped, and `outbox` matches `ticketing.outbox`. `lint` lists the
values that still need cleaning, so init and refresh can fix their own pages.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import WorkspaceError, find_workspace, peer_label, read_front_matter, split_list  # noqa: E402

FIELDS = ["publishes", "consumes", "http", "calls", "owns_data", "reads_data"]
EMPTY = {"", "none", "n/a", "-", "[tbd]", "tbd"}
TBD = re.compile(r"\[?tbd\]?", re.I)  # unknown: `[TBD]` alone or in a list, where split_list leaves `[TBD` or `TBD]`
STORE_PREFIX = re.compile(r"^(mongo(db)?|sql|postgres(ql)?|mysql|redis|s3)[:\s]+", re.I)


def values(field: str, raw: str) -> List[str]:
    """Identifiers from a front matter value, tolerant of the prose analysts tend to add."""
    raw = re.sub(r"\([^)]*\)", "", raw)  # notes in parentheses, which may hold commas
    out = []
    for v in split_list(raw):
        if field != "http":
            v = STORE_PREFIX.sub("", v).strip()
            v = v.split()[0] if v.split() else ""
        if v.lower() not in EMPTY and not TBD.fullmatch(v):
            out.append(v)
    return out


def same(value: str, needle: str) -> bool:
    """booking.created == booking.created; outbox matches ticketing.outbox and the other way round; a bare repo name
    matches a peer team's repo of that name (booking-api matches ticketing:booking-api)."""
    v, n = value.lower(), needle.lower()
    if ":" in v and ":" not in n:
        v = v.split(":", 1)[1]
    return v == n or v.endswith("." + n) or n.endswith("." + v)


def hubs(ws) -> List[Tuple[str, Path]]:
    """This team's hub first, then peer teams' hubs from polyrepo.json `peers` (paths, read-only)."""
    out = [(ws.hub.name, ws.hub)]
    peers = ws.config.get("peers")
    for peer in peers if isinstance(peers, list) else []:
        path = (ws.hub / str(peer)).resolve()
        if (path / "services").is_dir():
            try:
                cfg = json.loads((path / "polyrepo.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cfg = {}
            out.append((peer_label(path, cfg, ws.hub.name), path))
    return out


def load(ws) -> Dict[str, Dict[str, Tuple[List[str], int]]]:
    """repo -> field -> (values, line number in its service page), across this hub and its peers."""
    out = {}
    ours = peer_label(ws.hub, ws.config, ws.hub.name)  # how a peer's pages name this team
    for hub_name, hub in hubs(ws):
        local = hub == ws.hub
        where = ws.hub_path if local else os.path.relpath(str(hub), str(ws.root))  # a path you can open from the root
        out.update(load_hub(hub_name, hub, local, where, ours))
    return out


def load_hub(hub_name: str, hub: Path, local: bool, where: str = "", ours: str = "") -> Dict[str, Dict[str, Tuple[List[str], int]]]:
    """A hub's service pages. A peer's repos are keyed `<team>:<repo>`, and so are its `calls` to its own repos (bare
    on its pages); its calls to `<ours>:<repo>` are calls to our repo, keyed bare."""
    out = {}
    services = hub / "services"
    pages = sorted(services.glob("*.md")) if services.is_dir() else []
    own = {read_front_matter(f)[0].get("repo", f.stem) for f in pages if f.name != "README.md"}

    def call(target: str) -> str:
        if local or ":" not in target and target not in own:
            return target
        if ":" not in target:
            return f"{hub_name}:{target}"
        team, repo = target.split(":", 1)
        return repo if ours and team.lower() == ours.lower() else target

    for f in pages:
        if f.name == "README.md":
            continue
        fm, _ = read_front_matter(f)
        lines = f.read_text(encoding="utf-8").splitlines()
        entry = {}
        for field in FIELDS:
            line_no = next((i + 1 for i, l in enumerate(lines) if l.startswith(field + ":")), 0)
            entry[field] = (values(field, fm.get(field, "")), line_no)
        entry["raw"] = ([f"{k}: {fm.get(k, '')}" for k in FIELDS], 0)
        entry["tbd"] = ([k for k in FIELDS if any(TBD.fullmatch(v) for v in split_list(fm.get(k, "")))], 0)  # unknown
        entry["role"] = ([fm.get("role", "")], 0)
        entry["page"] = ([f"{where or hub_name}/services/{f.name}"], 0)
        entry["planned"] = fm.get("status", "") == "planned"
        entry["calls"] = ([call(t) for t in entry["calls"][0]], entry["calls"][1])
        repo = fm.get("repo", f.stem)
        out[repo if local else f"{hub_name}:{repo}"] = entry
    return out


def ref(data, repo: str, line: int) -> str:
    page = data[repo]["page"][0][0]
    return f"{page}:{line}" if line else page


def find(ws, data, field: str, needle: str, exact: bool = True) -> List[str]:
    hits = []
    for repo, entry in data.items():
        values, line = entry[field]
        for v in values:
            if same(v, needle) if exact else (needle.lower() in v.lower()):
                mark = " (planned, not built yet)" if entry.get("planned") else ""
                hits.append(f"{repo:<28} {field}: {v:<32} {ref(data, repo, line)}{mark}")
    return hits


def lint(ws, data) -> List[str]:
    """Front matter values a query can't match exactly: prose, `none`, unknown repos in `calls`."""
    repos = set(data)
    problems = []
    for repo, entry in data.items():
        if ":" in repo:
            continue  # peer hubs are their team's to fix
        page = entry["page"][0][0]
        for line in entry["raw"][0]:
            field, raw = line.split(": ", 1) if ": " in line else (line.rstrip(":"), "")
            if field != "http" and re.search(r"[()]|\b(?:none|via)\b|\be\.g\.|\s\w+\s", raw, re.I):
                problems.append(f"{page}  {field}: '{raw}' -> bare identifiers, comma separated; "
                                "notes go in the sections below; leave empty rather than 'none'")
        for target in entry["calls"][0]:
            if target not in repos:
                problems.append(f"{page}  calls: '{target}' is not a repo in this workspace; "
                                "list external systems (databases, brokers) under Consumes instead")
    return problems


GRAPH_START, GRAPH_END = "<!-- polyrepo:graph -->", "<!-- /polyrepo:graph -->"
GRAPH_RENDER_LIMIT = (50000, 500)  # Mermaid's default maxTextSize (characters) and maxEdges


def render_note(text: str) -> str:
    """A note when the graph nears what Mermaid renders by default (past 80% of either limit), else ''."""
    edges = sum(1 for line in text.splitlines() if re.search(r" (?:-->|---|-\.->)", line))
    chars, most = GRAPH_RENDER_LIMIT
    if len(text) <= chars * 0.8 and edges <= most * 0.8:
        return ""
    return (f"note: the graph has {len(text)} characters and {edges} edges; Mermaid stops rendering at {chars} "
            f"characters or {most} edges by default. It stays complete as text; `/polyrepo:ask graph <node>` (a repo, "
            "event or collection) draws the part within two hops of it.")


def graph(data, focus: str = "") -> str:
    """A Mermaid flowchart drawn only from service front matter, so it always matches the map."""
    def nid(kind: str, name: str) -> str:
        return kind + "_" + re.sub(r"\W", "_", name.lower())

    nodes, edges = {}, []
    for repo, entry in data.items():
        r = nid("r", repo)
        nodes[r] = (f'{r}["{repo.split(":")[-1]}"]', repo.split(":")[0] if ":" in repo else "")
        for target in entry["calls"][0]:
            edges.append((r, nid("r", target), "-->", ""))
        for kind, field, shape, arrow, label, out in (
                ("e", "publishes", '{{{{"{}"}}}}', "-->", "publishes", True),
                ("e", "consumes", '{{{{"{}"}}}}', "-->", "consumes", False),
                ("d", "owns_data", '[("{}")]', "---", "owns", True),
                ("d", "reads_data", '[("{}")]', "-.->", "reads", False)):
            for value in entry[field][0]:
                key = value.split(".")[-1] if kind == "d" else value  # outbox == ticketing.outbox
                n = nid(kind, key)
                nodes.setdefault(n, (n + shape.format(value), ""))
                edges.append((r, n, arrow, label) if out else (n, r, arrow, label))
    edges = [e for e in dict.fromkeys(edges) if e[0] in nodes and e[1] in nodes]
    if focus:
        names = {k for k in nodes if k.split("_", 1)[1] in {re.sub(r"\W", "_", focus.lower()),
                                                             re.sub(r"\W", "_", focus.lower().split(".")[-1])}}
        keep = set(names)
        for _ in range(2):
            keep |= {b for a, b, *_ in edges if a in keep} | {a for a, b, *_ in edges if b in keep}
        edges = [e for e in edges if e[0] in keep and e[1] in keep]
        if not names:
            return ""
    used = {x for a, b, *_ in edges for x in (a, b)} or set(nodes)
    lines = ["flowchart LR"]
    teams = {}
    for k, (decl, team) in nodes.items():
        if k in used:
            teams.setdefault(team, []).append(decl)
    for team, decls in teams.items():
        if team:
            team_id = re.sub(r"\W", "_", team)
            lines += [f'  subgraph {team_id}["{team}"]'] + [f"    {d}" for d in decls] + ["  end"]
        else:
            lines += [f"  {d}" for d in decls]
    lines += [f"  {a} {arrow}{'|' + label + '|' if label else ''} {b}" for a, b, arrow, label in edges]
    return "\n".join(lines)


def write_graph(ws, text: str) -> Path:
    """Replace the generated block in system/ecosystem.md (or add it under the title)."""
    eco = ws.hub / "system" / "ecosystem.md"
    body = eco.read_text(encoding="utf-8") if eco.is_file() else "# Ecosystem map\n"
    block = (f"{GRAPH_START}\n<!-- Generated by `query.py graph --write` from the service pages; "
             f"don't edit by hand. -->\n```mermaid\n{text}\n```\n{GRAPH_END}")
    if GRAPH_START in body and GRAPH_END in body:
        head, rest = body.split(GRAPH_START, 1)
        body = head + block + rest.split(GRAPH_END, 1)[1]
    else:
        lines = body.splitlines()
        at = next((i + 1 for i, l in enumerate(lines) if l.startswith("# ")), 0)
        body = "\n".join(lines[:at] + ["", block] + lines[at:]) + "\n"
    eco.parent.mkdir(parents=True, exist_ok=True)
    eco.write_text(body, encoding="utf-8")
    return eco


def main() -> None:
    p = argparse.ArgumentParser(prog="query.py")
    p.add_argument("--root", default=".")
    p.add_argument("cmd", choices=["who-consumes", "who-publishes", "who-calls", "owner", "route", "impact", "repos",
                                   "lint", "graph"])
    p.add_argument("arg", nargs="?", default="")
    p.add_argument("--write", action="store_true", help="graph: write it into system/ecosystem.md")
    a = p.parse_args()
    ws = find_workspace(Path(a.root))
    if not ws:
        sys.exit("polyrepo: not inside a polyrepo workspace")
    data = load(ws)
    if not data:
        sys.exit("polyrepo: no service pages yet. /polyrepo:init writes them for the repos you have; a new system's "
                 "first /polyrepo:task plans its first repo, with a planned page.")
    pages = f"{len(data)} service page{'' if len(data) == 1 else 's'}"

    if a.cmd == "lint":
        problems = lint(ws, data)
        print("\n".join(problems) if problems else f"{pages}, front matter clean")
        unknown = [f"{entry['page'][0][0]}  {field}: [TBD]" for repo, entry in data.items() if ":" not in repo
                   for field in entry["tbd"][0]]
        if unknown:  # a gap, not a mistake: no query sees it, so it is named, but lint passes
            print("Unknown to every query until settled from the code or by the repo's owners (not a lint error):\n"
                  + "\n".join(unknown))
        sys.exit(1 if problems else 0)
    if a.cmd == "graph":
        text = graph(data, "" if a.write else a.arg)
        if not text:
            sys.exit(f"no repo, event or collection named '{a.arg}' in {pages}")
        print(f"wrote the graph into {write_graph(ws, text)}" if a.write else f"```mermaid\n{text}\n```")
        if render_note(text):
            print(render_note(text))
        return
    asks = {"who-consumes": ["consumes"], "who-publishes": ["publishes"], "who-calls": ["calls"],
            "owner": ["owns_data", "reads_data"], "route": ["http"], "impact": FIELDS}.get(a.cmd, [])
    if asks and not a.arg.strip():
        sys.exit(f"polyrepo: {a.cmd} needs what to look for: query.py {a.cmd} <name>")
    unknown = [f"{repo:<28} {field}: [TBD]{' ' * 27} {ref(data, repo, entry[field][1])}"
               for repo, entry in data.items() for field in entry["tbd"][0] if field in asks]
    if a.cmd == "repos":
        rows = [f"{r:<28} {ref(data, r, 0)}" for r in data]
    elif a.cmd == "who-consumes":
        rows = find(ws, data, "consumes", a.arg)
    elif a.cmd == "who-publishes":
        rows = find(ws, data, "publishes", a.arg)
    elif a.cmd == "who-calls":
        rows = find(ws, data, "calls", a.arg)
    elif a.cmd == "owner":
        rows = find(ws, data, "owns_data", a.arg) + find(ws, data, "reads_data", a.arg)
    elif a.cmd == "route":
        rows = find(ws, data, "http", a.arg, exact=False)
    else:  # impact: everything that touches the thing
        rows = []
        for field in FIELDS:
            rows += find(ws, data, field, a.arg, exact=field != "http")
        rows = sorted(set(rows))
    if rows:
        print("\n".join(rows))
    elif not unknown:
        print(f"no match for '{a.arg}' in {pages}. "
              f"The metadata may be stale: check {ws.hub_path}/system/ecosystem.md or run /polyrepo:refresh.")
    if unknown:
        print(("" if rows else f"no match for '{a.arg}' among the known values in {pages}. ")
              + "Unknown, so they may match too ([TBD] on their page; its sections or the code may say):\n"
              + "\n".join(unknown))


if __name__ == "__main__":
    try:
        main()
    except WorkspaceError as e:
        sys.exit(f"polyrepo: {e}")
