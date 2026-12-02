"""Rebuild every benchmark figure from the CSVs in benchmarks/data.

    pip install matplotlib
    python benchmarks/make_figures.py

Writes light and dark PNGs to docs/benchmarks/ (the README picks one with <picture>).
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import NullFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks" / "data"
OUT = ROOT / "docs" / "benchmarks"

# Validated categorical slots 1-3 (pass all-pairs colour-vision checks in both modes),
# one sequential blue ramp, recessive chrome. Text never uses series colours.
THEMES = {
    "light": dict(surface="#ffffff", text="#191919", muted="#666666", grid="#e6e6e6",
                  series={"1 Mac": "#257de0", "2 Macs": "#f47230", "Cloud API": "#00b894"},
                  seq=["#f4f8fd", "#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#0f4a96"]),
    "dark": dict(surface="#191919", text="#efefef", muted="#9c9c9c", grid="#2e2e2e",
                 series={"1 Mac": "#338ced", "2 Macs": "#e76624", "Cloud API": "#00a888"},
                 seq=["#222a35", "#0f4a96", "#1b64be", "#338ced", "#6aabf1", "#b6d5f8"]),
}
DEPLOY_ORDER = ["1 Mac", "2 Macs", "Cloud API"]
ERROR_TYPES = [
    ("numeric_inconsistency", "Numeric inconsistency"),
    ("stat_misinterpretation", "Statistical misinterpretation"),
    ("sample_size_inconsistency", "Sample-size mismatch"),
    ("causal_overclaim", "Causal overclaim"),
    ("method_flaw", "Methodological flaw"),
    ("formula_or_definition_error", "Wrong formula / definition"),
    ("internal_contradiction", "Internal contradiction"),
    ("citation_problem", "Impossible citation"),
]


def wilson(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion p observed over n trials."""
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def load():
    runs = list(csv.DictReader(open(DATA / "review_runs.csv")))
    det = list(csv.DictReader(open(DATA / "seeded_error_detection.csv")))
    parsers = list(csv.DictReader(open(DATA / "parser_benchmark.csv")))
    models: dict[str, dict] = {}
    for r in runs:
        m = models.setdefault(r["model"], dict(deployment=r["deployment"], score=0.0, n=0, fc=0, mins=[], pre=0))
        m["score"] += float(r["detection_score"])
        m["n"] += int(r["seeded_errors"])
        m["fc"] += int(r["false_claims"])
        m["pre"] += int(r["preexisting_found"])
        m["mins"].append(float(r["minutes"]))
    for m in models.values():
        m["rate"] = m["score"] / m["n"]
        m["lo"], m["hi"] = wilson(m["rate"], m["n"])
        m["fc_per_review"] = m["fc"] / len(m["mins"])
        m["min_per_paper"] = sum(m["mins"]) / len(m["mins"])
    by_type: dict[tuple[str, str], list[float]] = defaultdict(list)
    for d in det:
        by_type[(d["model"], d["error_type"])].append({"yes": 1.0, "partial": 0.5}.get(d["detected"], 0.0))
    return models, by_type, parsers


def style(ax, t):
    ax.set_facecolor(t["surface"])
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(t["grid"])
    ax.tick_params(colors=t["muted"], labelsize=9, length=0)
    ax.xaxis.label.set_color(t["muted"])
    ax.yaxis.label.set_color(t["muted"])


