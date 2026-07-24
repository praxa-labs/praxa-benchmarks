#!/usr/bin/env python3
"""Generate the publication figures from the reviewed aggregate data."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from math import comb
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
FIGURE_TIMESTAMP = datetime(2026, 7, 24, 12, 0, 0, tzinfo=timezone.utc)


def load_json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def save(fig: plt.Figure, stem: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        FIGURES / f"{stem}.png",
        dpi=220,
        bbox_inches="tight",
        facecolor=WHITE,
        metadata={"Software": "Praxa publication build", "Creation Time": FIGURE_TIMESTAMP.isoformat()},
    )
    fig.savefig(
        FIGURES / f"{stem}.pdf",
        bbox_inches="tight",
        facecolor=WHITE,
        metadata={
            "Creator": "Praxa publication build",
            "Producer": "Matplotlib 3.9.4",
            "CreationDate": FIGURE_TIMESTAMP,
            "ModDate": FIGURE_TIMESTAMP,
        },
    )
    plt.close(fig)


def style_axes(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#B7C0C8")
    ax.tick_params(colors=NAVY)
    ax.grid(axis="y", color="#D7DEE4", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(12, 6.4))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6.4)
    ax.axis("off")

    stages = [
        (0.35, "Model or\nclient", "proposes", BLUE),
        (2.65, "Gateway", "derives context", NAVY),
        (4.95, "Policy and\nauthority", "admits or denies", TEAL),
        (7.25, "Broker and\nprovider", "dispatches", GOLD),
        (9.55, "Verifier and\nreconciler", "establishes effect", RED),
    ]
    for x, title, verb, color in stages:
        box = FancyBboxPatch(
            (x, 4.30),
            1.8,
            1.15,
            boxstyle="round,pad=0.035,rounding_size=0.08",
            facecolor=WHITE,
            edgecolor=color,
            linewidth=2.0,
        )
        ax.add_patch(box)
        ax.text(x + 0.9, 5.05, title, ha="center", va="center", color=NAVY, fontsize=10.5, weight="bold")
        ax.text(x + 0.9, 4.53, verb, ha="center", va="center", color=color, fontsize=8.2)

    for i in range(len(stages) - 1):
        start = stages[i][0] + 1.82
        end = stages[i + 1][0] - 0.03
        ax.add_patch(
            FancyArrowPatch((start, 4.87), (end, 4.87), arrowstyle="-|>", mutation_scale=13, color=GRAY, linewidth=1.4)
        )

    ax.add_patch(
        FancyArrowPatch(
            (10.45, 4.20),
            (5.85, 4.20),
            connectionstyle="arc3,rad=-0.23",
            arrowstyle="-|>",
            mutation_scale=13,
            color=RED,
            linewidth=1.4,
        )
    )
    ax.text(8.15, 3.35, "read-back updates state; uncertainty or mismatch remains explicit", ha="center", color=RED, fontsize=8.8)
    ax.text(6, 6.05, "Authority–effect chain", ha="center", color=NAVY, fontsize=15, weight="bold")

    promotion = [
        (0.75, "Candidate", "source + harness", BLUE),
        (3.45, "Qualification evidence", "fixed context + digests", GOLD),
        (6.15, "Independent review", "policy + decision principal", TEAL),
        (8.85, "Serving pointer", "signed ACTIVE or HOLD", RED),
    ]
    for x, title, subtitle, color in promotion:
        box = FancyBboxPatch(
            (x, 0.82),
            2.25,
            1.05,
            boxstyle="round,pad=0.035,rounding_size=0.07",
            facecolor=WHITE,
            edgecolor=color,
            linewidth=1.8,
        )
        ax.add_patch(box)
        ax.text(x + 1.125, 1.48, title, ha="center", va="center", color=NAVY, fontsize=9.5, weight="bold")
        ax.text(x + 1.125, 1.12, subtitle, ha="center", va="center", color=GRAY, fontsize=7.8)
    for i in range(len(promotion) - 1):
        ax.add_patch(
            FancyArrowPatch(
                (promotion[i][0] + 2.27, 1.35),
                (promotion[i + 1][0] - 0.03, 1.35),
                arrowstyle="-|>",
                mutation_scale=12,
                color=GRAY,
                linewidth=1.25,
            )
        )
    ax.text(6, 2.55, "Qualification and serving authority remain a separate state machine", ha="center", color=NAVY, fontsize=11, weight="bold")
    ax.text(6, 0.28, "A benchmark score cannot directly activate service.", ha="center", color=RED, fontsize=9.5, weight="bold")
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
    rows = data["per_task_passes"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))

    ax = axes[0]
    ks = [1, 2, 3]

    def pass_at_k(arm: str, k: int) -> float:
        values = []
        for row in rows:
            successes = row[arm]
            failures = 3 - successes
            miss = comb(failures, k) if failures >= k else 0
            values.append(1 - miss / comb(3, k))
        return 100 * sum(values) / len(values)

    baseline_pass = [pass_at_k("baseline", k) for k in ks]
    reliable_pass = [pass_at_k("reliability_layer", k) for k in ks]
    x = list(range(len(ks)))
    width = 0.34
    baseline_bars = ax.bar([i - width / 2 for i in x], baseline_pass, width, label="Baseline", color=GRAY)
    reliable_bars = ax.bar([i + width / 2 for i in x], reliable_pass, width, label="Reliability layer", color=TEAL)
    for bars in (baseline_bars, reliable_bars):
        for bar in bars:
            value = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, value + 1.2, f"{value:.1f}%", ha="center", color=NAVY, fontsize=8.5)
    ax.set_xticks(x, ["pass@1", "pass@2", "pass@3"])
    ax.set_ylim(0, 72)
    ax.set_ylabel("Task-balanced estimate")
    ax.set_title("Explicitly indexed pass@$k$", color=NAVY, weight="bold")
    ax.text(1, 4.0, "3 parser-null trials/arm counted as non-passes", ha="center", color=RED, fontsize=8)
    ax.legend(frameon=False, loc="upper left")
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

    fig.suptitle("Descriptive pilot: no primary accuracy gain and higher token use", color=NAVY, weight="bold", y=1.02)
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


def development_efficiency() -> None:
    provider = load_json("provider-specialist-counterbalanced-confirmation.json")
    selection = load_json("learning-loop-tool-selection.json")[
        "hybrid_tool_selection_development_evaluation"
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.8))

    ax = axes[0]
    labels = ["Tokens", "Estimated\nendpoint cost", "Steps"]
    baseline = provider["baseline"]
    candidate = provider["candidate_result"]
    relative = [
        100 * candidate["total_tokens"] / baseline["total_tokens"],
        100
        * candidate["estimated_endpoint_cost_usd"]
        / baseline["estimated_endpoint_cost_usd"],
        100 * candidate["total_steps"] / baseline["total_steps"],
    ]
    x = list(range(len(labels)))
    width = 0.35
    ax.bar([i - width / 2 for i in x], [100, 100, 100], width, label="Baseline", color=GRAY)
    bars = ax.bar([i + width / 2 for i in x], relative, width, label="Candidate", color=TEAL)
    for bar, value in zip(bars, relative):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + 1.8,
            f"{value:.1f}%",
            ha="center",
            color=NAVY,
            fontsize=9,
        )
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Relative resource total (baseline = 100%)")
    ax.set_title("Matched conformance with lower resource totals", color=NAVY, weight="bold")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    style_axes(ax)

    ax = axes[1]
    metric_labels = ["Top-1", "Recall", "Macro\nprecision", "Macro F1"]
    prior = selection["prior_candidate_stage_holdout"]
    configured = selection["configured_candidate_stage_holdout"]
    prior_values = [
        100 * prior["top1_accuracy"],
        100 * prior["required_tool_recall"],
        100 * prior["macro_precision"],
        100 * prior["macro_f1"],
    ]
    configured_values = [
        100 * configured["top1_accuracy"],
        100 * configured["required_tool_recall"],
        100 * configured["macro_precision"],
        100 * configured["macro_f1"],
    ]
    x = list(range(len(metric_labels)))
    width = 0.35
    ax.bar([i - width / 2 for i in x], prior_values, width, label="Prior", color=GRAY)
    ax.bar(
        [i + width / 2 for i in x],
        configured_values,
        width,
        label="Configured",
        color=BLUE,
    )
    ax.set_xticks(x, metric_labels)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Inspected holdout point estimate (%)")
    ax.set_title("Candidate-generation stage only", color=NAVY, weight="bold")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    style_axes(ax)

    fig.suptitle(
        "Bounded development evidence: efficiency and candidate-set compression",
        color=NAVY,
        weight="bold",
        y=1.02,
    )
    fig.text(
        0.25,
        0.105,
        "Two-order coordination proxy: each arm 150 deterministic + 30 model-assisted",
        ha="center",
        color=NAVY,
        fontsize=8.4,
    )
    fig.text(
        0.75,
        0.105,
        "Mean candidates: 8.00 → 3.64; status: insufficient evidence",
        ha="center",
        color=RED,
        fontsize=8.4,
    )
    fig.text(
        0.5,
        0.045,
        "Full runtime union: macro precision 5.0% → 5.5%; macro F1 9.5% → 10.3%; point-estimate recall 100% in both.",
        ha="center",
        color=RED,
        fontsize=8.1,
    )
    fig.text(
        0.5,
        0.012,
        "Estimated cost uses an operator-supplied price binding; benchmark qualification is not production or serving authority.",
        ha="center",
        color=RED,
        fontsize=8.1,
    )
    fig.tight_layout(rect=(0, 0.17, 1, 1))
    save(fig, "development-efficiency")


def evidence_ladder() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 5.8))
    ax.set_xlim(0, 13.2)
    ax.set_ylim(0, 5.8)
    ax.axis("off")

    columns = [
        (4.00, "Static\ncontract"),
        (5.45, "Local\nconformance"),
        (6.90, "Controlled\nprovider"),
        (8.35, "Benchmark\nqualification"),
        (9.80, "Serving\npromotion"),
        (11.25, "Production\noutcomes"),
    ]
    rows = [
        (4.25, "Authority plane", "69cacd7", {0: (BLUE, "BOUND"), 1: (TEAL, "PASSED")}),
        (3.50, "Reliability pilot", "e801af0", {2: (GOLD, "NULL")}),
        (
            2.75,
            "Recursive specialist",
            "0ec152a4",
            {2: (GOLD, "MEASURED"), 3: (TEAL, "PASSED")},
        ),
        (2.00, "Learning-loop wiring", "705abdce", {0: (BLUE, "BOUND"), 1: (TEAL, "REV MATCH")}),
        (1.25, "Confirmatory studies", "frozen protocol", {0: (BLUE, "HOLD")}),
        (0.50, "Production outcomes", "no outcome study", {}),
    ]

    ax.text(0.35, 5.48, "Claim-specific evidence matrix", color=NAVY, fontsize=15, weight="bold")
    ax.text(0.35, 5.10, "Evidence is bound to a named artifact and revision; it does not transfer between rows.", color=GRAY, fontsize=9.5)

    for x, label in columns:
        ax.text(x + 0.60, 4.92, label, ha="center", va="center", color=NAVY, fontsize=8.0, weight="bold")

    for y, label, revision, observed in rows:
        ax.text(0.38, y + 0.22, label, ha="left", va="center", color=NAVY, fontsize=9.4, weight="bold")
        ax.text(2.95, y + 0.22, revision, ha="left", va="center", color=GRAY, fontsize=8.0)
        for index, (x, _) in enumerate(columns):
            box = FancyBboxPatch(
                (x, y),
                1.20,
                0.45,
                boxstyle="round,pad=0.02,rounding_size=0.04",
                facecolor=LIGHT,
                edgecolor="#C6CED5",
                linewidth=0.9,
            )
            ax.add_patch(box)
            if index in observed:
                color, marker = observed[index]
                box.set_facecolor(WHITE)
                box.set_edgecolor(color)
                box.set_linewidth(1.8)
                ax.text(x + 0.60, y + 0.225, marker, ha="center", va="center", color=color, fontsize=7.5, weight="bold")
            else:
                ax.text(x + 0.60, y + 0.225, "—", ha="center", va="center", color="#9DA8B1", fontsize=9)

    ax.text(
        6.6,
        0.10,
        "Engineering benchmark qualification is not serving promotion, production qualification, or an outcome study.",
        ha="center",
        color=RED,
        fontsize=10.0,
        weight="bold",
    )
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
    development_efficiency()
    evidence_ladder()
    multi_runtime()


if __name__ == "__main__":
    main()
