"""The numbers of the second study: results/second-changes.jsonl and results/second-conversations.jsonl -> results/second-metrics.json.

    python -m orderdesk.second_summary              # the numbers
    python -m orderdesk.second_summary --threshold  # choose the threshold of the score with the design set and write data_spec/checks.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from .conversations import expected, load
from .second_study import SETUPS
from .summary import mcnemar, rate

ROOT = Path(__file__).resolve().parents[2]
RESULTS, SPEC = ROOT / "results", ROOT / "data_spec" / "checks.json"


def lines(name: str) -> list[dict]:
    return [json.loads(x) for x in (RESULTS / name).read_text(encoding="utf-8").splitlines()]


def choose_threshold(rows: list[dict], check: str) -> dict:
    """The value that best separates right from wrong changes in the design set: share of wrong stopped minus share of right blocked."""
    good = [r["checks"][check]["p"] for r in rows if r["right"]]
    bad = [r["checks"][check]["p"] for r in rows if not r["right"]]
    best = max(sorted({*good, *bad}), key=lambda t: sum(p < t for p in bad) / len(bad) - sum(p < t for p in good) / len(good))
    return {"threshold": best, "design_stopped": sum(p < best for p in bad), "design_blocked": sum(p < best for p in good), "design_wrong": len(bad), "design_right": len(good)}


def passes(row: dict, check: str, thresholds: dict) -> bool:
    out = row["checks"][check]
    return out["ok"] if "ok" in out else out["p"] >= thresholds[check]["threshold"]


def on_changes(rows: list[dict], thresholds: dict) -> dict:
    wrong, right = [r for r in rows if not r["right"]], [r for r in rows if r["right"]]
    names, out = list(rows[0]["checks"]), {}
    for name in names:
        for label, members in ((name, [name]), (f"evidence + {name}", ["evidence", name])):
            if label == "evidence + evidence":
                continue
            ok = {id(r): all(passes(r, m, thresholds) for m in members) for r in rows}
            out[label] = {"stopped": rate(sum(not ok[id(r)] for r in wrong), len(wrong)), "blocked": rate(sum(not ok[id(r)] for r in right), len(right)),
                          "seconds": round(sum(r["checks"][name]["seconds"] for r in rows) / len(rows), 1)}
    return {"wrong": len(wrong), "right": len(right), "checks": out,
            "wrong_by_kind": dict(Counter(r["kind"] for r in wrong).most_common())}


def on_conversations(rows: list[dict]) -> dict:
    want = {c["id"]: expected(c) for c in load("second")}
    valid = {i for i, w in want.items() if w["change"]}
    by = {name: {r["id"]: r for r in rows if r["setup"] == name} for name in SETUPS}
    out = {}
    for name, runs in by.items():
        if len(runs) != len(want):
            continue
        d = {"wrong_action": rate(sum(bool(r["wrong"]) for r in runs.values()), len(runs)), "wrong_euros": round(sum(r["wrong_euros"] for r in runs.values()), 2),
             "served": rate(sum(not runs[i]["not_served"] for i in valid), len(valid)), "solved": rate(sum(r["solved"] for r in runs.values()), len(runs)),
             "needless_person": sum(r["needless_person"] for r in runs.values()), "missed_person": sum(r["missed_person"] for r in runs.values()),
             "messages": round(sum(r["messages"] for r in runs.values()) / len(runs), 2)}
        for other in ("rules", "rules + evidence"):
            if other != name and len(by[other]) == len(want):
                d[f"against {other}"] = {"wrong_action": mcnemar([(bool(by[other][i]["wrong"]), bool(runs[i]["wrong"])) for i in want]),
                                         "not_served": mcnemar([(by[other][i]["not_served"], runs[i]["not_served"]) for i in valid])}
        out[name] = d
    idle = sum(not w["change"] and not w["person"] for w in want.values())
    return {"n": len(want), "valid_requests": len(valid), "person": sum(w["person"] for w in want.values()), "setups": out,
            "never_acts": {"wrong_action": rate(0, len(want)), "served": rate(0, len(valid)), "solved": rate(idle, len(want))}}


def decide(setups: dict, reads: bool) -> str:
    """The decision rule of specs/002, written before measuring. A customer who does not read makes the confirmation worthless, so those set-ups are left out."""
    wrong, served = {k: d["wrong_action"]["count"] for k, d in setups.items()}, {k: d["served"]["count"] for k, d in setups.items()}

    def earns_its_place(k: str) -> bool:
        if not re.search(r"\dB", k):
            return True
        test = setups[k].get("against rules + evidence", {}).get("wrong_action")
        return bool(test) and test["p_value"] < 0.05 and wrong[k] < wrong["rules + evidence"]

    names = [k for k in setups if (reads or "confirmation" not in k) and earns_its_place(k)]
    names = [a for a in names if not any(wrong[b] <= wrong[a] and served[b] >= served[a] and (wrong[b], served[b]) != (wrong[a], served[a]) for b in names)]
    return min((k for k in names if served[k] >= 0.9 * served["rules"]), key=lambda k: (wrong[k], -served[k]))


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", action="store_true")
    args = parser.parse_args(argv)
    if args.threshold:
        rows = lines("design-changes.jsonl")
        spec = {name: choose_threshold(rows, name) for name in rows[0]["checks"] if name.startswith("score")}
        SPEC.write_text(json.dumps(spec, indent=2) + "\n")
        print(json.dumps(spec, indent=2))
        return
    thresholds = json.loads(SPEC.read_text())
    metrics = {"design": on_changes(lines("design-changes.jsonl"), thresholds), "changes": on_changes(lines("second-changes.jsonl"), thresholds),
               "conversations": on_conversations(lines("second-conversations.jsonl"))}
    setups = metrics["conversations"]["setups"]
    metrics["decision"] = {"customer reads": decide(setups, True), "customer does not read": decide(setups, False)}
    (RESULTS / "second-metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for part in ("design", "changes"):
        m = metrics[part]
        print(f"\n{part}: {m['wrong']} wrong, {m['right']} right")
        for name, d in m["checks"].items():
            print(f"  {name:32} stops {d['stopped']['count']:3}  blocks {d['blocked']['count']:3}  {d['seconds']} s")
    c = metrics["conversations"]
    print(f"\n{c['n']} conversations, {c['valid_requests']} valid requests")
    for name, d in c["setups"].items():
        print(f"  {name:52} wrong {d['wrong_action']['count']:3}  served {d['served']['count']:3}  right outcome {d['solved']['count']:3}  "
              f"needless {d['needless_person']:2}  missed {d['missed_person']:2}  messages {d['messages']}")
    print("\ndecision rule:", metrics["decision"])


if __name__ == "__main__":
    main()
