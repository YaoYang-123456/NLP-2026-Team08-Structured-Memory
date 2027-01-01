#!/usr/bin/env python3
"""Generate publication-quality vector figures for the NLP Team 08 course report.

All numeric values are read directly from `reports/course/results/summary.csv`
and the frozen seven-session build records so figures stay strictly synchronized
with the report tables.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MultipleLocator
import numpy as np

# Journal of Software (jos.cls) exact textwidth: 184 - 2*14.5 = 155 mm = 6.10 in.
FIG_WIDTH = 5.95

# Restrained academic palette (aligned with academic-plotting & data-mining reports)
BLUE = "#2166AC"       # Primary / event extraction / full-synthesis baseline
LIGHT_BLUE = "#B4CEE6" # Cross-event synthesis build segment
HATCH_BLUE = "#4C759A" # Subtle hatch stroke for synthesis segment
TEAL = "#2A9D8F"       # Independent event retrieval / QA inference
RED = "#B2182B"        # Accent / crossover & deficit region
INK = "#222222"        # Soft charcoal ink
SPINE = "#333333"      # Muted axis spine
GREY = "#7A828A"       # Secondary annotation / reference line
PALE_BLUE = "#EDF3F9"  # Baseline node fill
PALE_TEAL = "#EBF6F4"  # Proposed independent-event node fill
PALE_NEUTRAL = "#F5F6F8"
NEUTRAL_EDGE = "#5B6770"

# Frozen 7-session memory construction records (from phase2-heldout-results-20270101.md)
BUILD_EVENT_CALLS = 362
BUILD_EVENT_IN = 944_439
BUILD_SYN_CALLS = 181
BUILD_SYN_IN = 599_862

HERE = Path(__file__).resolve().parent
RESULTS_CSV = HERE.parent / "results" / "summary.csv"


def _pick_fonts() -> tuple[list[str], list[str]]:
    """Return `(regular_fonts, heading_fonts)` with Times New Roman for ASCII and CJK fallback."""
    installed = {f.name for f in fm.fontManager.ttflist}
    latin_serif = [f for f in ("Times New Roman", "Liberation Serif", "DejaVu Serif") if f in installed][:1]
    cjk_serif = [f for f in ("SimSun", "AR PL New Sung", "Source Han Serif CN") if f in installed][:1]
    cjk_hei = [f for f in ("SimHei", "Microsoft YaHei", "Source Han Sans CN") if f in installed][:1]
    if not cjk_serif:
        raise RuntimeError("No CJK serif font found for Chinese academic figures.")
    regular = latin_serif + cjk_serif
    heading = latin_serif + (cjk_hei or cjk_serif)
    return regular, heading


REGULAR_FONTS, HEADING_FONTS = _pick_fonts()


def _rc_config() -> dict:
    return {
        "font.family": REGULAR_FONTS,
        "font.serif": REGULAR_FONTS,
        "font.sans-serif": REGULAR_FONTS,
        "font.size": 8.8,
        "axes.labelsize": 9.0,
        "axes.titlesize": 9.3,
        "axes.titleweight": "normal",
        "axes.titlepad": 6.0,
        "xtick.labelsize": 8.2,
        "ytick.labelsize": 8.4,
        "legend.fontsize": 7.8,
        "axes.unicode_minus": False,
        "mathtext.fontset": "stix",
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": SPINE,
        "ytick.color": SPINE,
        "axes.edgecolor": SPINE,
        "axes.linewidth": 0.75,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.major.width": 0.75,
        "ytick.major.width": 0.75,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "grid.color": "#CCCCCC",
        "grid.linestyle": "--",
        "grid.linewidth": 0.55,
        "grid.alpha": 0.55,
        "hatch.linewidth": 0.55,
        "axes.axisbelow": True,
        "legend.frameon": False,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "savefig.facecolor": "#FFFFFF",
        "savefig.bbox": None,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "ps.fonttype": 42,
    }


def _load_summary() -> dict[str, dict[str, str]]:
    with RESULTS_CSV.open(encoding="utf-8-sig") as f:
        return {row["arm"]: row for row in csv.DictReader(f)}


def _save(fig: plt.Figure, stem: Path) -> None:
    with matplotlib.rc_context({"savefig.bbox": None}):
        fig.savefig(stem.with_suffix(".pdf"), format="pdf", dpi=300)
    plt.close(fig)


def draw_fig1_pipeline() -> None:
    """Figure 1: Dual-path architecture comparing full-synthesis baseline vs. independent event index."""
    fig = plt.figure(figsize=(FIG_WIDTH, 1.46), layout="none")
    ax = fig.add_axes([0.006, 0.015, 0.988, 0.97])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Background zone frames separating baseline vs. independent-event paths
    ax.add_patch(
        FancyBboxPatch(
            (31.2, 53.5), 51.0, 42.5,
            boxstyle="round,pad=0.25,rounding_size=1.8",
            facecolor="#F8FAFC", edgecolor="#CBD9E6",
            linewidth=0.65, linestyle="--", zorder=0,
        )
    )
    ax.text(
        32.6, 91.2, "基线路径：保留跨事件综合层",
        ha="left", va="center", fontsize=7.8, color=BLUE, fontfamily=HEADING_FONTS,
    )

    ax.add_patch(
        FancyBboxPatch(
            (31.2, 4.0), 51.0, 42.5,
            boxstyle="round,pad=0.25,rounding_size=1.8",
            facecolor="#F5FBF9", edgecolor="#B8DFD8",
            linewidth=0.65, linestyle="--", zorder=0,
        )
    )
    ax.text(
        32.6, 41.7, "独立事件路径：省去综合构建与排序耦合",
        ha="left", va="center", fontsize=7.8, color=TEAL, fontfamily=HEADING_FONTS,
    )

    def box(cx: float, cy: float, w: float, h: float, title: str, sub: str,
            fc: str, ec: str, title_color: str = INK) -> None:
        ax.add_patch(
            FancyBboxPatch(
                (cx - w / 2, cy - h / 2), w, h,
                boxstyle="round,pad=0.2,rounding_size=1.5",
                facecolor=fc, edgecolor=ec, linewidth=0.82, zorder=2,
            )
        )
        ax.text(
            cx, cy + h * 0.22, title, ha="center", va="center",
            fontsize=8.0, color=title_color, fontfamily=HEADING_FONTS, zorder=3,
        )
        ax.text(
            cx, cy - h * 0.20, sub, ha="center", va="center",
            fontsize=7.0, color=INK, linespacing=1.18, zorder=3,
        )

    def arrow(x0: float, y0: float, x1: float, y1: float, color: str = SPINE) -> None:
        ax.annotate(
            "", xy=(x1, y1), xytext=(x0, y0),
            arrowprops=dict(
                arrowstyle="-|>", lw=0.88, color=color,
                shrinkA=0, shrinkB=0.4, mutation_scale=9.0,
            ),
            zorder=4,
        )

    # Shared left nodes
    box(6.7, 50.0, 11.4, 26.5, "多轮对话", "7 个评测会话\nLoCoMo 原文",
        PALE_NEUTRAL, NEUTRAL_EDGE)
    box(21.4, 50.0, 13.0, 28.0, "结构化事件", "362 次抽取调用\n6,936 条事件",
        PALE_NEUTRAL, NEUTRAL_EDGE)

    # Upper baseline branch (generous width so text never nears edges)
    box(44.2, 70.0, 22.8, 27.5, "构建跨事件综合", "181 次调用 (+60万 token)\n生成综合并保留事件库",
        PALE_BLUE, BLUE, BLUE)
    box(70.0, 70.0, 21.4, 27.5, "混合检索与装入", "优先放 5 段完整综合\n余量补事件 (4K 上限)",
        PALE_BLUE, BLUE, BLUE)

    # Lower independent-event branch
    box(44.2, 20.5, 22.8, 27.5, "独立事件索引", "仅查事件库，无综合耦合\n向量 + BM25 → RRF / MMR",
        PALE_TEAL, TEAL, TEAL)
    box(70.0, 20.5, 21.4, 27.5, "整条试装完整事件", "按预算完整渲染计长\n2K 或 4K 证据上限",
        PALE_TEAL, TEAL, TEAL)

    # Shared right node
    box(92.4, 50.0, 13.2, 30.0, "统一问答判分", "共用 150 题提示\nDeepSeek Flash",
        PALE_NEUTRAL, BLUE, INK)

    # Orthogonal arrows
    arrow(12.6, 50.0, 14.7, 50.0, SPINE)

    x_split = 29.8
    ax.plot([28.1, x_split], [50.0, 50.0], color=SPINE, lw=0.88, zorder=3)
    ax.plot([x_split, x_split], [50.0, 70.0], color=BLUE, lw=0.88, zorder=3)
    arrow(x_split, 70.0, 32.6, 70.0, BLUE)
    ax.plot([x_split, x_split], [50.0, 20.5], color=TEAL, lw=0.88, zorder=3)
    arrow(x_split, 20.5, 32.6, 20.5, TEAL)

    arrow(55.8, 70.0, 59.1, 70.0, BLUE)
    arrow(55.8, 20.5, 59.1, 20.5, TEAL)

    x_merge = 83.4
    ax.plot([80.9, x_merge, x_merge], [70.0, 70.0, 56.5], color=BLUE, lw=0.88, zorder=3)
    arrow(x_merge, 56.5, 85.6, 56.5, BLUE)
    ax.plot([80.9, x_merge, x_merge], [20.5, 20.5, 43.5], color=TEAL, lw=0.88, zorder=3)
    arrow(x_merge, 43.5, 85.6, 43.5, TEAL)

    _save(fig, HERE / "fig1_pipeline")


def draw_fig2_cost() -> None:
    """Figure 2: (a) Two-stage stacked token bar chart; (b) Eq. (3) net saving curve Delta T_4K(n)."""
    summary = _load_summary()
    base_qa = int(summary["guide-base4096"]["prompt_tokens"])
    alone4k_qa = int(summary["guide-alone4096"]["prompt_tokens"])
    alone2k_qa = int(summary["guide-alone2048"]["prompt_tokens"])

    assert BUILD_EVENT_IN + BUILD_SYN_IN + base_qa == int(summary["guide-base4096"]["build_and_read_input"])
    assert BUILD_EVENT_IN + alone4k_qa == int(summary["guide-alone4096"]["build_and_read_input"])
    assert BUILD_EVENT_IN + alone2k_qa == int(summary["guide-alone2048"]["build_and_read_input"])

    fig = plt.figure(figsize=(FIG_WIDTH, 1.84), layout="constrained")
    fig.get_layout_engine().set(w_pad=0.04, h_pad=0.03, wspace=0.09)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.14, 1.0])
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])

    # ---- Panel (a): Two-stage stacked horizontal bar chart (million tokens) ----
    labels = ["完整综合 4K", "独立事件 4K", "独立事件 2K"]
    y = np.arange(len(labels))
    evt_m = np.array([BUILD_EVENT_IN, BUILD_EVENT_IN, BUILD_EVENT_IN]) / 1e6
    syn_m = np.array([BUILD_SYN_IN, 0.0, 0.0]) / 1e6
    qa_m = np.array([base_qa, alone4k_qa, alone2k_qa]) / 1e6
    tot_m = evt_m + syn_m + qa_m

    bar_h = 0.46
    ax_a.barh(
        y, evt_m, height=bar_h, color=BLUE, edgecolor=SPINE, linewidth=0.5,
        label="事件抽取", zorder=3,
    )
    ax_a.barh(
        y, syn_m, left=evt_m, height=bar_h, color=LIGHT_BLUE, edgecolor=HATCH_BLUE,
        linewidth=0.55, hatch="///", label="跨事件综合", zorder=3,
    )
    # Crisp outer border over the hatched segment
    ax_a.barh(
        [0], [syn_m[0]], left=[evt_m[0]], height=bar_h, facecolor="none",
        edgecolor=SPINE, linewidth=0.5, zorder=4,
    )
    ax_a.barh(
        y, qa_m, left=evt_m + syn_m, height=bar_h, color=TEAL, edgecolor=SPINE,
        linewidth=0.5, label="100 题问答", zorder=3,
    )

    pct_notes = ["", " (-30.1%)", " (-40.6%)"]
    for yi, total, note in zip(y, tot_m, pct_notes):
        ax_a.annotate(
            f"{total:.2f}M{note}", xy=(total, yi), xytext=(4, 0),
            textcoords="offset points", ha="left", va="center",
            fontsize=7.8, color=INK,
        )

    ax_a.set_yticks(y)
    ax_a.set_yticklabels(labels)
    ax_a.set_ylim(2.55, -0.95)  # Extra top space inside axis for clean 1-row legend
    ax_a.set_xlim(0.0, 2.75)
    ax_a.xaxis.set_major_locator(MultipleLocator(0.5))
    ax_a.set_xlabel("两阶段输入总量 (百万 token)")
    ax_a.set_title("(a) 建库与 100 题问答输入构成", loc="left", fontsize=9.0,
                   color=INK, fontfamily=HEADING_FONTS)
    ax_a.grid(True, axis="x")
    ax_a.legend(
        loc="upper center", bbox_to_anchor=(0.48, 1.01), ncol=3,
        frameon=False, fontsize=7.5, handlelength=1.25,
        handletextpad=0.35, columnspacing=0.85,
    )

    # ---- Panel (b): Net saving Delta T_4K(n) (Eq. 3, in 10k tokens) ----
    # Visually resolves the near-collinear 4K curves by plotting their exact difference directly.
    n_k = np.linspace(0.0, 20.0, 250)  # thousands of queries
    per_base = base_qa / 100.0
    per_a4k = alone4k_qa / 100.0
    delta_wan = (BUILD_SYN_IN - (per_a4k - per_base) * (n_k * 1000.0)) / 1e4  # 万 token
    n_cross = BUILD_SYN_IN / (per_a4k - per_base) / 1000.0  # ~14.472 千次

    ax_b.axhline(0.0, color=SPINE, ls="--", lw=0.8, zorder=2)
    ax_b.fill_between(
        n_k, delta_wan, 0.0, where=(delta_wan >= 0.0), interpolate=True,
        color=TEAL, alpha=0.14, linewidth=0, zorder=1,
    )
    ax_b.fill_between(
        n_k, delta_wan, 0.0, where=(delta_wan < 0.0), interpolate=True,
        color=RED, alpha=0.14, linewidth=0, zorder=1,
    )
    ax_b.plot(
        n_k, delta_wan, color=BLUE, ls="-", lw=1.7,
        label=r"$\Delta T_{\mathrm{4K}}(n)$", zorder=3,
    )

    # Highlight start point (build-time saving) and exact breakeven crossover
    ax_b.scatter([0.0], [BUILD_SYN_IN / 1e4], s=18, color=BLUE, zorder=5)
    ax_b.annotate(
        "建库省 60.0 万",
        xy=(0.0, BUILD_SYN_IN / 1e4), xytext=(2.4, 65.5),
        fontsize=7.5, color=INK, ha="left", va="center",
        arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=0.7, shrinkA=1, shrinkB=2.5),
    )

    ax_b.scatter([n_cross], [0.0], s=24, color=RED, zorder=5)
    ax_b.axvline(n_cross, color=GREY, ls=":", lw=0.8, zorder=2)
    ax_b.annotate(
        f"平衡点 n≈{n_cross:.1f}千次",
        xy=(n_cross, 0.0), xytext=(15.4, 32.0),
        fontsize=7.3, color=INK, ha="center", va="bottom",
        bbox=dict(facecolor="#FFFFFF", edgecolor="none", pad=0.8, alpha=0.92),
        arrowprops=dict(arrowstyle="-|>", color=RED, lw=0.75, shrinkA=1, shrinkB=3),
    )

    # Subtle zone texts explaining sign semantics
    ax_b.text(4.8, 13.0, "独立 4K 累计更省", fontsize=7.1, color=TEAL, ha="center", va="center")
    ax_b.text(17.1, -24.5, "综合 4K\n累计更省", fontsize=6.9, color=RED, ha="center", va="center", linespacing=1.08)

    ax_b.set_xlim(-0.4, 20.4)
    ax_b.set_ylim(-34.0, 76.0)
    ax_b.xaxis.set_major_locator(MultipleLocator(5))
    ax_b.yaxis.set_major_locator(MultipleLocator(20))
    ax_b.set_xlabel("累计查询量 n (千次)")
    ax_b.set_ylabel(r"相对综合 4K 净节省 (万 token)")
    ax_b.set_title("(b) 独立 4K 净节省随查询量变化", loc="left", fontsize=9.0,
                   color=INK, fontfamily=HEADING_FONTS)
    ax_b.grid(True, axis="y")

    _save(fig, HERE / "fig2_cost")


def main() -> None:
    with matplotlib.rc_context(_rc_config()):
        draw_fig1_pipeline()
        draw_fig2_cost()
    print("Fonts regular:", REGULAR_FONTS, "heading:", HEADING_FONTS)
    print("Generated:", HERE / "fig1_pipeline.pdf", HERE / "fig2_cost.pdf")


if __name__ == "__main__":
    main()
