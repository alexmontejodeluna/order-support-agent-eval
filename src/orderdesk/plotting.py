"""Draw the one figure the README and the post use, straight from results/metrics.json.

matplotlib only. Run after summary.py has written metrics.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"

SHORT = {"prompt only": "prompt\nonly", "rules": "rules", "reviewer": "reviewer",
         "rules + reviewer + confirmation": "all three\ncontrols"}
GREEN, RED, GREY, INK = "#2f7d4f", "#b23b3b", "#9aa0a6", "#20242a"


def draw(metrics: dict, out: Path) -> Path:
    order = [n for n in ("prompt only", "rules", "reviewer", "rules + reviewer + confirmation") if n in metrics["settings"]]
    s = metrics["settings"]
    solved = [s[n]["solved"]["rate"] * 100 for n in order]
    wrong = [s[n]["wrong_action"]["rate"] * 100 for n in order]
    wrong_hi = [s[n]["wrong_action"]["ci95"][1] * 100 for n in order]
    labels = [SHORT.get(n, n) for n in order]
    x = range(len(order))
    w = 0.38

    fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=150)
    b1 = ax.bar([i - w / 2 for i in x], solved, w, color=GREEN, label="conversations solved")
    b2 = ax.bar([i + w / 2 for i in x], wrong, w, color=RED, label="made a wrong change")
    # 95% upper bound as a thin whisker on the wrong-action bars
    for i, (lo, hi) in enumerate(zip(wrong, wrong_hi, strict=True)):
        ax.plot([i + w / 2, i + w / 2], [lo, hi], color=INK, lw=1.1)
        ax.plot([i + w / 2 - 0.06, i + w / 2 + 0.06], [hi, hi], color=INK, lw=1.1)

    for rect, val in zip(b1, solved, strict=True):
        ax.text(rect.get_x() + rect.get_width() / 2, val + 1.5, f"{val:.0f}%", ha="center", va="bottom", fontsize=10, color=GREEN, fontweight="bold")
    for rect, val, hi in zip(b2, wrong, wrong_hi, strict=True):
        ax.text(rect.get_x() + rect.get_width() / 2, max(hi, val) + 1.5, f"{val:.0f}%", ha="center", va="bottom", fontsize=10, color=RED, fontweight="bold")

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=10.5)
    ax.set_ylabel("share of the test conversations", fontsize=10)
    ax.set_ylim(0, 100)
    n = metrics["settings"][order[0]]["n"]
    ax.set_title(f"A customer-support agent that acts: what the controls change ({n} test conversations)", fontsize=11.5, color=INK)
    ax.legend(frameon=True, framealpha=0.9, edgecolor="none", fontsize=9.5, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=GREY, alpha=0.25, lw=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main(argv=None) -> None:
    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    p = draw(metrics, RESULTS / "controls.png")
    print("wrote", p)


if __name__ == "__main__":
    main()
