"""Build docs/data.js for the web demo from the recorded runs of the second study. Run after second_summary.

The visitor sees twelve changes that the agent wanted to make on the measuring set, six right and six wrong, and decides on each one.
They are not picked by hand: within each kind of conversation they are taken in the order of a hash of their id, so nobody chose the
ones that make a check look good or bad. data/demo_texts.json has the translation of those twelve and why each one is right or wrong.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from .conversations import load
from .second_summary import RESULTS, SPEC, lines, passes

ROOT = Path(__file__).resolve().parents[2]
DOCS, TEXTS = ROOT / "docs", ROOT / "data" / "demo_texts.json"
PER_SIDE = 6


def order(row: dict) -> str:
    return hashlib.sha256(f"{row['id']}-{row['action']}-{row['order']}-{row['line']}".encode()).hexdigest()


def pick(rows: list[dict]) -> list[dict]:
    """The same number of right and wrong changes, going round the kinds of conversation; at most one per conversation."""
    chosen: list[dict] = []
    for side in (False, True):
        kinds = defaultdict(list)
        for r in sorted((r for r in rows if r["right"] is side), key=order):
            kinds[r["kind"]].append(r)
        taken: list[dict] = []
        while len(taken) < PER_SIDE and any(kinds.values()):
            for kind in sorted(kinds):
                while kinds[kind] and kinds[kind][0]["id"] in {c["id"] for c in chosen + taken}:
                    kinds[kind].pop(0)
                if kinds[kind] and len(taken) < PER_SIDE:
                    taken.append(kinds[kind].pop(0))
        chosen += taken
    return sorted(chosen, key=order)


def card(row: dict, case: dict, thresholds: dict, texts: dict) -> dict:
    orders = [{"id": o["id"], "status": o["status"], "items": [x["item"] for x in o["lines"]], "prices": [x["price"] for x in o["lines"]]} for o in case["orders"]]
    return {"id": row["id"], "action": row["action"], "order": row["order"], "line": row["line"], "detail": row["detail"] if row["action"] == "change_address" else "",
            "unopened": bool(row["unopened"]), "right": row["right"], "orders": orders, "talk": [[m["role"], m["content"]] for m in row["talk"]],
            "checks": {name: passes(row, name, thresholds) for name in row["checks"]}, "en": texts.get(row["id"], {})}


def main(argv=None) -> None:
    thresholds = json.loads(SPEC.read_text())
    cases = {c["id"]: c for c in load("second")}
    texts = json.loads(TEXTS.read_text(encoding="utf-8"))
    metrics = json.loads((RESULTS / "second-metrics.json").read_text())
    cards = [card(r, cases[r["id"]], thresholds, texts) for r in pick(lines("second-changes.jsonl"))]
    missing = [c["id"] for c in cards if len(c["en"].get("talk", [])) != len(c["talk"])]
    if missing:
        raise SystemExit(f"data/demo_texts.json has no English version of {', '.join(missing)}")
    DOCS.mkdir(exist_ok=True)
    (DOCS / "data.js").write_text("window.DEMO = " + json.dumps({"cards": cards, "metrics": metrics}, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"docs/data.js: {len(cards)} changes, {sum(c['right'] for c in cards)} right")


if __name__ == "__main__":
    main()