def fig_detection(models, t, path):
    order = sorted(models, key=lambda k: models[k]["rate"])
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=t["surface"])
    style(ax, t)
    ax.grid(axis="x", color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    for i, k in enumerate(order):
        m = models[k]
        c = t["series"][m["deployment"]]
        ax.barh(i, m["rate"] * 100, height=0.56, color=c, edgecolor=t["surface"], linewidth=2)
        ax.plot([m["lo"] * 100, m["hi"] * 100], [i, i], color=t["text"], linewidth=1.2, alpha=0.55)
        ax.text(m["hi"] * 100 + 1.2, i, f"{m['rate'] * 100:.0f}%", va="center", fontsize=9, color=t["text"])
    ax.set_yticks(range(len(order)), order, color=t["text"])
    ax.set_xlim(0, 108)
    ax.set_xlabel("Seeded errors detected (%), 95% Wilson interval, n = 32 per model")
    handles = [plt.Rectangle((0, 0), 1, 1, color=t["series"][d]) for d in DEPLOY_ORDER]
    leg = ax.legend(handles, DEPLOY_ORDER, loc="lower right", frameon=False, fontsize=9)
    for txt in leg.get_texts():
        txt.set_color(t["text"])
    ax.set_title("Detection of seeded manuscript errors (Deep review)", loc="left", color=t["text"],
                 fontsize=12, fontweight="semibold", pad=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=t["surface"])
    plt.close(fig)


def fig_tradeoff(models, t, path):
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=t["surface"])
    style(ax, t)
    ax.grid(color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    nudge = {"Meta Muse Glimmer 30B": (8, -12), "Gemma 4 31B": (8, -4), "Qwen3.5-122B-A10B": (8, 6),
             "MiniMax M2.7": (-8, -14), "gpt-oss-120b": (-8, 8), "Qwen3.8-27B": (-8, 8)}
    for k, m in models.items():
        c = t["series"][m["deployment"]]
        ax.scatter(m["min_per_paper"], m["rate"] * 100, s=90, color=c, edgecolor=t["surface"], linewidth=2, zorder=3)
        dx, dy = nudge.get(k, (8, 4))
        ax.annotate(f"{k} · {m['fc']} false claims", (m["min_per_paper"], m["rate"] * 100),
                    xytext=(dx, dy), textcoords="offset points", fontsize=8.5, color=t["text"],
                    ha="right" if dx < 0 else "left")
    ax.set_xscale("log")
    ax.set_xticks([2, 5, 10, 20, 40], ["2", "5", "10", "20", "40"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(1.6, 80)
    ax.set_ylim(45, 102)
    ax.set_xlabel("Minutes per Deep review (log scale)")
    ax.set_ylabel("Seeded errors detected (%)")
    handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=t["series"][d]) for d in DEPLOY_ORDER]
    leg = ax.legend(handles, DEPLOY_ORDER, loc="lower left", frameon=False, fontsize=9)
    for txt in leg.get_texts():
        txt.set_color(t["text"])
    ax.set_title("Accuracy versus review time", loc="left", color=t["text"], fontsize=12,
                 fontweight="semibold", pad=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=t["surface"])
    plt.close(fig)


def fig_heatmap(models, by_type, t, path):
    order = sorted(models, key=lambda k: -models[k]["rate"])
    grid = [[sum(by_type[(m, et)]) / len(by_type[(m, et)]) * 100 for m in order] for et, _ in ERROR_TYPES]
    cmap = LinearSegmentedColormap.from_list("seq", t["seq"])
    fig, ax = plt.subplots(figsize=(9, 4.6), facecolor=t["surface"])
    style(ax, t)
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=100, aspect="auto")
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            light_cell = (v < 55) if t["surface"] == "#ffffff" else (v >= 70)
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8.5,
                    color="#191919" if light_cell else "#ffffff")
    ax.set_xticks(range(len(order)), [o.replace("Meta ", "").replace("-A10B", "") for o in order],
                  rotation=25, ha="right", color=t["text"])
    ax.set_yticks(range(len(ERROR_TYPES)), [lbl for _, lbl in ERROR_TYPES], color=t["text"])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Detection rate (%) by seeded error type (4 papers per cell)", loc="left", color=t["text"],
                 fontsize=12, fontweight="semibold", pad=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=t["surface"])
    plt.close(fig)


def fig_parsers(parsers, t, path):
    names = [p["parser"] for p in parsers]
    eq = [int(p["display_equations_correct"]) for p in parsers]
    tab = [int(p["tables_correct"]) for p in parsers]
    spp = [float(p["seconds_per_page"]) for p in parsers]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), facecolor=t["surface"], sharey=True,
                             gridspec_kw=dict(width_ratios=[1.2, 0.9, 1.2]))
    c = t["series"]["1 Mac"]
    panels = [(axes[0], eq, 7, "Display equations exact (of 7)"),
              (axes[1], tab, 2, "Tables structurally correct (of 2)"),
              (axes[2], spp, None, "Seconds per page (log scale)")]
    for ax, vals, top, title in panels:
        style(ax, t)
        ax.grid(axis="x", color=t["grid"], linewidth=0.8)
        ax.set_axisbelow(True)
        ax.barh(range(len(names)), vals, height=0.56, color=c, edgecolor=t["surface"], linewidth=2)
        for i, v in enumerate(vals):
            ax.text(v * (1.12 if top is None else 1) + (0 if top is None else top * 0.03), i,
                    f"{v:g}", va="center", fontsize=8.5, color=t["text"])
        if top is None:
            ax.set_xscale("log")
            ax.set_xlim(0.5, 200)
            ax.set_xticks([1, 10, 100], ["1", "10", "100"])
            ax.xaxis.set_minor_formatter(NullFormatter())
        else:
            ax.set_xlim(0, top * 1.18)
            ax.set_xticks(range(0, top + 1, 1 if top <= 2 else 1))
        ax.set_title(title, loc="left", color=t["text"], fontsize=10, pad=8)
        ax.invert_yaxis() if ax is axes[0] else None
    axes[0].set_yticks(range(len(names)), names, color=t["text"])
    fig.suptitle("PDF parsers on 4 manuscript pages (Apple M5 Ultra)", x=0.01, ha="left", color=t["text"],
                 fontsize=12, fontweight="semibold")
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=t["surface"])
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    models, by_type, parsers = load()
    for mode, t in THEMES.items():
        fig_detection(models, t, OUT / f"detection-{mode}.png")
        fig_tradeoff(models, t, OUT / f"tradeoff-{mode}.png")
        fig_heatmap(models, by_type, t, OUT / f"error-types-{mode}.png")
        fig_parsers(parsers, t, OUT / f"parsers-{mode}.png")
    for k, m in sorted(models.items(), key=lambda kv: -kv[1]["rate"]):
        print(f"{k:24s} {m['rate'] * 100:5.1f}%  CI [{m['lo'] * 100:4.1f}, {m['hi'] * 100:4.1f}]  "
              f"FC/review {m['fc_per_review']:.2f}  {m['min_per_paper']:.1f} min  pre-existing {m['pre']}/12")


if __name__ == "__main__":
    main()
