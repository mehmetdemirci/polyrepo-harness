#!/usr/bin/env python3
"""Check every Markdown link in this repo as GitHub renders it.

Local (default): each relative link and each link to this repo on github.com resolves to a path in the tree, with
the exact case GitHub needs, and each #anchor names a heading of the target page. Other URLs are listed.
--remote [branch]: after a push, also fetch each linked path and each other URL from GitHub, expecting 200.

Usage: python3 .claude/skills/docs-consistency/linkcheck.py [--remote [branch]]
Exit 1 when a link is broken. Python 3.8+ stdlib only.
"""
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
origin = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True).stdout
m = re.search(r"github\.com[:/]([^/]+)/([^/\s]+?)(?:\.git)?\s*$", origin)
SLUG = f"{m.group(1)}/{m.group(2)}" if m else ""
OWN = re.compile(rf"https://github\.com/{re.escape(SLUG)}/(?:blob|tree)/[^/]+/(.*)") if SLUG else None
LINK = re.compile(r"\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|^\s*\[[^\]]+\]:\s*(\S+)")
IMAGE = re.compile(r"!\[[^\]]*\]\(\s*([^)\s]+)")  # an image inside a link: [![alt](img)](url)


def slug(text: str) -> str:
    """GitHub's heading anchor: formatting dropped, lower case, punctuation removed, spaces as hyphens."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "").replace("*", "").strip().lower()
    keep = [c for c in text if c in " -_" or unicodedata.category(c)[0] in "LN" or unicodedata.category(c) == "Mn"]
    return "".join(keep).replace(" ", "-")


def prose(path: Path) -> list:
    """The file's lines with fenced blocks and inline code blanked, so code samples aren't read as links."""
    out, fence = [], False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
            out.append("")
        else:
            out.append("" if fence else re.sub(r"`[^`]*`", "``", line))
    return out


_anchors = {}


def anchors(page: Path) -> set:
    if page not in _anchors:
        seen, found = {}, set()
        for line in prose(page):
            h = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
            if h:
                s = slug(h.group(2))
                found.add(s if s not in seen else f"{s}-{seen[s]}")
                seen[s] = seen.get(s, 0) + 1
            found.update(re.findall(r'<a\s+(?:name|id)="([^"]+)"', line))
        _anchors[page] = found
    return _anchors[page]


def exact_case(rel: Path) -> bool:
    here = ROOT
    for part in rel.parts:
        if part not in os.listdir(here):
            return False
        here = here / part
    return True


def fetch(url: str) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": "linkcheck"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError):
        return 0


def main() -> int:
    args = sys.argv[1:]
    remote = "--remote" in args
    after = args[args.index("--remote") + 1:] if remote else []
    branch = after[0] if after else "main"
    names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "*.md"],
                           capture_output=True, text=True).stdout.split()
    files = [f for f in names if (ROOT / f).is_file()]
    bad, external, targets = [], set(), set()
    for f in files:
        src = ROOT / f
        for n, line in enumerate(prose(src), 1):
            for t in [h.group(1) or h.group(2) for h in LINK.finditer(line)] + IMAGE.findall(line):
                own = OWN.match(t) if OWN else None
                if own:
                    t = "/" + own.group(1)
                elif re.match(r"^[a-z][a-z0-9+.-]*:", t):
                    external.add(t)
                    continue
                path, _, anchor = t.partition("#")
                dest = ROOT / path.lstrip("/") if path.startswith("/") else (src.parent / path if path else src)
                dest = Path(os.path.normpath(dest))
                try:
                    rel = dest.relative_to(ROOT)
                except ValueError:
                    bad.append(f"{f}:{n}: {t} -> leaves the repo")
                    continue
                if not dest.exists():
                    bad.append(f"{f}:{n}: {t} -> no such path")
                    continue
                if not exact_case(rel):
                    bad.append(f"{f}:{n}: {t} -> the case differs from the tree (breaks on GitHub)")
                    continue
                if rel.parts:
                    targets.add((rel.as_posix(), dest.is_dir()))
                if anchor:
                    if dest.is_dir():
                        bad.append(f"{f}:{n}: {t} -> anchor on a folder: link its README.md")
                    elif dest.suffix != ".md":
                        bad.append(f"{f}:{n}: {t} -> anchor on a file that isn't Markdown")
                    elif anchor not in anchors(dest):
                        bad.append(f"{f}:{n}: {t} -> no heading #{anchor} in {rel}")
    if remote and SLUG:
        for rel, is_dir in sorted(targets):
            url = f"https://github.com/{SLUG}/{'tree' if is_dir else 'blob'}/{branch}/{rel}"
            code = fetch(url)
            if code != 200:
                bad.append(f"GitHub {code}: {url}")
        for url in sorted(external):
            code = fetch(url)
            if code != 200:
                bad.append(f"{code}: {url}")
    for b in bad:
        print("BROKEN", b)
    print(f"{len(files)} files, {len(targets)} local targets, {len(external)} other URLs"
          + (" fetched" if remote else "") + f", {len(bad)} broken")
    if not remote:
        for url in sorted(external):
            print("URL", url)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
