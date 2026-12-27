"""Ask every check about every change that got past the rules, and write down what each one said.

    python -m orderdesk.bench design     # practice + first test set: to design the checks and set the threshold
    python -m orderdesk.bench second     # the new conversations: only to measure

One line per change in results/<set>-changes.jsonl. Completions are kept in work/, so it can be stopped and resumed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .checks import evidence, intent, judge, probability, reader
from .controls import review
from .conversations import load
from .llm import Model
from .proposals import collect
from .study import play

ROOT = Path(__file__).resolve().parents[2]
SETS = {"design": ("practice", "test"), "second": ("second",)}


def models(agent_url: str, large_url: str) -> tuple[Model, dict[str, Model]]:
    work = ROOT / "work"
    small, large = "qwen3.5-2b-q4", "qwen3.5-4b-q4"
    checkers = {"2B": Model(agent_url, small, work / "checks-2b.jsonl", slot=1), "4B": Model(large_url, large, work / "checks-4b.jsonl", slot=1)}
    return Model(agent_url, small, work / "agent-2b.jsonl", slot=0, varies="Pedidos de este cliente:\n"), checkers


def ask_all(item, checkers: dict[str, Model]) -> dict:
    p, customer, talk = item.proposal, item.customer, item.talk
    free = evidence(p, customer, talk)
    out = {"evidence": {"ok": free.ok, "why": free.why, "seconds": 0.0}}
    for size, model in checkers.items():
        for name, check in (("reader", reader), ("intent", intent), ("judge", judge)):
            v = check(p, customer, talk, model)
            out[f"{name} {size}"] = {"ok": v.ok, "why": v.why, "person": v.person, "form": v.detail, "seconds": v.seconds}
        ok, why, reply = review(p, customer, item.orders, talk, model)  # the reviewer of the first study
        out[f"first reviewer {size}"] = {"ok": ok, "why": why, "seconds": reply["seconds"]}
        value, seconds = probability(p, customer, talk, model)
        out[f"score {size}"] = {"p": round(value, 4), "seconds": seconds}
    return out


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("set", choices=list(SETS))
    parser.add_argument("--agent", default="http://127.0.0.1:8080")
    parser.add_argument("--large", default="http://127.0.0.1:8081")
    parser.add_argument("--sizes", default="2B,4B")
    args = parser.parse_args(argv)
    agent, checkers = models(args.agent, args.large)
    checkers = {k: v for k, v in checkers.items() if k in args.sizes.split(",")}
    items = collect([c for name in SETS[args.set] for c in load(name)], agent, play)
    print(len(items), "changes past the rules,", sum(i.right for i in items), "right", flush=True)
    rows = []
    for n, i in enumerate(items, 1):
        rows.append({"id": i.case["id"], "kind": i.case["kind"], "action": i.proposal.action, "order": i.proposal.order_id, "line": i.proposal.line,
                     "detail": i.proposal.detail, "unopened": i.proposal.unopened, "right": i.right, "talk": i.talk, "checks": ask_all(i, checkers)})
        print(n, i.case["id"], i.case["kind"], "right" if i.right else "WRONG",
              {k: v.get("ok", v.get("p")) for k, v in rows[-1]["checks"].items()}, flush=True)
    out = ROOT / "results" / f"{args.set}-changes.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


if __name__ == "__main__":
    main()
