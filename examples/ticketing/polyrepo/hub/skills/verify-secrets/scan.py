#!/usr/bin/env python3
"""Fail if a repo's files contain something that looks like a secret.

Run in a repo folder: python3 scan.py .   (exit 0 = clean, 1 = findings)
Scans the files git tracks plus untracked ones that aren't ignored. A line can opt
out with a `secrets:allow` comment, for test fixtures; say why next to it.
Standard library only; a small, readable stand-in for a dedicated scanner such as gitleaks.
"""

import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("connection string with a password", re.compile(r"\b[a-z+]+://[^/\s:@'\"]+:[^/@\s'\"]{6,}@", re.I)),
    ("hard-coded credential", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|password|passwd|token|client[_-]?secret)\b[\"']?\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']")),
]
PLACEHOLDER = re.compile(r"(?i)^(?:\$\{.*\}|<.*>|x+|\*+|changeme|example.*|dummy.*|test.*|placeholder.*|your[_-].*)$")
SKIP = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".ttf", ".pdf", ".zip", ".dll", ".exe"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "packages.lock.json"}


def files(repo: Path):
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-co", "--exclude-standard", "-z"],
                         capture_output=True).stdout.decode("utf-8", "replace")
    for name in filter(None, out.split("\0")):
        path = repo / name
        if path.is_file() and path.suffix.lower() not in SKIP and path.name not in LOCKFILES:
            yield name, path


def scan(repo: Path):
    for name, path in files(repo):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(lines, 1):
            if "secrets:allow" in line:
                continue
            for label, pattern in PATTERNS:
                m = pattern.search(line)
                if not m:
                    continue
                value = m.group(1) if m.groups() else m.group(0)
                if label == "hard-coded credential" and PLACEHOLDER.match(value):
                    continue
                yield f"{name}:{n}: {label}"


def main() -> None:
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    found = list(scan(repo))
    for f in found:
        print(f)
    print(f"{len(found)} possible secrets in {repo.name}" if found else f"no secrets found in {repo.name}")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
