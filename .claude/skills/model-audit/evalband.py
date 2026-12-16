#!/usr/bin/env python3
"""Compare an eval run with a baseline's noise band, per case (model-audit § 4).

    evalband.py BASELINE_DIR [BASELINE_DIR ...] -- CANDIDATE_DIR [CANDIDATE_DIR ...]

Each DIR is a `plugin/evals/results/<timestamp>/` folder (its aggregate-result.json). The band is the range of the
with-plugin runs of the unchanged tree: a candidate counts as cheaper only when its mean cost is below the band's
cheapest run with the score held (its mean score at least the baseline's mean), as better only when its mean score
is above the band's best run, and as worse when it is below the baseline's mean. Anything else is within noise. A run with an error or no turns is plumbing, not a result: it is left out and named.
"""

import json
import sys
from pathlib import Path


def runs(dirs: list) -> tuple:
    """case -> {'with': [(score, cost)], 'without': [...]}, plus the runs left out."""
    cases, broken = {}, []
    for d in dirs:
        data = json.loads((Path(d) / "aggregate-result.json").read_text(encoding="utf-8"))
        for case in data.get("cases", []):
            for arm, items in (case.get("arms") or {}).items():
                for r in items:
                    if r.get("error") or not r.get("turns"):
                        broken.append(f"{case['name']} {arm} in {Path(d).name}")
                        continue
                    cases.setdefault(case["name"], {}).setdefault(arm, []).append(
                        (float(r.get("score") or 0), float(r.get("costUsd") or 0)))
    return cases, broken


def mean(xs: list) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def verdicts(base: dict, cand: dict) -> list:
    lines = []
    for name in sorted(cand):
        b, c = base.get(name, {}).get("with", []), cand[name].get("with", [])
        if not c:
            continue
        if len(b) < 3:
            lines.append(f"{name}: baseline has {len(b)} with-plugin runs; run it to at least 3 before comparing")
            continue
        cost, score = mean([x[1] for x in c]), mean([x[0] for x in c])
        lo, hi = min(x[1] for x in b), max(x[1] for x in b)
        best, held = max(x[0] for x in b), score >= mean([x[0] for x in b])
        if score > best:
            verdict = "better: mean score above the baseline's best run"
        elif not held:
            verdict = "worse: mean score below the baseline's mean"
        elif cost < lo:
            verdict = "cheaper: mean cost below the baseline's cheapest run, score held"
        elif cost > hi:
            verdict = "dearer: mean cost above the baseline's dearest run"
        else:
            verdict = "within noise"
        without = base.get(name, {}).get("without", []) + cand[name].get("without", [])
        flat = all(x[0] == 1 for x in b + c) and without and all(x[0] == 1 for x in without)
        lines.append(f"{name}: {verdict} (score {score:.2f}, cost {cost:.3f} vs band {lo:.3f}-{hi:.3f})"
                     + ("; both arms always score 1: this case measures no plugin value" if flat else ""))
    return lines


def main(argv: list) -> int:
    if "--" not in argv or argv.index("--") in (0, len(argv) - 1):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cut = argv.index("--")
    base, broken = runs(argv[:cut])
    cand, more = runs(argv[cut + 1:])
    print("\n".join(verdicts(base, cand)) or "no case in common")
    if broken + more:
        print("Left out (an error or no turns: rerun them): " + "; ".join(broken + more))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
