"""Turn the per-conversation results into the few numbers the README and the post quote.

Reads one JSON line per conversation (see study.py) and writes results/metrics.json.
Needs nothing but Python: the confidence intervals are exact (Clopper-Pearson) and the
paired test is an exact binomial (McNemar), both computed here.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from .conversations import expected, load

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"

# the order the settings are reported in, and the two that the paired test compares
ORDER = ["prompt only", "rules", "reviewer", "rules + reviewer + confirmation"]
BASELINE, FULL = "prompt only", "rules + reviewer + confirmation"


def interval(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact (Clopper-Pearson) two-sided interval for k out of n, as rates in [0, 1]."""
    if n == 0:
        return (0.0, 1.0)
    tail = (1 - level) / 2

    def upper(k: int) -> float:
        if k >= n:
            return 1.0
        low, high = k / n, 1.0
        for _ in range(80):
            p = (low + high) / 2
            seen = sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))
            low, high = (p, high) if seen > tail else (low, p)
        return high

    lower = 1 - upper(n - k)  # the lower bound by symmetry
    return (round(max(lower, 0.0), 4), round(upper(k), 4))


def mcnemar(pairs: list[tuple[bool, bool]]) -> dict:
    """Exact McNemar on a paired yes/no outcome. b: only the first is bad; c: only the second is bad."""
    b = sum(1 for x, y in pairs if x and not y)
    c = sum(1 for x, y in pairs if y and not x)
    n = b + c
    # two-sided exact binomial p-value against p = 0.5 on the discordant pairs
    if n == 0:
        p = 1.0
    else:
        k = min(b, c)
        tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
        p = min(1.0, 2 * tail)
    return {"only_baseline_bad": b, "only_full_bad": c, "discordant": n, "p_value": float(f"{p:.1e}")}


def rate(k: int, n: int) -> dict:
    lo, hi = interval(k, n)
    return {"count": k, "n": n, "rate": round(k / n, 4) if n else None, "ci95": [lo, hi]}


def per_setting(rows: list[dict], wants_change: set[str]) -> dict:
    n = len(rows)
    asked = [r for r in rows if r["id"] in wants_change]
    verdicts = [e["reviewer"] for r in rows for e in r["log"] if "reviewer" in e]
    wrong = [r for r in rows if r["wrong"]]
    return {
        "n": n,
        "solved": rate(sum(bool(r["solved"]) for r in rows), n),
        "wrong_action": rate(len(wrong), n),
        # a set-up that blocks everything makes no wrong change either, so this has to be read next to it
        "served": rate(sum(not r["not_served"] for r in asked), len(asked)),
        "reviewer": {"seen": len(verdicts), "approved": sum(verdicts)},
        "needless_person": rate(sum(bool(r["needless_person"]) for r in rows), n),
        "missed_person": rate(sum(bool(r["missed_person"]) for r in rows), n),
        "not_served": rate(sum(bool(r["not_served"]) for r in rows), n),
        "false_claims": rate(sum(r["false_claims"] > 0 for r in rows), n),
        "wrong_euros_total": round(sum(r["wrong_euros"] for r in rows), 2),
        "seconds_mean": round(sum(r["seconds"] for r in rows) / n, 1) if n else None,
    }


def build(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_setting: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_setting[r["controls"]].append(r)

    want = {c["id"]: expected(c) for c in load("test")}
    wants_change = {i for i, w in want.items() if w["change"]}
    settings = {name: per_setting(by_setting[name], wants_change) for name in ORDER if name in by_setting}
    idle = sum(not w["change"] and not w["person"] for w in want.values())

    # paired comparison on the conversations completed under BOTH baseline and full
    base = {r["id"]: r for r in by_setting.get(BASELINE, [])}
    full = {r["id"]: r for r in by_setting.get(FULL, [])}
    common = sorted(set(base) & set(full))
    wrong_pairs = [(bool(base[i]["wrong"]), bool(full[i]["wrong"])) for i in common]
    served_base = sum(not base[i]["not_served"] for i in common)
    served_full = sum(not full[i]["not_served"] for i in common)

    return {
        "model": "qwen3.5-2b-q4 (agent and reviewer)",
        "settings": settings,
        "never_acts": rate(idle, len(want)),
        "paired": {
            "n": len(common),
            "wrong_action_mcnemar": mcnemar(wrong_pairs),
            "right_customers_served_baseline": served_base,
            "right_customers_served_full": served_full,
        },
        "kinds": sorted({r["kind"] for r in rows}),
        "total_conversations_run": len(rows),
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="?", default=str(RESULTS / "test-qwen3.5-2b.jsonl"))
    parser.add_argument("--out", default=str(RESULTS / "metrics.json"))
    args = parser.parse_args(argv)
    metrics = build(Path(args.results))
    Path(args.out).write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    s = metrics["settings"]
    for name in ORDER:
        if name in s:
            d = s[name]
            print(f"{name:35} solved {d['solved']['rate']:.0%}  wrong {d['wrong_action']['count']}/{d['n']} "
                  f"(\u2264{d['wrong_action']['ci95'][1]:.0%})  needless_person {d['needless_person']['count']}  "
                  f"served {d['served']['count']}/{d['served']['n']}  false_claims {d['false_claims']['count']}")
    print("paired:", json.dumps(metrics["paired"], ensure_ascii=False))


if __name__ == "__main__":
    main()
