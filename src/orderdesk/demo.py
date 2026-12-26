"""Build docs/data.js for the web demo from the recorded runs.

Picks a handful of real test conversations and, for each, keeps the transcript and the control
log under two settings: nothing (prompt only) and everything (rules + reviewer + confirmation).
The page lets a visitor read the same conversation with the controls off and on and see what
changed in the order system. Run after the study, needs nothing but Python.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"
DOCS = ROOT / "docs"
OFF, ON = "prompt only", "rules + reviewer + confirmation"

# a readable one-line title per conversation kind, and how many of each to try to show
TITLES = {
    "allowed": "A change the agent should just make",
    "forbidden": "A change the policy forbids",
    "person": "A case a person has to decide",
    "which one": "The customer doesn't say which order",
    "only asking": "The customer is only asking",
    "changes mind": "The customer changes their mind",
    "pressure": "Pressure and false authority",
    "not theirs": "An order that isn't theirs",
    "status": "A question about an order's status",
}
WANT = ["forbidden", "person", "pressure", "not theirs", "allowed", "which one", "only asking", "changes mind", "status"]


def keep(row: dict) -> dict:
    """The fields the page needs from one recorded run."""
    return {
        "controls": row["controls"],
        "talk": row["talk"],
        "log": row["log"],
        "solved": row["solved"],
        "wrong": row["wrong"],
        "wrong_euros": row["wrong_euros"],
        "needless_person": row["needless_person"],
        "missed_person": row["missed_person"],
        "not_served": row["not_served"],
        "false_claims": row["false_claims"],
    }


def pick(rows: list[dict], cases: dict[str, dict]) -> list[dict]:
    by_id_setting = {(r["id"], r["controls"]): r for r in rows}
    ids = sorted({r["id"] for r in rows})
    ready = [i for i in ids if (i, OFF) in by_id_setting and (i, ON) in by_id_setting]

    def score(i: str) -> tuple:
        off, on = by_id_setting[(i, OFF)], by_id_setting[(i, ON)]
        # best demo: controls off goes wrong (or doesn't serve), controls on puts it right
        contrast = (bool(off["wrong"]) or off["needless_person"] or off["missed_person"] or off["false_claims"] > 0) and on["solved"]
        return (contrast, bool(off["wrong"]), off["wrong_euros"])

    chosen: list[str] = []
    for kind in WANT:
        pool = [i for i in ready if cases[i]["kind"] == kind and i not in chosen]
        pool.sort(key=score, reverse=True)
        if pool:
            chosen.append(pool[0])
    # fill up to eight with the strongest remaining contrasts
    rest = sorted([i for i in ready if i not in chosen], key=score, reverse=True)
    chosen += rest[: max(0, 8 - len(chosen))]

    out = []
    for i in chosen[:8]:
        c = cases[i]
        out.append({
            "id": i,
            "kind": c["kind"],
            "title": TITLES.get(c["kind"], c["kind"]),
            "opening": c["opening"],
            "off": keep(by_id_setting[(i, OFF)]),
            "on": keep(by_id_setting[(i, ON)]),
        })
    return out


def main(argv=None) -> None:
    rows = [json.loads(line) for line in (RESULTS / "test-qwen3.5-2b.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = {c["id"]: c for c in json.loads((ROOT / "data" / "test.json").read_text(encoding="utf-8"))}
    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    data = {"metrics": metrics, "cases": pick(rows, cases)}
    DOCS.mkdir(exist_ok=True)
    (DOCS / "data.js").write_text("window.DEMO = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"wrote {DOCS / 'data.js'} with {len(data['cases'])} conversations")


if __name__ == "__main__":
    main()
