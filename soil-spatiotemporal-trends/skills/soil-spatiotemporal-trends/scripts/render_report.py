#!/usr/bin/env python3
"""Render four publication-quality figures and a traceable Markdown report."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, TwoSlopeNorm
from matplotlib.patches import Patch
from matplotlib.ticker import FormatStrFormatter, MaxNLocator

INK = "#173B35"
MUTED = "#667C76"
PAPER = "#FBF8F1"
TEAL = "#177E77"
CORAL = "#D66647"
NEUTRAL = "#D2CCBD"
GRID = "#D9DFD6"


def configure() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.titlesize": 15,
            "axes.titleweight": "bold",
            "axes.titlecolor": INK,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "xtick.labelcolor": INK,
            "ytick.labelcolor": INK,
            "figure.facecolor": PAPER,
            "axes.facecolor": PAPER,
            "savefig.facecolor": PAPER,
            "axes.unicode_minus": False,
        }
    )


def clean_map_axis(ax, meta: dict, show_y: bool = True) -> None:
    xres, yres = meta.get("xres"), meta.get("yres")
    origin_x, origin_y = meta.get("origin_x"), meta.get("origin_y")
    if None not in (xres, yres, origin_x, origin_y):
        left = origin_x / 1000.0
        right = (origin_x + meta["cols"] * xres) / 1000.0
        bottom = (origin_y - meta["rows"] * yres) / 1000.0
        top = origin_y / 1000.0
        ax.set_xticks(np.linspace(left, right, 4))
        ax.set_yticks(np.linspace(bottom, top, 5))
        ax.xaxis.set_major_formatter(FormatStrFormatter("%.0f"))
        ax.yaxis.set_major_formatter(FormatStrFormatter("%.0f"))
        ax.set_xlabel("Easting (km)")
        if show_y:
            ax.set_ylabel("Northing (km)")
    else:
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("Grid column")
        if show_y:
            ax.set_ylabel("Grid row")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, pad=5)


def render_trajectory(results: dict, destination: Path, dpi: int) -> None:
    annual = results["annual"]
    years = np.array([row["year"] for row in annual])
    means = np.array([row["available_mean"] for row in annual])
    first, last = means[0], means[-1]
    delta = last - first
    fig, ax = plt.subplots(figsize=(9.2, 4.7))
    fig.subplots_adjust(left=0.10, right=0.96, top=0.79, bottom=0.16)
    ax.plot(years, means, color=TEAL, linewidth=2.5, marker="o", markersize=6.5, markerfacecolor=PAPER, markeredgewidth=2.1, zorder=3)
    span = max(float(means.max() - means.min()), abs(float(np.mean(means))) * 1e-7, 1e-12)
    ax.set_ylim(float(means.min()) - 0.24 * span, float(means.max()) + 0.24 * span)
    ax.set_xlim(int(years[0]) - 0.55, int(years[-1]) + 0.55)
    ax.set_xticks(years)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.5f" if span < 0.01 else "%.3f"))
    ax.grid(axis="y", color=GRID, linewidth=0.8, alpha=0.85, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(axis="both", colors=INK, length=0, pad=6)
    ax.set_ylabel(f"Annual mean ({results['analysis']['unit']})")
    ax.set_xlabel("Year")
    ax.annotate(f"{first:.6f}", (years[0], means[0]), xytext=(7, 10), textcoords="offset points", fontsize=9.5, color=INK, fontweight="bold")
    ax.annotate(f"{last:.6f}", (years[-1], means[-1]), xytext=(-6, -22), textcoords="offset points", ha="right", fontsize=9.5, color=INK, fontweight="bold")
    fig.text(0.10, 0.925, "The regional mean barely moves", fontsize=20, fontweight="bold", color=INK)
    fig.text(0.10, 0.872, f"{results['analysis']['property']} · annual mean over valid pixels · {years[0]}–{years[-1]}", fontsize=10.5, color=MUTED)
    sign = "+" if delta >= 0 else ""
    ax.text(0.98, 0.855, f"Net change  {sign}{delta:.6f} {results['analysis']['unit']}", transform=ax.transAxes, ha="right", va="center", fontsize=10.5, fontweight="bold", color=CORAL if delta < 0 else TEAL, bbox={"boxstyle": "round,pad=0.55", "facecolor": "#F8E8DD" if delta < 0 else "#DDF1E9", "edgecolor": "none"})
    fig.savefig(destination, dpi=dpi)
    plt.close(fig)


def render_snapshots(results: dict, arrays, destination: Path, dpi: int) -> None:
    years = arrays["years"]
    stack = arrays["annual_stack"]
    indexes = [0, len(years) // 2, len(years) - 1]
    all_valid = stack[np.isfinite(stack)]
    vmin, vmax = float(all_valid.min()), float(all_valid.max())
    cmap = matplotlib.colormaps["RdYlBu_r"].copy()
    cmap.set_bad(PAPER)
    fig, axes = plt.subplots(1, 3, figsize=(11.4, 6.6), constrained_layout=True)
    meta = results["grid"]
    extent = None
    if None not in (meta["xres"], meta["yres"], meta["origin_x"], meta["origin_y"]):
        extent = [meta["origin_x"] / 1000, (meta["origin_x"] + meta["cols"] * meta["xres"]) / 1000, (meta["origin_y"] - meta["rows"] * meta["yres"]) / 1000, meta["origin_y"] / 1000]
    image = None
    for panel, (ax, idx) in enumerate(zip(axes, indexes)):
        image = ax.imshow(np.ma.masked_invalid(stack[idx]), cmap=cmap, vmin=vmin, vmax=vmax, origin="upper", extent=extent, interpolation="nearest", aspect="equal")
        clean_map_axis(ax, meta, show_y=(panel == 0))
        mean = results["annual"][idx]["available_mean"]
        ax.set_title(f"{int(years[idx])}   ·   mean {mean:.4f}", loc="left", fontsize=12.5, pad=10)
    fig.suptitle("Where the soil pH sits, year by year", fontsize=20, fontweight="bold", x=0.035, ha="left")
    colorbar = fig.colorbar(image, ax=list(axes), orientation="horizontal", fraction=0.045, pad=0.07, shrink=0.72, aspect=45)
    property_label = results["analysis"]["property"]
    property_label = property_label[:1].upper() + property_label[1:]
    colorbar.set_label(f"{property_label} ({results['analysis']['unit']}) · shared colour scale", labelpad=9, fontsize=10.5)
    colorbar.outline.set_visible(False)
    colorbar.ax.tick_params(length=0, pad=5)
    fig.savefig(destination, dpi=dpi)
    plt.close(fig)


def render_slope(results: dict, arrays, destination: Path, dpi: int) -> None:
    slope = arrays["slope"]
    stats = results["trend"]["slope"]
    maximum = max(abs(stats["min"]), abs(stats["max"]))
    maximum = math.ceil(maximum * 1000.0 + 1e-9) / 1000.0
    cmap = LinearSegmentedColormap.from_list("acid_to_alkaline", [CORAL, "#ECA77F", "#FFF8E8", "#8DD1C3", TEAL])
    cmap.set_bad(PAPER)
    fig, ax = plt.subplots(figsize=(7.8, 8.35), constrained_layout=True)
    meta = results["grid"]
    extent = None
    if None not in (meta["xres"], meta["yres"], meta["origin_x"], meta["origin_y"]):
        extent = [meta["origin_x"] / 1000, (meta["origin_x"] + meta["cols"] * meta["xres"]) / 1000, (meta["origin_y"] - meta["rows"] * meta["yres"]) / 1000, meta["origin_y"] / 1000]
    norm = TwoSlopeNorm(vmin=-maximum, vcenter=0.0, vmax=maximum)
    image = ax.imshow(np.ma.masked_invalid(slope), cmap=cmap, norm=norm, origin="upper", extent=extent, interpolation="nearest", aspect="equal")
    clean_map_axis(ax, meta)
    ax.set_title("The direction of change is local", loc="left", fontsize=20, pad=40)
    note = f"Median pixel slope  {stats['median']:+.6f}   ·   range  {stats['min']:+.5f} to {stats['max']:+.5f} per year"
    ax.text(0.0, 1.012, note, transform=ax.transAxes, ha="left", va="bottom", fontsize=9.5, color=MUTED)
    colorbar = fig.colorbar(image, ax=ax, orientation="vertical", fraction=0.047, pad=0.035, shrink=0.78)
    colorbar.set_label(f"Theil–Sen slope ({results['analysis']['unit']} per year)", labelpad=11)
    colorbar.outline.set_visible(False)
    colorbar.ax.tick_params(length=0, pad=7)
    fig.savefig(destination, dpi=dpi)
    plt.close(fig)


def render_classes(results: dict, arrays, destination: Path, dpi: int) -> None:
    classes = arrays["classes"]
    meta = results["grid"]
    entries = results["trend"]["classes"]
    alpha = results["analysis"]["alpha"]
    extent = None
    if None not in (meta["xres"], meta["yres"], meta["origin_x"], meta["origin_y"]):
        extent = [meta["origin_x"] / 1000, (meta["origin_x"] + meta["cols"] * meta["xres"]) / 1000, (meta["origin_y"] - meta["rows"] * meta["yres"]) / 1000, meta["origin_y"] / 1000]
    cmap = ListedColormap([CORAL, NEUTRAL, TEAL])
    cmap.set_bad(PAPER)
    masked = np.ma.masked_where(classes == 9, classes.astype(float))
    norm = BoundaryNorm([-1.5, -0.5, 0.5, 1.5], cmap.N)
    fig, ax = plt.subplots(figsize=(9.4, 7.55), constrained_layout=True)
    ax.imshow(masked, cmap=cmap, norm=norm, origin="upper", extent=extent, interpolation="nearest", aspect="equal")
    clean_map_axis(ax, meta)
    ax.set_title("Significant pixels point in both directions", loc="left", fontsize=19, pad=18)
    lookup = {entry["code"]: entry for entry in entries}
    labels = {
        -1: "Significant decrease",
        0: "No significant monotonic trend",
        1: "Significant increase",
    }
    colors = {-1: CORAL, 0: NEUTRAL, 1: TEAL}
    handles, legend_labels = [], []
    for code in (-1, 0, 1):
        entry = lookup[code]
        area = f"\n{entry['area_km2']:,.2f} km²" if entry["area_km2"] is not None else ""
        handles.append(Patch(facecolor=colors[code], edgecolor="none"))
        legend_labels.append(f"{labels[code]}\n{entry['share_pct']:.2f}%  ·  {entry['count']:,} pixels{area}")
    legend = ax.legend(handles, legend_labels, loc="upper left", bbox_to_anchor=(1.035, 1.01), frameon=False, borderaxespad=0, title="Pixel classification", title_fontsize=10.5, labelspacing=1.05, handlelength=1.1, handleheight=1.1)
    for text in legend.get_texts():
        text.set_color(INK)
        text.set_linespacing(1.45)
    fig.savefig(destination, dpi=dpi)
    plt.close(fig)


def markdown_report(results: dict, figure_dir: Path, report_path: Path) -> str:
    analysis = results["analysis"]
    grid = results["grid"]
    change = results["change"]
    units = analysis["unit"]
    annual = results["annual"]
    stats = results["trend"]["slope"]
    classes = {entry["code"]: entry for entry in results["trend"]["classes"]}
    link_base = os.path.relpath(figure_dir, report_path.parent).replace(os.sep, "/")
    first_year, last_year = annual[0]["year"], annual[-1]["year"]
    first_mean, last_mean = annual[0]["available_mean"], annual[-1]["available_mean"]
    direction = "上升" if change["available_mean_change"] > 0 else "下降" if change["available_mean_change"] < 0 else "不变"
    lines = [
        f"# {analysis['property']} 时空趋势诊断报告",
        "",
        "> 本报告由土壤属性时空趋势诊断 Skill 的脚本根据输入栅格生成。数值来自 `results.json`；解释前请结合数据来源和观测设计复核。",
        "",
        "## 主要发现",
        "",
        f"- **覆盖**：{first_year}–{last_year} 共 {len(annual)} 期，网格 {grid['cols']} 列 × {grid['rows']} 行；全时段共同有效像元 {grid['common_valid_cells']:,} 个，占网格的 {grid['common_valid_share_of_grid_pct']:.2f}%" + (f"，面积 {grid['common_valid_area_km2']:,.2f} km²" if grid['common_valid_area_km2'] is not None else "") + "。",
        f"- **区域年度均值**：按各年有效像元计算，从 {first_mean:.6f} 变为 {last_mean:.6f} {units}，变化 {change['available_mean_change']:+.6f} {units}（{change['available_mean_change_pct']:+.4f}%），整体呈{direction}。共同有效核心的同期变化为 {change['common_core_mean_change']:+.6f} {units}。",
        f"- **逐像元变化方向**：显著下降 {classes[-1]['count']:,} 个（{classes[-1]['share_pct']:.2f}%），无显著单调趋势 {classes[0]['count']:,} 个（{classes[0]['share_pct']:.2f}%），显著上升 {classes[1]['count']:,} 个（{classes[1]['share_pct']:.2f}%）。",
        f"- **效应幅度**：Theil–Sen 斜率中位数 {stats['median']:+.6f} {units}/年，5%–95% 分位范围为 {stats['p05']:+.6f} 至 {stats['p95']:+.6f} {units}/年，全范围为 {stats['min']:+.6f} 至 {stats['max']:+.6f} {units}/年。",
        "",
    ]
    if classes[-1]["share_pct"] >= 10 and classes[1]["share_pct"] >= 10:
        lines += [
            "显著减少与显著增加同时占据较大面积，说明区域均值的小幅净变化掩盖了方向相反的局部趋势。仅凭均值不能把整个研究区概括为一致酸化或碱化；应结合下图报告具体空间格局，并区分统计显著性与变化幅度。",
            "",
        ]
    elif max(classes[-1]["share_pct"], classes[1]["share_pct"]) >= 50:
        dominant = "减少" if classes[-1]["share_pct"] > classes[1]["share_pct"] else "增加"
        lines += [f"显著{dominant}像元超过共同有效面积的一半，空间上以该方向为主；仍需结合效应幅度、数据不确定性和全局均值判断其实际意义。", ""]
    else:
        lines += ["显著趋势像元未形成明确的主导方向；应结合空间图、共同有效范围和原始数据的不确定性解释。", ""]

    lines += ["## 年度统计", "", "| 年份 | 有效像元 | 有效区均值 | 有效区中位数 | 共同核心均值 |", "|---:|---:|---:|---:|---:|"]
    for row in annual:
        lines.append(f"| {row['year']} | {row['valid_cells']:,} | {row['available_mean']:.6f} | {row['available_median']:.6f} | {row['common_core_mean']:.6f} |")
    lines += ["", "## 逐像元趋势分类", "", "| 分类 | 像元数 | 共同核心占比 | 面积（km²） | 类内斜率中位数（单位/年） |", "|---|---:|---:|---:|---:|"]
    for code in (-1, 0, 1):
        entry = classes[code]
        area = f"{entry['area_km2']:,.2f}" if entry["area_km2"] is not None else "不可用"
        median = f"{entry['median_slope']:+.6f}" if entry["median_slope"] is not None else "—"
        lines.append(f"| {entry['label_zh']} | {entry['count']:,} | {entry['share_pct']:.2f}% | {area} | {median} |")
    lines += [
        "",
        "## 图件",
        "",
        f"![年度均值轨迹]({link_base}/annual_trajectory.png)",
        "",
        "年度有效区均值；纵轴精度用于显示微小变化，不代表观测精度。",
        "",
        f"![三个年份的空间分布]({link_base}/spatial_snapshots.png)",
        "",
        "早期、中期、末期三个年度曲面的共同色标。",
        "",
        f"![逐像元 Theil–Sen 斜率]({link_base}/slope_map.png)",
        "",
        "橙色表示负斜率，青绿色表示正斜率；色标以零为中心。",
        "",
        f"![Mann–Kendall 趋势分类]({link_base}/trend_class_map.png)",
        "",
        f"双侧检验 alpha = {analysis['alpha']}；米色区域不是“稳定”，而是不在共同有效核心内。",
        "",
        "## 方法与解释边界",
        "",
        f"每个共同有效像元上，对 {first_year}–{last_year} 的属性值计算全部年份对的 Theil–Sen 斜率中位数；Mann–Kendall 检验含结值方差修正和连续性校正，以双侧 p < {analysis['alpha']} 判定显著。分类同时要求斜率方向和统计显著性。",
        "",
        "这是逐像元诊断：没有校正多重比较和空间自相关，不能把显著像元比例当成独立样本的支持率。若栅格是插值、预测或经过平滑的模型输出，其趋势可能受模型结构和输入覆盖影响；本流程不传播插值误差，不做因果归因。",
        "",
    ]
    warnings = results.get("warnings", [])
    if warnings:
        lines += ["## 运行警告", "", "、".join(f"`{w}`" for w in warnings) + "。请先处理或披露这些限制。", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", required=True, type=Path)
    parser.add_argument("--figure-dir", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()
    results = json.loads((args.analysis_dir / "results.json").read_text(encoding="utf-8"))
    arrays = np.load(args.analysis_dir / "pixel_maps.npz")
    figure_dir = args.figure_dir or args.analysis_dir / "figures"
    report_path = args.report or args.analysis_dir / "report.md"
    figure_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    configure()
    render_trajectory(results, figure_dir / "annual_trajectory.png", args.dpi)
    render_snapshots(results, arrays, figure_dir / "spatial_snapshots.png", args.dpi)
    render_slope(results, arrays, figure_dir / "slope_map.png", args.dpi)
    render_classes(results, arrays, figure_dir / "trend_class_map.png", args.dpi)
    report_path.write_text(markdown_report(results, figure_dir, report_path), encoding="utf-8")
    print(f"Rendered figures: {figure_dir}")
    print(f"Rendered report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
