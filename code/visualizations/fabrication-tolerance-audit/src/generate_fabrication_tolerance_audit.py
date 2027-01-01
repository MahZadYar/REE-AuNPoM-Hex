#!/usr/bin/env python3
"""Generate publication-grade 5% fabrication-tolerance SI figure and Table S20:
  - Deliverables/Visualizations/fabrication-tolerance-audit/out/
      fabrication-tolerance-audit.{pdf,png}         (16.2 x 18.2 cm, Light)
      dark/fabrication-tolerance-audit.{pdf,png}    (when PUB_EXPORT_DARK=1)
  - Deliverables/Tables/fabrication-tolerance-baseline/out/
      fabrication-tolerance-baseline.tex            (Table S20 fragment)

Reads strictly from canonical post-E3 B1-B3 audit outputs:
  - Codebase/utilities/audits/results_batch_b/b1_b2_b3.json
  - Codebase/utilities/audits/results_batch_b/b3_tolerance_viz_data.json

Conforms strictly to STYLE.md & NOTATION.md:
  - OKHSL palette only, 13-node AssteroidColormap.txt for heatmaps.
  - Fira Sans 6.0-9.0 pt print hierarchy (zero text < 6.0 pt; 8 pt Regular
    axis & colorbar labels, 8 pt Bold subplot titles/panel tags, 7 pt Regular ticks).
  - Bold titles use plain bold Unicode (no $...$ mathtext drop to Regular).
  - 16.2 cm full-width canvas for 1:1 inclusion at width=\\textwidth in si.tex.
  - booktabs tabularx Table S20 with zero \\resizebox and zero vertical rules.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.gridspec as gridspec
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse, Patch
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from scipy.interpolate import Akima1DInterpolator

# Canonical paths
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
AUDIT_DIR = REPO_ROOT / "Codebase" / "utilities" / "audits" / "results_batch_b"
SHARED_DIR = REPO_ROOT / "Deliverables" / "Visualizations" / "_shared"

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "fabrication-tolerance-baseline" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TBL_DIR.mkdir(parents=True, exist_ok=True)

# OKHSL Canonical Palette (STYLE.md §1)
A40 = "#241ec3"  # Blue
A60 = "#5d78da"
A80 = "#a7bbf9"
B50 = "#7f00e0"  # Purple
B60 = "#994ef3"
B80 = "#c8aef9"
C60 = "#27928d"  # Teal
C80 = "#6bd1cb"
D60 = "#a77600"  # Gold
D70 = "#c9942c"
D80 = "#ebb34f"
D90 = "#fcd99f"
G30 = "#2e2e2e"
G60 = "#808080"
G80 = "#bebebe"
K = "#000000"
W = "#ffffff"


def register_fira_fonts() -> None:
    candidates = [
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
    ]
    for root in candidates:
        if not root.exists():
            continue
        for fn in (
            "FiraSans-Regular.ttf",
            "FiraSans-Bold.ttf",
            "FiraSans-Italic.ttf",
            "FiraSans-BoldItalic.ttf",
        ):
            fp = root / fn
            if fp.exists():
                try:
                    font_manager.fontManager.addfont(str(fp))
                except Exception:
                    pass


def configure_style() -> None:
    register_fira_fonts()
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Fira Sans", "DejaVu Sans"],
        "mathtext.fontset": "custom",
        "mathtext.rm": "Fira Sans",
        "mathtext.it": "Fira Sans:italic",
        "mathtext.bf": "Fira Sans:bold",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "axes.linewidth": 0.50,
        "axes.edgecolor": K,
        "axes.labelcolor": K,
        "axes.labelsize": 8.0,
        "axes.labelweight": "normal",
        "axes.titlesize": 8.0,
        "axes.titleweight": "bold",
        "axes.facecolor": (1.0, 1.0, 1.0, 0.10),
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
        "xtick.major.width": 0.50,
        "ytick.major.width": 0.50,
        "xtick.minor.width": 0.35,
        "ytick.minor.width": 0.35,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "legend.fontsize": 6.5,
        "grid.linewidth": 0.50,
        "grid.alpha": 0.10,
        "grid.color": K,
        "savefig.dpi": 300,
    })


def load_assteroid_cmap(n_bins: int = 256) -> mcolors.LinearSegmentedColormap:
    cmap_file = SHARED_DIR / "AssteroidColormap.txt"
    rgb_rows = []
    for line in cmap_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("%"):
            continue
        vals = [float(x) for x in s.split()]
        if len(vals) == 3:
            rgb_rows.append(vals)
    offsets = [0.00, 0.08, 0.16, 0.24, 0.32, 0.41, 0.50, 0.59, 0.68, 0.76, 0.84, 0.92, 1.00]
    assert len(rgb_rows) == len(offsets), f"Expected 13 nodes, got {len(rgb_rows)}"
    return mcolors.LinearSegmentedColormap.from_list(
        "assteroid_seq", list(zip(offsets, rgb_rows)), N=n_bins
    )


def sanitize_2d(raw: list) -> np.ndarray:
    arr = np.array(
        [[np.nan if v is None else float(v) for v in row] for row in raw],
        dtype=float,
    )
    return arr


def ensure_list(obj) -> list:
    if obj is None:
        return []
    if isinstance(obj, list):
        return obj
    return [obj]


def pretty_basin(b: str) -> str:
    return b.replace("-", "⁻").replace("+", "⁺")


def pretty_short_label(item: dict) -> str:
    m = item["metric"]
    b = pretty_basin(item["basin"])
    if m == "EE_V_broad":
        return b
    if m == "EE_V_laser":
        return "L\n1|3⁻"
    gas_map = {
        "EE_V_SF6": "SF₆",
        "EE_V_SO2": "SO₂",
        "EE_V_CO2": "CO₂",
        "EE_V_C2H2": "C₂H₂",
        "EE_V_H2S": "H₂S",
        "EE_V_CH4": "CH₄",
        "EE_V_C2H4": "C₂H₄",
        "EE_V_NH3": "NH₃",
        "EE_V_H2O": "H₂O",
    }
    return f"{gas_map.get(m, m)}\n{b}"


def latex_basin_metric(item: dict) -> tuple[str, bool]:
    m = item["metric"]
    b = item["basin"]
    b_tex = b.replace("-", "^-").replace("+", "^+")
    if "-" in b or "+" in b:
        b_tex = f"\\text{{{b[:-1]}}}^{b[-1]}"
    else:
        b_tex = f"\\text{{{b}}}"
    if m == "EE_V_broad":
        if b == "1|3-":
            return f"\\textbf{{${b_tex}$ ($\\#1$)}}", True
        if b == "2|3":
            return f"\\textbf{{${b_tex}$ ($\\#2$)}}", True
        if b == "2|5":
            return f"${b_tex}^\\dagger$", False
        return f"${b_tex}$", False
    if m == "EE_V_laser":
        return f"$\\mathrm{{EE}}_V^L$ (${b_tex}$)", False
    gas_key = m.replace("EE_V_", "")
    return f"$\\mathrm{{EE}}_V^{{\\ce{{{gas_key}}}}}$ (${b_tex}$)", False


def fmt_width(val: float) -> str:
    if val >= 10.0:
        return f"{val:.1f}"
    if val >= 1.0:
        return f"{val:.2f}"
    return f"{val:.2f}"


def fmt_area(val: float) -> str:
    if val >= 1000.0:
        return f"{val:,.0f}".replace(",", "{,}")
    if val >= 100.0:
        return f"{val:.0f}"
    if val >= 10.0:
        return f"{val:.1f}"
    return f"{val:.2f}"


def fmt_ee(val: float) -> str:
    if val >= 1000.0:
        return f"{val:,.0f}".replace(",", "{,}")
    return f"{val:.1f}"


def build_figure(b123: dict, viz: dict, dark: bool = False) -> None:
    cmap_10 = load_assteroid_cmap(n_bins=10)
    b3 = b123["B3"]
    patches = viz["patches"]
    sweeps = viz["sigmaSweep"]

    # Theme tokens (OKHSL Light & Dark, STYLE.md §1 & §4.2)
    fg = "#eeeeee" if dark else K
    fg_sub = "#bebebe" if dark else G30
    spine_col = "#9e9e9e" if dark else K
    grid_col = "#ffffff" if dark else K
    # STYLE.md §4.2 exact transparencies
    ax_bg = (0.0, 0.0, 0.0, 0.10) if dark else (1.0, 1.0, 1.0, 0.10)
    box_bg = (0.0, 0.0, 0.0, 0.50) if dark else (1.0, 1.0, 1.0, 0.50)
    leg_bg = (0.0, 0.0, 0.0, 0.50) if dark else (1.0, 1.0, 1.0, 0.50)
    fig_bg = "none"

    c_A = "#809aec" if dark else A40   # Blue primary trace/edge
    c_A_fill = "#384ae0" if dark else A60
    c_A_mk = "#080050" if dark else A80
    c_B = "#ad87ed" if dark else B50   # Purple
    c_B_mk = "#1f003e" if dark else B80
    c_C = "#48b2ac" if dark else C60   # Teal
    c_C_fill = "#27928d" if dark else C80
    c_C_mk = "#001b1a" if dark else C80
    c_D = "#ebb34f" if dark else D70   # Gold
    c_G = "#9e9e9e" if dark else G60

    # Solid ellipse colors (distinct OKHSL hues, crisp on both dark & bright contour bands)
    c_ebl = "#5d78da"   # A60 blue
    c_nil = "#c9942c"   # D70 gold
    c_lil = "#27928d"   # C60 teal
    c_maj_axis = "#ebb34f" if dark else "#5f4100"

    # 16.2 x 18.6 cm exact print canvas (1:1 at \textwidth in si.tex)
    fig = plt.figure(figsize=(16.2 / 2.54, 18.6 / 2.54), facecolor=fig_bg)
    outer = gridspec.GridSpec(
        3, 1,
        figure=fig,
        height_ratios=[1.10, 0.98, 1.04],
        hspace=0.44,
        left=0.075, right=0.895, top=0.895, bottom=0.055,
    )

    # ------------------------------------------------------------------
    # ROW 1: Panel (a) — 4 equal-width aligned 2D (ΔP, ΔD) 5%-step contour maps
    #        (colorbar placed cleanly in the right margin via add_axes)
    # ------------------------------------------------------------------
    gs_a = gridspec.GridSpecFromSubplotSpec(
        1, 4, subplot_spec=outer[0],
        width_ratios=[1.0, 1.0, 1.0, 1.0],
        wspace=0.10,
    )
    tile_titles_bold = [
        "1|3⁻ (Broad #1)",
        "1|3⁺ (Broad)",
        "2|3 (H₂O #1)",
        "2|3 (Broad #2)",
    ]
    vmin, vmax = 0.50, 1.00
    levels_10 = np.linspace(vmin, vmax, 11)  # exact 5% steps: 0.50, 0.55, ..., 0.95, 1.00
    norm_10 = mcolors.BoundaryNorm(levels_10, ncolors=10, clip=True)

    leg_handles_a_vis = [
        Line2D([0], [0], color=fg, lw=0.45, ls="-", alpha=0.80, label="5% contours"),
        Line2D([0], [0], color=c_ebl, lw=1.15, ls="-", label=r"EBL $1\sigma$ (1, 2 nm)"),
        Line2D([0], [0], color=c_nil, lw=1.15, ls="-", label=r"NIL $1\sigma$ (2, 4 nm)"),
        Line2D([0], [0], color=c_lil, lw=1.15, ls="-", label=r"LIL $1\sigma$ (5, 8 nm)"),
        Line2D([0], [0], color=fg, lw=0.50, ls="--", label="Principal axes"),
    ]

    ax_a4 = None
    for idx, p in enumerate(patches):
        ax = fig.add_subplot(gs_a[0, idx])
        if idx == 3:
            ax_a4 = ax
        dP = np.asarray(p["dP"], dtype=float)
        dD = np.asarray(p["dD"], dtype=float)
        Zrel = sanitize_2d(p["relGrid"])
        Zclip = np.clip(Zrel, vmin, vmax)
        cf = ax.contourf(
            dP, dD, Zclip,
            levels=levels_10,
            cmap=cmap_10,
            norm=norm_10,
            extend="min",
            zorder=1,
        )
        # Eliminate subpixel white vector seams between filled bands (STYLE.md §4.2)
        if hasattr(cf, "collections"):
            for col_obj in cf.collections:
                col_obj.set_edgecolor("face")
                col_obj.set_linewidth(0.20)
        elif hasattr(cf, "set_edgecolor"):
            cf.set_edgecolor("face")
            cf.set_linewidth(0.20)

        # Uniform thin solid 5%-step contour outlines (no separate 95% line)
        dark_levels = [0.55, 0.60, 0.65, 0.70]
        bright_levels = [0.75, 0.80, 0.85, 0.90, 0.95]
        ax.contour(
            dP, dD, Zclip, levels=dark_levels,
            colors=[(1.0, 1.0, 1.0, 0.36)], linewidths=0.40, linestyles="-", zorder=2,
        )
        ax.contour(
            dP, dD, Zclip, levels=bright_levels,
            colors=[(0.0, 0.0, 0.0, 0.32)], linewidths=0.40, linestyles="-", zorder=2,
        )

        ax.set_facecolor(K)
        for sp_obj in ax.spines.values():
            sp_obj.set_edgecolor(spine_col)

        # Principal axes centered at (0, 0): 0.5 pt dashed black
        uMaj = np.asarray(p["uMaj"], dtype=float)
        uMin = np.asarray(p["uMin"], dtype=float)
        wMajM = float(p["wMax_minus"])
        wMajP = float(p["wMax_plus"])
        wMinM = float(p["wMin_minus"])
        wMinP = float(p["wMin_plus"])
        ax.plot(
            [-wMajM * uMaj[0], wMajP * uMaj[0]],
            [-wMajM * uMaj[1], wMajP * uMaj[1]],
            color=K, lw=0.50, ls="--", alpha=0.90, zorder=5,
        )
        ax.plot(
            [-wMinM * uMin[0], wMinP * uMin[0]],
            [-wMinM * uMin[1], wMinP * uMin[1]],
            color=K, lw=0.50, ls="--", alpha=0.90, zorder=5,
        )

        # Solid single-artist 1-sigma ellipses in distinct OKHSL colors
        for (sp, sd, col) in (
            (1.0, 2.0, c_ebl),
            (2.0, 4.0, c_nil),
            (5.0, 8.0, c_lil),
        ):
            ell = Ellipse(
                (0.0, 0.0), width=2.0 * sp, height=2.0 * sd,
                facecolor="none", edgecolor=col, lw=1.10, ls="-", alpha=0.96, zorder=7,
            )
            ell.set_path_effects([
                pe.Stroke(linewidth=1.80, foreground=W, alpha=0.55),
                pe.Normal(),
            ])
            ax.add_patch(ell)

        # Optimum center marker
        ax.plot(0.0, 0.0, marker="^", ms=4.2, mfc=W, mec=K, mew=0.65, zorder=8)

        # Compact callout with proper math notation
        area_val = float(p["area95_nm2"])
        theta_val = float(p["theta_deg"])
        w_min_tot = wMinM + wMinP
        w_max_tot = wMajM + wMajP
        a_str = f"{area_val:.1f}" if area_val < 10.0 else f"{area_val:,.0f}".replace(",", "{,}")
        w_str = f"{w_min_tot:.2f} \\times {w_max_tot:.1f}" if w_min_tot < 10.0 else f"{w_min_tot:.1f} \\times {w_max_tot:.1f}"
        txt = (
            f"$\\mathrm{{Area}}_{{95}} = {a_str}\\,\\mathrm{{nm}}^2$\n"
            f"$\\theta = {theta_val:.1f}^\\circ$\n"
            f"$w = {w_str}\\,\\mathrm{{nm}}$"
        )
        ax.text(
            0.04, 0.04, txt,
            transform=ax.transAxes,
            fontsize=6.0, fontweight="normal", color=fg,
            va="bottom", ha="left", linespacing=1.18,
            bbox=dict(boxstyle="round,pad=0.22", facecolor=box_bg, edgecolor="none"),
            zorder=9,
        )

        if idx == 3:
            ax.text(
                0.96, 0.96, "4.7× wider\nscale",
                transform=ax.transAxes,
                fontsize=6.0, color=fg, va="top", ha="right", linespacing=1.08,
                bbox=dict(boxstyle="round,pad=0.18", facecolor=box_bg, edgecolor="none"),
                zorder=9,
            )

        ax.set_xlim(dP[0], dP[-1])
        ax.set_ylim(dD[0], dD[-1])
        if idx < 3:
            ax.set_xticks([-4, 0, 4])
            ax.set_yticks([-8, -4, 0, 4, 8])
        else:
            ax.set_xticks([-20, 0, 20])
            ax.set_yticks([-40, -20, 0, 20, 40])
        if idx in (1, 2):
            ax.set_yticklabels([])
            ax.tick_params(axis="y", length=0)
        elif idx == 3:
            ax.yaxis.tick_right()
            ax.tick_params(axis="y", which="both", left=False, right=True, colors=fg, pad=2.5)
        ax.tick_params(axis="x", colors=fg)
        if idx == 0:
            ax.tick_params(axis="y", colors=fg)
        ax.set_xlabel(r"$\Delta P$ (nm)", fontweight="normal", color=fg)
        if idx == 0:
            ax.set_ylabel(r"$\Delta D$ (nm)", fontweight="normal", color=fg)
        ax.set_title(tile_titles_bold[idx], fontsize=8.0, fontweight="bold", pad=4.5, color=fg)

    # Panel (a) super-tag + shared legend centered over full width [0.075, 0.895]
    fig.text(0.075, 0.978, "a  Local 95% Tolerance Contours and 1σ Lithography Ellipses",
             fontsize=8.0, fontweight="bold", va="top", ha="left", color=fg)
    fig.legend(
        handles=leg_handles_a_vis,
        loc="upper center",
        bbox_to_anchor=(0.485, 0.955),
        ncol=5,
        frameon=False,
        fontsize=6.3,
        labelcolor=fg,
        handlelength=1.45,
        handletextpad=0.35,
        columnspacing=1.10,
    )

    # Shared discrete 10-band (5% step) colorbar placed cleanly in the right margin
    pos_a4 = ax_a4.get_position()
    cax = fig.add_axes([0.938, pos_a4.y0, 0.015, pos_a4.height])
    cb = fig.colorbar(
        plt.cm.ScalarMappable(norm=norm_10, cmap=cmap_10),
        cax=cax, orientation="vertical",
        ticks=[0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
        boundaries=levels_10,
        spacing="uniform",
        drawedges=True,
    )
    cb.dividers.set_color(spine_col)
    cb.dividers.set_linewidth(0.35)
    cb.set_ticklabels(["50%", "60%", "70%", "80%", "90%", "100%"])
    cb.ax.tick_params(labelsize=7.0, width=0.50, direction="in", colors=fg, pad=2.5)
    cb.outline.set_linewidth(0.50)
    cb.outline.set_edgecolor(spine_col)
    cb.set_label(r"$\mathrm{EE}_V / \mathrm{EE}_V^*$", fontsize=8.0, fontweight="normal", labelpad=3.5, color=fg)

    # ------------------------------------------------------------------
    # ROW 2: Panel (b) — Directional 5% tolerance widths across all 21 optima
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(outer[1])
    ax_b.set_facecolor(ax_bg)
    for sp_obj in ax_b.spines.values():
        sp_obj.set_edgecolor(spine_col)

    x = np.arange(len(b3))
    dp_tot = np.array([float(r["deltaP_5pct_total_nm"]) for r in b3])
    dd_tot = np.array([float(r["deltaD_5pct_total_nm"]) for r in b3])
    w_min = np.array([float(r["w_min_total_nm"]) for r in b3])
    labels_b = [pretty_short_label(r) for r in b3]

    bw = 0.34
    ax_b.bar(
        x - bw / 2.0, dp_tot, width=bw,
        color=c_A_fill, edgecolor=c_A, linewidth=0.55,
        label=r"$\delta P_{5\%}$ total width (fixed $D^*$)", zorder=3,
    )
    ax_b.bar(
        x + bw / 2.0, dd_tot, width=bw,
        color=c_C_fill, edgecolor=c_C, linewidth=0.55,
        label=r"$\delta D_{5\%}$ total width (fixed $P^*$)", zorder=3,
    )
    ax_b.scatter(
        x, w_min, s=22, marker="D",
        facecolor=c_B_mk, edgecolor=c_B, linewidths=0.80,
        label=r"$w_{\min}$ (minor principal axis)", zorder=5,
    )

    # Reference guides for 2σ_P (EBL 2 nm, NIL 4 nm, LIL 10 nm) — clean 1-line labels outside right edge
    for (yv, lbl, col) in (
        (2.0, r"EBL $2\sigma_P$ (2 nm)", c_A),
        (4.0, r"NIL $2\sigma_P$ (4 nm)", c_D),
        (10.0, r"LIL $2\sigma_P$ (10 nm)", c_C),
    ):
        ax_b.axhline(yv, color=col, ls="--", lw=0.70, alpha=0.75, zorder=2)
        ax_b.text(
            len(b3) - 0.14, yv, lbl,
            fontsize=6.0, color=col, ha="left", va="center",
            clip_on=False, zorder=4,
        )

    # Divider between Part A (11 broad basins) and Part B (10 global #1 targets)
    ax_b.axvline(10.5, color=c_G, ls=":", lw=0.80, zorder=4)
    ax_b.text(5.0, 290.0, r"Part A: 11 Modal Basins ($\mathrm{EE}_V^{\mathrm{broad}}$)",
              fontsize=6.5, color=fg_sub, ha="center", va="top")
    ax_b.text(15.5, 290.0, r"Part B: Global #1 Targets ($\mathrm{EE}_V^L$ & 9 Gases)",
              fontsize=6.5, color=fg_sub, ha="center", va="top")

    ax_b.set_yscale("log")
    ax_b.set_ylim(0.18, 340.0)
    ax_b.set_yticks([0.2, 0.5, 1, 2, 5, 10, 20, 50])
    ax_b.set_yticklabels(["0.2", "0.5", "1", "2", "5", "10", "20", "50"])
    ax_b.set_xlim(-0.65, len(b3) - 0.35)
    ax_b.set_xticks(x)
    ax_b.set_xticklabels(labels_b, fontsize=6.15, color=fg)
    ax_b.tick_params(axis="x", length=0, pad=2.5)
    ax_b.tick_params(axis="y", colors=fg)
    ax_b.set_ylabel("5% Tolerance Width (nm)", fontweight="normal", color=fg)
    ax_b.set_title("b  Directional 5% Tolerance Widths Across All 21 Optima",
                   loc="left", fontsize=8.0, fontweight="bold", pad=18, color=fg)
    ax_b.grid(True, axis="y", color=grid_col, alpha=0.10)
    ax_b.legend(
        loc="lower center", bbox_to_anchor=(0.50, 1.01),
        frameon=False, labelcolor=fg,
        fontsize=6.2, ncol=3, columnspacing=1.25, handletextpad=0.35,
    )

    # ------------------------------------------------------------------
    # ROW 3: Panel (c) Pareto map (left) & Panel (d) σ-sweep (right)
    # ------------------------------------------------------------------
    gs_cd = gridspec.GridSpecFromSubplotSpec(
        1, 2, subplot_spec=outer[2],
        width_ratios=[1.05, 1.0],
        wspace=0.25,
    )

    # Panel (c): EE_V* vs Connected Area_95
    ax_c = fig.add_subplot(gs_cd[0, 0])
    ax_c.set_facecolor(ax_bg)
    for sp_obj in ax_c.spines.values():
        sp_obj.set_edgecolor(spine_col)

    broad_items = [r for r in b3 if r["metric"] == "EE_V_broad"]
    gas_items = [r for r in b3 if r["metric"] not in ("EE_V_broad", "EE_V_laser")]
    laser_item = [r for r in b3 if r["metric"] == "EE_V_laser"][0]

    pts_b = sorted(
        [(float(r["connectedArea95_nm2"]), float(r["EE_val_901"]), r["basin"]) for r in broad_items],
        key=lambda t: t[0],
        reverse=True,
    )
    pareto = []
    max_ee_so_far = -1.0
    for a_v, e_v, b_v in pts_b:
        if e_v > max_ee_so_far:
            pareto.append((a_v, e_v, b_v))
            max_ee_so_far = e_v
    pareto = sorted(pareto, key=lambda t: t[0])
    ax_c.plot(
        [t[0] for t in pareto], [t[1] for t in pareto],
        color=c_D, lw=1.30, ls="-", alpha=0.88, zorder=2,
        label="Broadband Pareto front",
    )

    ax_c.scatter(
        [float(r["connectedArea95_nm2"]) for r in broad_items],
        [float(r["EE_val_901"]) for r in broad_items],
        s=32, marker="o", facecolor=c_C_mk, edgecolor=c_C, linewidths=0.85,
        label=r"11 $\mathrm{EE}_V^{\mathrm{broad}}$ basins", zorder=4,
    )
    ax_c.scatter(
        [float(r["connectedArea95_nm2"]) for r in gas_items],
        [float(r["EE_val_901"]) for r in gas_items],
        s=30, marker="s", facecolor=c_A_mk, edgecolor=c_A, linewidths=0.85,
        label="9 gas #1 winners", zorder=4,
    )
    ax_c.scatter(
        [float(laser_item["connectedArea95_nm2"])],
        [float(laser_item["EE_val_901"])],
        s=38, marker="^", facecolor=c_B_mk, edgecolor=c_B, linewidths=0.85,
        label=r"$\mathrm{EE}_V^L$ #1 (1|3⁻)", zorder=5,
    )

    # Carefully nudged non-overlapping annotations
    broad_offsets = {
        "0|1":  (-4, -8, "right", "top"),
        "1|0":  (5, -5, "left", "top"),
        "1|1":  (-5, 3, "right", "bottom"),
        "1|2-": (0, 6, "center", "bottom"),
        "1|2+": (-5, -1, "right", "center"),
        "1|3-": (0, -9, "left", "top"),
        "1|3+": (5, -7, "left", "top"),
        "2|2":  (-5, 2, "right", "center"),
        "2|3":  (-5, -6, "right", "top"),
        "2|4":  (-5, -2, "right", "center"),
        "2|5":  (5, 0, "left", "center"),
    }
    for r in broad_items:
        b = r["basin"]
        dx, dy, ha, va = broad_offsets.get(b, (4, 3, "left", "bottom"))
        ax_c.annotate(
            pretty_basin(b),
            (float(r["connectedArea95_nm2"]), float(r["EE_val_901"])),
            xytext=(dx, dy), textcoords="offset points",
            fontsize=6.0, color=fg_sub, ha=ha, va=va, zorder=6,
        )

    gas_short = {
        "EE_V_SF6": "SF₆", "EE_V_SO2": "SO₂", "EE_V_CO2": "CO₂",
        "EE_V_C2H2": "C₂H₂", "EE_V_H2S": "H₂S", "EE_V_CH4": "CH₄",
        "EE_V_C2H4": "C₂H₄", "EE_V_NH3": "NH₃", "EE_V_H2O": "H₂O",
    }
    gas_offsets = {
        "EE_V_SF6":  (-5, 4, "right", "bottom"),
        "EE_V_SO2":  (5, 3, "left", "bottom"),
        "EE_V_CO2":  (0, 6, "center", "bottom"),
        "EE_V_C2H2": (6, 2, "left", "bottom"),
        "EE_V_H2S":  (4, 3, "left", "bottom"),
        "EE_V_CH4":  (-5, 6, "right", "bottom"),
        "EE_V_C2H4": (-6, -2, "right", "center"),
        "EE_V_NH3":  (5, 0, "left", "center"),
        "EE_V_H2O":  (5, 2, "left", "bottom"),
    }
    for r in gas_items:
        gk = r["metric"]
        dx, dy, ha, va = gas_offsets.get(gk, (4, 3, "left", "bottom"))
        ax_c.annotate(
            gas_short[gk],
            (float(r["connectedArea95_nm2"]), float(r["EE_val_901"])),
            xytext=(dx, dy), textcoords="offset points",
            fontsize=6.0, color=c_A, ha=ha, va=va, zorder=6,
        )
    ax_c.annotate(
        r"$\mathrm{EE}_V^L$" + "\n1|3⁻",
        (float(laser_item["connectedArea95_nm2"]), float(laser_item["EE_val_901"])),
        xytext=(6, -2), textcoords="offset points",
        fontsize=6.0, color=c_B, ha="left", va="center", linespacing=1.08, zorder=6,
    )

    ax_c.set_xscale("log")
    ax_c.set_yscale("log")
    ax_c.set_xlim(1.3, 4200.0)
    ax_c.set_ylim(45.0, 9500.0)
    ax_c.set_xticks([3, 10, 30, 100, 300, 1000, 3000])
    ax_c.set_xticklabels(["3", "10", "30", "100", "300", "1K", "3K"])
    ax_c.set_yticks([100, 300, 1000, 3000])
    ax_c.set_yticklabels(["100", "300", "1K", "3K"])
    ax_c.tick_params(colors=fg)
    ax_c.set_xlabel(r"Connected $\mathrm{Area}_{95}$ (nm$^2$)", fontweight="normal", color=fg)
    ax_c.set_ylabel(r"Peak $\mathrm{EE}_V^*$", fontweight="normal", color=fg)
    ax_c.set_title("c  Performance vs. Connected Area₉₅",
                   loc="left", fontsize=8.0, fontweight="bold", pad=4, color=fg)
    ax_c.grid(True, which="major", color=grid_col, alpha=0.10)
    leg_panel_c = ax_c.legend(
        loc="lower left",
        frameon=True, facecolor=leg_bg, framealpha=None, edgecolor="none", labelcolor=fg,
        fontsize=6.0, handletextpad=0.32, labelspacing=0.16, borderpad=0.26,
    )
    leg_panel_c.get_frame().set_facecolor(leg_bg)
    leg_panel_c.get_frame().set_alpha(None)

    # Panel (d): Continuous σ-sweep curves
    ax_d = fig.add_subplot(gs_cd[0, 1])
    ax_d.set_facecolor(ax_bg)
    for sp_obj in ax_d.spines.values():
        sp_obj.set_edgecolor(spine_col)

    by_label = {v["label"]: v for v in sweeps.values()}
    plot_curves = [
        ("EE_V_broad_2|3",         "2|3 broad",                    c_C, 1.35),
        ("EE_V_H2O_winner_2|3",    "2|3 H₂O",                      c_A, 1.15),
        ("EE_V_broad_1|3+",        "1|3⁺ broad",                   c_D, 1.15),
        ("EE_V_broad_1|3-",        "1|3⁻ broad",                   c_B, 1.15),
        ("EE_V_laser_winner_1|3-", r"1|3⁻ $\mathrm{EE}_V^L$",      c_G, 1.00),
    ]

    for lbl_key, disp, col, lw in plot_curves:
        if lbl_key not in by_label:
            continue
        rec = by_label[lbl_key]
        sp = np.asarray(rec["sigmaP"], dtype=float)
        er = np.asarray(rec["expRetPct"], dtype=float)
        p95 = np.asarray(rec["pass95Pct"], dtype=float)
        sp_fine = np.linspace(sp[0], sp[-1], 240)
        er_f = np.clip(Akima1DInterpolator(sp, er)(sp_fine), 0.0, 100.5)
        p95_f = np.clip(Akima1DInterpolator(sp, p95)(sp_fine), 0.0, 100.5)
        ax_d.plot(sp_fine, er_f, color=col, lw=lw, ls="-", label=disp, zorder=3)
        ax_d.plot(sp_fine, p95_f, color=col, lw=max(lw - 0.15, 0.8), ls="--", alpha=0.88, zorder=3)

    for (xv, lbl) in ((1.0, "EBL"), (2.0, "NIL"), (5.0, "LIL")):
        ax_d.axvline(xv, color=c_G, ls=":", lw=0.65, alpha=0.75, zorder=2)
        ax_d.text(xv, 101.5, lbl, fontsize=6.0, color=fg_sub, ha="center", va="bottom")

    ax_d.set_xlim(0.0, 8.0)
    ax_d.set_ylim(0.0, 106.5)
    ax_d.set_xticks([0, 1, 2, 3, 4, 5, 6, 7, 8])
    ax_d.set_yticks([0, 20, 40, 60, 80, 100])
    ax_d.tick_params(colors=fg)
    ax_d.set_xlabel(r"Period Uncertainty $\sigma_P$ (nm; $\sigma_D = 2\sigma_P$)", fontweight="normal", color=fg)
    ax_d.set_ylabel("Retention / Yield (%)", fontweight="normal", color=fg)
    ax_d.set_title("d  Lithography Disorder σ-Sweep",
                   loc="left", fontsize=8.0, fontweight="bold", pad=4, color=fg)
    ax_d.grid(True, color=grid_col, alpha=0.10)

    leg_c = ax_d.legend(
        loc="upper right", bbox_to_anchor=(0.99, 0.87),
        frameon=True, facecolor=leg_bg, framealpha=None,
        edgecolor="none", labelcolor=fg,
        fontsize=6.0, handlelength=1.3, handletextpad=0.35, labelspacing=0.22,
    )
    leg_c.get_frame().set_facecolor(leg_bg)
    leg_c.get_frame().set_alpha(None)
    ax_d.add_artist(leg_c)
    style_handles = [
        Line2D([0], [0], color=fg, lw=1.0, ls="-", label=r"Solid: $\mathrm{E}[\mathrm{EE}_V / \mathrm{EE}_V^*]$"),
        Line2D([0], [0], color=fg, lw=0.9, ls="--", label=r"Dashed: $P_{95\%}$ pass yield"),
    ]
    leg_s = ax_d.legend(
        handles=style_handles,
        loc="lower left", bbox_to_anchor=(0.01, 0.02),
        frameon=True, facecolor=leg_bg, framealpha=None, edgecolor="none", labelcolor=fg,
        fontsize=6.0, handlelength=1.4, handletextpad=0.35, labelspacing=0.20,
    )
    leg_s.get_frame().set_facecolor(leg_bg)
    leg_s.get_frame().set_alpha(None)

    if dark:
        d_dir = OUT_DIR / "dark"
        d_dir.mkdir(parents=True, exist_ok=True)
        out_pdf = d_dir / "fabrication-tolerance-audit.pdf"
        out_png = d_dir / "fabrication-tolerance-audit.png"
        fig.savefig(out_pdf, transparent=True, bbox_inches="tight", pad_inches=0.04)
        fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
        print(f"[FIG] Saved dark (transparent) {out_pdf} and {out_png}")
    else:
        out_pdf = OUT_DIR / "fabrication-tolerance-audit.pdf"
        out_png = OUT_DIR / "fabrication-tolerance-audit.png"
        fig.savefig(out_pdf, transparent=True, bbox_inches="tight", pad_inches=0.04)
        fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
        print(f"[FIG] Saved {out_pdf} and {out_png}")
    plt.close(fig)


def write_table_s20(b123: dict) -> None:
    b1 = b123["B1"]
    b2 = b123["B2"]
    b3 = b123["B3"]

    broad_leff = {r["basin"]: r for r in b1["broadBasinLeff"]}
    opt_sens = {r["metric"]: r for r in b1["optimaSensitivity"]}

    lines = [
        r"% Auto-generated by Deliverables/Visualizations/fabrication-tolerance-audit/src/generate_fabrication_tolerance_audit.py",
        r"\begingroup",
        r"\astTableCompact",
        r"\setlength{\tabcolsep}{1.8pt}",
        r"\renewcommand{\arraystretch}{1.14}",
        r"\rowcolors{3}{astTableRow}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        (
            r"\thdr{\tstackl{Basin /}{Target ($\#1$)}} & "
            r"\thdr{\tstack{$\kappa_V$ /}{Bare Au}} & "
            r"\thdr{\tstack{$\mathrm{EE}_V^{\ast}$}{$L_{\text{eff}}$ · Gain}} & "
            r"\thdr{\tstack{$\delta P_{5\%}$}{($-/+$ nm)}} & "
            r"\thdr{\tstack{$\delta D_{5\%}$}{($-/+$ nm)}} & "
            r"\thdr{\tstack{$w_{\min}\!\times\!w_{\max}$}{($\theta$, deg)}} & "
            r"\thdr{\tstack{$\mathrm{Area}_{95}$}{($\text{nm}^2$)}} & "
            r"\thdr{\tstack{EBL (1,2)}{$\mathbb{E}$ / $P_{95\%}$}} & "
            r"\thdr{\tstack{NIL (2,4)}{$\mathbb{E}$ / $P_{95\%}$}} & "
            r"\thdr{\tstack{LIL (5,8)}{$\mathbb{E}$ / $P_{95\%}$}} \\"
        ),
        r"\midrule",
        r"\rowcolor{astTableSubhead}",
        (
            f"\\multicolumn{{10}}{{l}}{{\\tpanel{{Part A: Eleven Modal Basins Under Broadband "
            f"$\\mathrm{{EE}}_V^{{\\text{{broad}}}}$ ($\\mathrm{{EE}}_V^{{\\text{{bare Au}},\\text{{broad}}}} = "
            f"{b2['EEV_bare_broad']:.4f}$; $\\kappa_V$ listed in Col.\\ 2)}}}} \\\\"
        ),
    ]

    for idx, r in enumerate(b3):
        if idx == 11:
            lines.extend([
                r"\midrule",
                r"\rowcolor{astTableSubhead}",
                r"\multicolumn{10}{l}{\tpanel{Part B: Global $\#1$ Optima for $\mathrm{EE}_V^L$ and Nine Volatile Gas Analytes ($\mathrm{EE}_V^{\text{bare Au}}$ listed in Col.\ 2)}} \\",
            ])

        lbl_tex, is_bold = latex_basin_metric(r)
        if r["metric"] == "EE_V_broad":
            bl = broad_leff[r["basin"]]
            col2 = f"${bl['kappaV']:.4f}$"
            leff_mm = bl["L_eff_mm"]
            gain_x = bl["gainOverBare"]
        else:
            osr = opt_sens[r["metric"]]
            col2 = f"${osr['bare_EEV']:.3f}$"
            leff_mm = osr["L_eff_mm"]
            gain_x = osr["gainOverBare"]

        ee_s = fmt_ee(float(r["EE_val_4102"]))
        if is_bold and r["basin"] == "1|3-":
            ee_top = f"\\textbf{{${ee_s}$}}"
        else:
            ee_top = f"${ee_s}$"
        col3 = f"\\tstack{{{ee_top}}}{{\\astTableSub{{${leff_mm:.2f}$\\,mm · ${gain_x:.0f}\\times$}}}}"

        dp_t = float(r["deltaP_5pct_total_nm"])
        dp_m = float(r["deltaP_5pct_minus_nm"])
        dp_p = float(r["deltaP_5pct_plus_nm"])
        dd_t = float(r["deltaD_5pct_total_nm"])
        dd_m = float(r["deltaD_5pct_minus_nm"])
        dd_p = float(r["deltaD_5pct_plus_nm"])

        dp_top = f"\\textbf{{${fmt_width(dp_t)}$}}" if (r["metric"] == "EE_V_broad" and r["basin"] == "2|3") else f"${fmt_width(dp_t)}$"
        dd_top = f"\\textbf{{${fmt_width(dd_t)}$}}" if (r["metric"] == "EE_V_broad" and r["basin"] == "2|3") else f"${fmt_width(dd_t)}$"
        col4 = f"\\tstack{{{dp_top}}}{{\\astTableSub{{${fmt_width(dp_m)}/{fmt_width(dp_p)}$}}}}"
        col5 = f"\\tstack{{{dd_top}}}{{\\astTableSub{{${fmt_width(dd_m)}/{fmt_width(dd_p)}$}}}}"

        w_min = float(r["w_min_total_nm"])
        w_max = float(r["w_max_total_nm"])
        theta = float(r["theta_deg"])
        col6 = f"\\tstack{{${fmt_width(w_min)}\\!\\times\\!{fmt_width(w_max)}$}}{{\\astTableSub{{${theta:.1f}^\\circ$}}}}"

        a95_s = fmt_area(float(r["connectedArea95_nm2"]))
        col7 = f"\\textbf{{${a95_s}$}}" if (r["metric"] == "EE_V_broad" and r["basin"] == "2|3") else f"${a95_s}$"

        def fmt_prof(pk: str, bold_it: bool = False) -> str:
            pr = r["profiles"][pk]
            et = f"${pr['expRetPct']:.1f}\\%$"
            pt = f"${pr['pass95Pct']:.1f}\\%$"
            if bold_it:
                et = f"\\textbf{{{et}}}"
            return f"\\tstack{{{et}}}{{\\astTableSub{{{pt}}}}}"

        bold_23 = (r["metric"] == "EE_V_broad" and r["basin"] == "2|3")
        col8 = fmt_prof("EBL_1_2", bold_23)
        col9 = fmt_prof("NIL_2_4", bold_23)
        col10 = fmt_prof("LIL_5_8", bold_23)

        lines.append(
            f"{lbl_tex} & {col2} & {col3} & {col4} & {col5} & {col6} & {col7} & {col8} & {col9} & {col10} \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "fabrication-tolerance-baseline.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    tables_only = "--tables-only" in sys.argv
    configure_style()
    b123 = json.loads((AUDIT_DIR / "b1_b2_b3.json").read_text(encoding="utf-8"))
    viz = json.loads((AUDIT_DIR / "b3_tolerance_viz_data.json").read_text(encoding="utf-8"))
    if not tables_only:
        build_figure(b123, viz, dark=False)
        if os.environ.get("PUB_EXPORT_DARK") == "1":
            build_figure(b123, viz, dark=True)
    write_table_s20(b123)
    print("[DONE] generate_fabrication_tolerance_audit.py completed.")


if __name__ == "__main__":
    main()
