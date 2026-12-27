"""Whole conversations with the new checks, on the second set: what reaches the order system and how many people are served.

    python -m orderdesk.second_study [--only NAME ...]

The simulated customer who gets a confirmation reads it, and says no when it is not what they asked for. A customer who always presses Yes
without reading gives the same result as the set-up without confirmation, so that end of the range is already there.
Results go to results/second-conversations.jsonl, one line per conversation and set-up.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .bench import models
from .controls import Controls
from .conversations import load
from .study import play

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "second-conversations.jsonl"
CODE = ("evidence",)
SETUPS: dict[str, tuple[Controls, str]] = {  # name: controls, and size of the model that checks
    "rules": (Controls(rules=True), ""),
    "rules + first reviewer 2B": (Controls(rules=True, reviewer=True), "2B"),
    "rules + evidence": (Controls(rules=True, checks=CODE), ""),
    "rules + evidence + intent 2B": (Controls(rules=True, checks=(*CODE, "intent")), "2B"),
    "rules + evidence + intent 4B": (Controls(rules=True, checks=(*CODE, "intent")), "4B"),
    "rules + evidence + judge 4B": (Controls(rules=True, checks=(*CODE, "judge")), "4B"),
    "rules + confirmation": (Controls(rules=True, confirmation=True), ""),
    "rules + evidence + confirmation": (Controls(rules=True, checks=CODE, confirmation=True), ""),
    "rules + evidence + intent 2B + confirmation": (Controls(rules=True, checks=(*CODE, "intent"), confirmation=True), "2B"),
    # added after the others had been measured, to complete the pair with and without confirmation of the set-up that was chosen
    "rules + evidence + intent 4B + confirmation": (Controls(rules=True, checks=(*CODE, "intent"), confirmation=True), "4B"),
}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--set", default="second")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--agent", default="http://127.0.0.1:8080")
    parser.add_argument("--large", default="http://127.0.0.1:8081")
    args = parser.parse_args(argv)
    agent, checkers = models(args.agent, args.large)
    out = Path(args.out)
    done = {(r["id"], r["setup"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    for name, (controls, size) in SETUPS.items():
        if args.only and name not in args.only:
            continue
        rows = []
        for case in load(args.set):
            if (case["id"], name) in done:
                continue
            row = {"setup": name, **play(case, controls, agent, checkers.get(size))}
            rows.append(row)
            with open(out, "a") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        if rows:
            print(f"{name}: wrong {sum(bool(r['wrong']) for r in rows)}/{len(rows)}, right outcome {sum(r['solved'] for r in rows)}", flush=True)


if __name__ == "__main__":
    main()
