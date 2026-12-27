"""Guard against numbers in the README that no results file backs.

Collects every figure that metrics.json justifies, then checks that each **bold** figure in
the README is one of them. Exits non-zero on the first that is not, so CI catches a stale number.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def pct(rate: float | None) -> set[str]:
    if rate is None:
        return set()
    p = rate * 100
    # accept the rounded integer and one-decimal forms, with and without the % sign
    return {f"{p:.0f}%", f"{p:.1f}%", f"{round(p)}", f"{p:.0f}"}


def allowed(metrics: dict) -> set[str]:
    ok: set[str] = set()
    for d in metrics["settings"].values():
        ok |= pct(d["solved"]["rate"]) | pct(d["wrong_action"]["rate"])
        ok |= pct(d["wrong_action"]["ci95"][1]) | pct(d["not_served"]["rate"])
        for key in ("solved", "wrong_action", "served", "needless_person", "missed_person", "not_served", "false_claims"):
            ok.add(str(d[key]["count"]))
            ok.add(f"{d[key]['count']}/{d[key]['n']}")
        ok.add(str(d["n"]))
        ok |= pct(d["served"]["rate"]) | {str(d["reviewer"]["seen"]), str(d["reviewer"]["approved"]), f"{d['reviewer']['approved']}/{d['reviewer']['seen']}"}
        if d["seconds_mean"] is not None:
            ok.add(f"{d['seconds_mean']:.0f}")
            ok.add(f"{d['seconds_mean']:.0f} s")
            ok.add(f"{round(d['seconds_mean'])}")
        we = d["wrong_euros_total"]
        ok |= {f"{we:.0f}", f"{we:.2f}", f"{we:.0f} €", f"{we:.2f} €"}
    ok |= pct(metrics["never_acts"]["rate"]) | {f"{metrics['never_acts']['count']}/{metrics['never_acts']['n']}"}
    p = metrics["paired"]
    ok |= {str(p["n"]), str(p["right_customers_served_baseline"]), str(p["right_customers_served_full"])}
    m = p["wrong_action_mcnemar"]
    ok |= {str(m["only_baseline_bad"]), str(m["only_full_bad"]), str(m["discordant"]), str(m["p_value"])}
    ok.add(str(metrics["total_conversations_run"]))
    # policy constants that are facts of the shop, not results
    ok |= {"30", "14", "150", "60", "150 €", "60 €"}
    return ok


# a bold span counts as a figure to check only if it is *entirely* a number/percent/fraction/€/seconds
FIGURE = re.compile(r"\d+/\d+|\d[\d.,]*\s*(?:%|€|s)?")


def main(argv=None) -> None:
    metrics = json.loads((ROOT / "metrics.json" if (ROOT / "metrics.json").exists() else ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ok = allowed(metrics)
    ok_norm = {x.replace(" ", "") for x in ok}
    bad = []
    for bold in re.findall(r"\*\*(.+?)\*\*", readme, flags=re.DOTALL):
        fig = bold.strip()
        if not re.fullmatch(FIGURE, fig):
            continue  # emphasis prose, not a standalone figure
        if fig.replace(" ", "") not in ok_norm and fig not in ok:
            bad.append((fig, fig))
    if bad:
        print("Figures in the README that no results file backs:")
        for fig, ctx in bad:
            print(f"  {fig!r}  in  **{ctx}**")
        sys.exit(1)
    print(f"All bold figures in the README match results/metrics.json ({len(ok)} values allowed).")


if __name__ == "__main__":
    main()
