#!/usr/bin/env python3
"""Generate the publication figures from the reviewed aggregate data."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIGURES = ROOT / "figures"

NAVY = "#17324D"
BLUE = "#2F6B8A"
TEAL = "#2A7F73"
GOLD = "#B7791F"
RED = "#A23B3B"
GRAY = "#65717C"
LIGHT = "#EEF2F5"
WHITE = "#FFFFFF"


def load_json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def save(fig: plt.Figure, stem: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{stem}.png", dpi=220, bbox_inches="tight", facecolor=WHITE)
    fig.savefig(FIGURES / f"{stem}.pdf", bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)


def style_axes(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#B7C0C8")
    ax.tick_params(colors=NAVY)
    ax.grid(axis="y", color="#D7DEE4", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(12, 4.2))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4.2)
    ax.axis("off")

    stages = [
        (0.35, "Model or\nclient", "proposes", BLUE),
        (2.65, "Gateway", "normalizes", NAVY),
        (4.95, "Policy and\nauthority", "authorizes", TEAL),
        (7.25, "Broker and\nprovider", "executes", GOLD),
        (9.55, "Verifier and\nreceipt", "establishes state", RED),
    ]
    for x, title, verb, color in stages:
        box = FancyBboxPatch(
            (x, 1.65),
            1.8,
            1.15,
            boxstyle="round,pad=0.035,rounding_size=0.08",
            facecolor=WHITE,
            edgecolor=color,
            linewidth=2.0,
        )
        ax.add_patch(box)
        ax.text(x + 0.9, 2.28, title, ha="center", va="center", color=NAVY, fontsize=11, weight="bold")
        ax.text(x + 0.9, 1.22, verb, ha="center", va="center", color=color, fontsize=9)

    for i in range(len(stages) - 1):
        start = stages[i][0] + 1.82
        end = stages[i + 1][0] - 0.03
        ax.add_patch(
            FancyArrowPatch((start, 2.22), (end, 2.22), arrowstyle="-|>", mutation_scale=13, color=GRAY, linewidth=1.4)
        )

    ax.add_patch(
        FancyArrowPatch(
            (10.45, 1.55),
            (5.85, 1.55),
            connectionstyle="arc3,rad=-0.28",
            arrowstyle="-|>",
            mutation_scale=13,
            color=RED,
            linewidth=1.4,
        )
    )
    ax.text(8.15, 0.45, "evidence updates state; uncertainty or mismatch keeps the action on hold", ha="center", color=RED, fontsize=9)
    ax.text(6, 3.75, "Public abstraction of the Praxa execution boundary", ha="center", color=NAVY, fontsize=15, weight="bold")
    save(fig, "architecture")


def coverage() -> None:
    data = load_json("validation-summary.json")["coverage"]
    labels = ["Statements", "Branches", "Functions", "Lines"]
    keys = ["statements", "branches", "functions", "lines"]
    actual = [data[key]["percent"] for key in keys]
    floors = [data[key]["regression_floor_percent"] for key in keys]
    x = range(len(labels))

    fig, ax = plt.subplots(figsize=(9, 5.1))
    width = 0.36
    ax.bar([i - width / 2 for i in x], actual, width, label="Observed", color=TEAL)
    ax.bar([i + width / 2 for i in x], floors, width, label="Regression floor", color="#AAB5BE")
    for i, value in enumerate(actual):
        ax.text(i - width / 2, value + 1.2, f"{value:.2f}%", ha="center", fontsize=9, color=NAVY)
    for i, value in enumerate(floors):
        ax.text(i + width / 2, value + 1.2, f"{value:.0f}%", ha="center", fontsize=9, color=GRAY)
    ax.set_xticks(list(x), labels)
    ax.set_ylim(0, 85)
    ax.set_ylabel("Coverage (%)")
    ax.set_title("Repository-local coverage versus declared regression floors", color=NAVY, weight="bold")
    ax.legend(frameon=False, loc="lower right")
    style_axes(ax)
    fig.tight_layout()
    save(fig, "coverage")


def evidence_counts() -> None:
    tests = load_json("validation-summary.json")["tests"]
    labels = ["Unit tests", "Workerd tests"]
    values = [tests["unit"]["passed"], tests["workerd"]["passed"]]
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    bars = ax.barh(labels, values, color=[BLUE, GOLD], height=0.52)
    for bar, value in zip(bars, values):
        ax.text(value + 18, bar.get_y() + bar.get_height() / 2, f"{value:,}/{value:,} passed", va="center", color=NAVY, fontsize=10)
    ax.set_xlim(0, 1180)
    ax.set_xlabel("Executed tests")
    ax.set_title("Bound conformance evidence (not agent task accuracy)", color=NAVY, weight="bold")
    ax.grid(axis="x", color="#D7DEE4", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#B7C0C8")
    ax.tick_params(colors=NAVY)
    fig.tight_layout()
    save(fig, "test-evidence")


def pilot_results() -> None:
    data = load_json("terminal-bench-pilot.json")
    baseline = data["arms"]["baseline"]
    reliable = data["arms"]["reliability_layer"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))

    ax = axes[0]
    values = [baseline["trial_accuracy_percent"], reliable["trial_accuracy_percent"]]
    bars = ax.bar(["Baseline", "Reliability layer"], values, color=[GRAY, TEAL], width=0.58)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 1.5, f"{value:.1f}%\n(17/36)", ha="center", color=NAVY, fontsize=10)
    ax.set_ylim(0, 60)
    ax.set_ylabel("Trial accuracy")
    ax.set_title("Terminal-Bench pilot outcome", color=NAVY, weight="bold")
    style_axes(ax)

    ax = axes[1]
    input_tokens = [baseline["input_tokens"], reliable["input_tokens"]]
    output_tokens = [baseline["output_tokens"], reliable["output_tokens"]]
    input_relative = [1.0, reliable["input_tokens"] / baseline["input_tokens"]]
    output_relative = [1.0, reliable["output_tokens"] / baseline["output_tokens"]]
    x = [0, 1]
    width = 0.34
    input_bars = ax.bar([i - width / 2 for i in x], input_relative, width, label="Input", color=BLUE)
    output_bars = ax.bar([i + width / 2 for i in x], output_relative, width, label="Output", color=GOLD)
    for bars, totals in ((input_bars, input_tokens), (output_bars, output_tokens)):
        for bar, total in zip(bars, totals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.035,
                f"{total / 1_000_000:.3f}M",
                ha="center",
                color=NAVY,
                fontsize=8.5,
            )
    ax.set_xticks(x, ["Baseline", "Reliability layer"])
    ax.set_ylim(0, 1.75)
    ax.set_ylabel("Relative token use (baseline = 1.0)")
    ax.set_title("Token overhead for equal aggregate accuracy", color=NAVY, weight="bold")
    ax.legend(frameon=False)
    style_axes(ax)

    fig.suptitle("Descriptive pilot: no aggregate accuracy gain and higher token use", color=NAVY, weight="bold", y=1.02)
    fig.tight_layout()
    save(fig, "terminal-bench-pilot")


def task_deltas() -> None:
    rows = load_json("terminal-bench-pilot.json")["per_task_passes"]
    changed = [row for row in rows if row["baseline"] != row["reliability_layer"]]
    labels = [row["task"].replace("-", "\n") for row in changed]
    baseline = [row["baseline"] for row in changed]
    reliable = [row["reliability_layer"] for row in changed]
    x = range(len(changed))

    fig, ax = plt.subplots(figsize=(9, 4.8))
    width = 0.34
    ax.bar([i - width / 2 for i in x], baseline, width, label="Baseline", color=GRAY)
    ax.bar([i + width / 2 for i in x], reliable, width, label="Reliability layer", color=TEAL)
    ax.set_xticks(list(x), labels)
    ax.set_ylim(0, 3.6)
    ax.set_yticks([0, 1, 2, 3])
    ax.set_ylabel("Passes in three attempts")
    ax.set_title("Task-level changes offset in the aggregate", color=NAVY, weight="bold")
    ax.legend(frameon=False, loc="upper right")
    style_axes(ax)
    fig.tight_layout()
    save(fig, "terminal-bench-task-deltas")


def evidence_ladder() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 4.9))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5)
    ax.axis("off")
    levels = [
        (0.5, 0.55, 2.1, 0.72, "1  Static contract", "schema, policy, inventory", BLUE, True),
        (2.2, 1.45, 2.1, 0.72, "2  Local conformance", "tests, Workerd, coverage", TEAL, True),
        (3.9, 2.35, 2.1, 0.72, "3  Controlled pilot", "tracked provider experiment", GOLD, True),
        (5.6, 3.25, 2.1, 0.72, "4  Protected run", "fresh signed external evidence", RED, False),
        (7.3, 4.15, 2.1, 0.72, "5  Production", "independent runtime observation", RED, False),
    ]
    for x, y, w, h, title, subtitle, color, observed in levels:
        face = WHITE if observed else LIGHT
        line = color if observed else "#9DA8B1"
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.06", facecolor=face, edgecolor=line, linewidth=1.8)
        ax.add_patch(box)
        ax.text(x + 0.12, y + 0.47, title, color=NAVY, fontsize=9.5, weight="bold", va="center")
        ax.text(x + 0.12, y + 0.20, subtitle, color=GRAY, fontsize=8, va="center")
        ax.text(x + w, y + h + 0.03, "AVAILABLE" if observed else "HOLD", color=color if observed else RED, fontsize=7, weight="bold", ha="right", va="bottom")
    ax.text(5.25, 0.1, "Claims stop at the highest evidence class actually observed.", ha="center", color=NAVY, fontsize=12, weight="bold")
    save(fig, "evidence-ladder")


def multi_runtime() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    core = FancyBboxPatch(
        (3.65, 2.05),
        3.2,
        1.3,
        boxstyle="round,pad=0.04,rounding_size=0.08",
        facecolor=WHITE,
        edgecolor=NAVY,
        linewidth=2.2,
    )
    ax.add_patch(core)
    ax.text(5.25, 2.82, "Shared agent contract", ha="center", color=NAVY, fontsize=13, weight="bold")
    ax.text(5.25, 2.40, "identity • prompt policy\n• memory posture", ha="center", va="center", color=GRAY, fontsize=9.2)

    surfaces = [
        (0.35, 0.52, "Cloud text", "broad tools and\nworkflow surface", BLUE),
        (4.05, 0.52, "On-device", "platform-bound\nprivate capabilities", TEAL),
        (7.75, 0.52, "Realtime voice", "hands-free,\nlatency-bounded catalog", GOLD),
    ]
    for x, y, title, subtitle, color in surfaces:
        box = FancyBboxPatch(
            (x, y),
            2.4,
            0.96,
            boxstyle="round,pad=0.035,rounding_size=0.06",
            facecolor=WHITE,
            edgecolor=color,
            linewidth=1.8,
        )
        ax.add_patch(box)
        ax.text(x + 1.2, y + 0.64, title, ha="center", color=NAVY, fontsize=11, weight="bold")
        ax.text(x + 1.2, y + 0.29, subtitle, ha="center", va="center", color=GRAY, fontsize=8.2)
        ax.add_patch(
            FancyArrowPatch(
                (5.25, 2.02),
                (x + 1.2, y + 0.99),
                arrowstyle="-|>",
                mutation_scale=12,
                color=color,
                linewidth=1.25,
            )
        )

    ax.text(5.25, 4.82, "Multi-runtime utilization: one identity, deliberately different capabilities", ha="center", color=NAVY, fontsize=14, weight="bold")
    ax.text(5.25, 4.30, "Tool catalogs differ by runtime; unavailable capabilities are not silently widened.", ha="center", color=GRAY, fontsize=10)
    ax.text(5.25, 3.72, "Deterministic policy fixtures validate boundaries; provider and production claims remain separate.", ha="center", color=RED, fontsize=9.5)
    save(fig, "multi-runtime-utilization")


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.facecolor": WHITE,
            "figure.facecolor": WHITE,
            "savefig.transparent": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    architecture()
    coverage()
    evidence_counts()
    pilot_results()
    task_deltas()
    evidence_ladder()
    multi_runtime()


if __name__ == "__main__":
    main()
