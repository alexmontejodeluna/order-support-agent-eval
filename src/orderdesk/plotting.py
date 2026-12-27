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
    solved = [s[n]["served"]["rate"] * 100 for n in order]
    wrong = [s[n]["wrong_action"]["rate"] * 100 for n in order]
    wrong_hi = [s[n]["wrong_action"]["ci95"][1] * 100 for n in order]
    labels = [SHORT.get(n, n) for n in order]
    x = range(len(order))
    w = 0.38

    fig, ax = plt.subplots(figsize=(8.2, 4.6), dpi=150)
    b1 = ax.bar([i - w / 2 for i in x], solved, w, color=GREEN, label="valid requests served")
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
    ax.set_ylabel("%", fontsize=10)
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


NAVY, TAPE, SOFT = "#14213d", "#f2c230", "#53607a"
# where the name goes, so that no two of them touch: (points to the right, points up, side)
PLACES = {"default": (9, 0, "left")}


def draw_checks(metrics: dict, out: Path, places: dict | None = None) -> Path:
    """Wrong changes stopped against right changes blocked. A check that says the same to everything is on the diagonal."""
    from .report import label

    checks = metrics["changes"]["checks"]
    shown = [k for k in checks if not k.startswith("evidence + ")] + ["evidence + intent 4B"]
    fig, ax = plt.subplots(figsize=(9.6, 5.6), dpi=150)
    ax.plot([0, 100], [0, 100], color=SOFT, lw=1, ls=(0, (4, 5)))
    for k in shown:
        x, y = checks[k]["blocked"]["rate"] * 100, checks[k]["stopped"]["rate"] * 100
        ax.scatter(x, y, s=95, color=TAPE if k.startswith("evidence") else "white", edgecolor=NAVY, linewidth=2, zorder=3)
        dx, dy, side = (places or {}).get(k, PLACES["default"])
        ax.annotate(label(k), (x, y), xytext=(dx, dy), textcoords="offset points", ha=side, va="center", fontsize=10.5, color=NAVY, zorder=2,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    ax.set_xlim(-4, 108)
    ax.set_ylim(-5, 107)
    ticks = range(0, 101, 25)
    ax.set_xticks(ticks, [f"{t}%" for t in ticks])
    ax.set_yticks(ticks, [f"{t}%" for t in ticks])
    ax.set_xlabel(f"right changes blocked, of {metrics['changes']['right']}", color=SOFT, fontsize=10.5)
    ax.set_ylabel(f"wrong changes stopped, of {metrics['changes']['wrong']}", color=SOFT, fontsize=10.5)
    ax.tick_params(length=0, colors=SOFT)
    ax.spines[:].set_visible(False)
    ax.grid(color="#dfe5ea", lw=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def main(argv=None) -> None:
    metrics = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))
    print("wrote", draw(metrics, RESULTS / "controls.png"))
    second = json.loads((RESULTS / "second-metrics.json").read_text(encoding="utf-8"))
    print("wrote", draw_checks(second, RESULTS / "checks.png", json.loads((ROOT / "data_spec" / "label_places.json").read_text())))


if __name__ == "__main__":
    main()
