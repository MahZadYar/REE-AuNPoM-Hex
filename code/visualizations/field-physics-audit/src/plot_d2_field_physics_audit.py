#!/usr/bin/env python3
"""
Generate Study D2 Publication Summary Figure: field-physics-audit.{pdf,png}
============================================================================
Reads strictly from:
    Codebase/utilities/audits/results_d2/d2_3d_field_physics_audit.json

Exports (16.2 cm physical width, Fira Sans, OKHSL palette per STYLE.md):
    Deliverables/Visualizations/field-physics-audit/out/field-physics-audit.{pdf,png}

Panels:
  (a) Cumulative EE_V fraction vs. distance from Au (d_Au) & gas vdW standoff (R0-2.2)
  (b) Four-zone spatial energy partition across 9 EE_V^broad basins + H2O 2|3 (R0-2.2)
  (c) Exact SO(3) depolarization sensitivity: co-pol yy & unpolarized vs. rho_dep (R0-4.1)
  (d) C3-rotated cross-polarized ratio EE_yx / EE_yy vs. dipolar 1/3 limit (R0-1.4)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from scipy.interpolate import Akima1DInterpolator

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
JSON_PATH = REPO_ROOT / "Codebase" / "utilities" / "audits" / "results_d2" / "d2_3d_field_physics_audit.json"
OUT_DIR = THIS_DIR.parent / "out"

# OKHSL canonical tokens (STYLE.md §1)
A40 = "#241ec3"
A60 = "#5d78da"
A80 = "#a7bbf9"
B40 = "#5d00a6"
B50 = "#7f00e0"
B60 = "#994ef3"
B80 = "#c8aef9"
C40 = "#005350"
C60 = "#27928d"
C70 = "#48b2ac"
C80 = "#6bd1cb"
D60 = "#a77600"
D70 = "#c9942c"
D80 = "#ebb34f"
D90 = "#fcd99f"
G30 = "#2e2e2e"
G50 = "#636363"
G70 = "#9e9e9e"
G90 = "#dedede"


def register_fira_fonts() -> None:
    """Register Fira Sans system/user fonts if present (consistent with nearfield-2d)."""
    candidates = [
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
    ]
    for root in candidates:
        if not root.exists():
            continue
        for fp in root.rglob("*Fira*"):
            if fp.suffix.lower() in (".ttf", ".otf"):
                try:
                    font_manager.fontManager.addfont(str(fp))
                except Exception:
                    pass


def _find_rec(records: list[dict], group: str, basin: str) -> dict:
    for r in records:
        if r["group"] == group and r["basin"] == basin:
            return r
    raise KeyError(f"Missing ({group}, {basin})")


def _fmt_basin(b: str) -> str:
    return b.replace("-", "−")


def main() -> None:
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
        "axes.edgecolor": "black",
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.major.width": 0.50,
        "ytick.major.width": 0.50,
        "xtick.minor.width": 0.35,
        "ytick.minor.width": 0.35,
        "xtick.major.size": 2.8,
        "ytick.major.size": 2.8,
        "xtick.minor.size": 1.6,
        "ytick.minor.size": 1.6,
    })

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    records = data["records"]

    # 16.2 cm double-column canvas (STYLE.md §4.1)
    fig_w_in = 16.2 / 2.54
    fig_h_in = 11.8 / 2.54
    plt.rcParams["axes.facecolor"] = (1.0, 1.0, 1.0, 0.10)
    plt.rcParams["figure.facecolor"] = "none"
    fig = plt.figure(figsize=(fig_w_in, fig_h_in), facecolor="none")
    fig.suptitle(
        "3D Complex Field Physics Audit Across Archived COMSOL Modal Optima",
        fontsize=9.0, fontweight="bold", color="black", y=0.975,
    )

    gs = fig.add_gridspec(
        2, 2,
        left=0.078, right=0.985, top=0.895, bottom=0.095,
        wspace=0.255, hspace=0.40,
    )

    # =========================================================================
    # Panel (a): Cumulative EE_V vs. distance from Au (d_Au) & vdW standoff
    # =========================================================================
    ax_a = fig.add_subplot(gs[0, 0])
    d_keys = ["0.2", "0.3", "0.5", "1", "2", "5", "10", "20", "50", "100", "200", "500", "1000", "3000"]
    d_vals = np.array([float(k) for k in d_keys])
    log_d = np.log10(d_vals)
    log_d_dense = np.linspace(log_d[0], log_d[-1], 400)
    d_dense = 10.0 ** log_d_dense

    curves_a = [
        ("EEvL",     "1|1",  "1|1 (L)",       G50,  G90, ":",  1.10, "o", 2.7),
        ("EEvL",     "1|0",  "1|0 (L)",       D60,  D90, "--", 1.05, "s", 2.6),
        ("EEvBroad", "1|3-", "1|3− (broad)",  B50,  B80, "-",  1.15, "^", 2.8),
        ("EEvBroad", "1|3+", "1|3+ (broad)",  B60,  B80, "-",  1.05, "v", 2.8),
        ("EEvBroad", "2|3",  "2|3 (broad)",   A40,  A80, "-",  1.15, "D", 2.5),
        ("EEvH2O",   "2|3",  "2|3 (H₂O)",     C60,  C80, "-",  1.25, "p", 3.1),
        ("EEvBroad", "2|5",  "2|5 (broad)",   D70,  D90, "-",  1.05, "<", 2.8),
    ]
    ax_a.axvspan(0.3, 0.5, facecolor=(0.0, 0.0, 0.0, 0.10), edgecolor="none", zorder=1)
    ax_a.axvline(5.0, color=D70, linestyle="--", linewidth=0.55, alpha=0.80, zorder=2)

    for grp, bsn, lbl, col, mfc_col, ls, lw, mrk, ms in curves_a:
        rec = _find_rec(records, grp, bsn)
        y = np.array([100.0 * rec["spatial_shells"]["cum_d_Au"][k]["ee_frac"] for k in d_keys])
        y_smooth = np.clip(Akima1DInterpolator(log_d, y, method="makima")(log_d_dense), 0.0, 100.0)
        z_line = 4 if grp == "EEvH2O" else 3
        ax_a.plot(d_dense, y_smooth, color=col, linestyle=ls, linewidth=lw, zorder=z_line)
        ax_a.plot(
            d_vals, y, linestyle="none", marker=mrk, markersize=ms,
            markeredgecolor=col, markerfacecolor=mfc_col, markeredgewidth=0.80,
            alpha=0.80, zorder=z_line + 0.2,
        )
        ax_a.plot(
            [], [], color=col, linestyle=ls, linewidth=lw, marker=mrk, markersize=ms,
            markeredgecolor=col, markerfacecolor=mfc_col, markeredgewidth=0.80,
            label=lbl,
        )

    ax_a.set_xscale("log")
    ax_a.set_xlim(0.2, 3000.0)
    ax_a.set_ylim(-2.0, 105.0)
    ax_a.set_xticks([0.3, 1, 5, 20, 100, 500, 3000])
    ax_a.set_xticklabels(["0.3", "1", "5", "20", "100", "500", "3000"])
    ax_a.set_yticks([0, 25, 50, 75, 100])
    ax_a.grid(True, which="major", color="black", alpha=0.10, linewidth=0.50)
    ax_a.set_xlabel("Distance from Au Surface $d_{\\mathrm{Au}}$ (nm)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_a.set_ylabel("Cumulative $\\mathrm{EE}_V$ Share (%)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_a.tick_params(labelsize=7.0)
    ax_a.set_title("(a)  Spatial Shell & vdW Standoff", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)

    vdw_losses = [100.0 * (1.0 - r["spatial_shells"]["cum_d_Au"]["0.5"]["ee_frac"]) for r in records]
    # Note: cum_d_Au["0.5"] is the loss inside 0.5 nm (retained = 1 - ee_frac)
    vdw_inside = [100.0 * r["spatial_shells"]["cum_d_Au"]["0.5"]["ee_frac"] for r in records]
    ax_a.annotate(
        f"vdW 0.5 nm\n{min(vdw_inside):.1f}–{max(vdw_inside):.1f}%\ninside",
        xy=(0.45, 78.0), xytext=(0.68, 92.0),
        fontsize=6.0, color=D60, ha="left", va="top",
        arrowprops=dict(arrowstyle="->", color=D70, lw=0.55, shrinkA=1, shrinkB=1),
        zorder=5,
    )
    ax_a.annotate(
        "5 nm gap",
        xy=(5.0, 56.0), xytext=(1.55, 66.0),
        fontsize=6.3, color=D60, ha="center", va="center",
        arrowprops=dict(arrowstyle="->", color=D70, lw=0.60, shrinkA=1, shrinkB=1),
        zorder=5,
    )
    ax_a.legend(
        loc="lower right", fontsize=6.2, frameon=True, facecolor="white",
        edgecolor="none", framealpha=0.50, handlelength=1.4, labelspacing=0.22,
        borderpad=0.35, ncol=2, columnspacing=0.7,
    )

    # =========================================================================
    # Panel (b): 4-zone mutually exclusive spatial partition (EE_V^broad + H2O)
    # =========================================================================
    ax_b = fig.add_subplot(gs[0, 1])
    b_order = [
        ("EEvBroad", "1|1",  "1|1"),
        ("EEvBroad", "1|2-", "1|2−"),
        ("EEvBroad", "1|2+", "1|2+"),
        ("EEvBroad", "1|3-", "1|3−"),
        ("EEvBroad", "1|3+", "1|3+"),
        ("EEvBroad", "2|2",  "2|2"),
        ("EEvBroad", "2|3",  "2|3"),
        ("EEvBroad", "2|4",  "2|4"),
        ("EEvBroad", "2|5",  "2|5"),
        ("EEvH2O",   "2|3",  "2|3\n(H₂O)"),
    ]
    x_pos = np.arange(len(b_order))
    gap_v, low_v, up_v, plm_v = [], [], [], []
    for grp, bsn, _ in b_order:
        z = _find_rec(records, grp, bsn)["spatial_shells"]["zones"]
        gap_v.append(100.0 * z["gap_core_z20_rnp"]["ee_frac"])
        low_v.append(100.0 * z["lower_nf_d50"]["ee_frac"])
        up_v.append(100.0 * z["upper_nf_d50"]["ee_frac"])
        plm_v.append(100.0 * z["open_plume_gt50"]["ee_frac"])
    gap_v, low_v, up_v, plm_v = map(np.array, (gap_v, low_v, up_v, plm_v))

    bw = 0.68
    ax_b.bar(x_pos, gap_v, bw, color=A40, label="Gap core ($z_{\\mathrm{rel}} \\leq 20$ nm)", zorder=3)
    ax_b.bar(x_pos, low_v, bw, bottom=gap_v, color=C60, label="Lower NF ($d_{\\mathrm{Au}} \\leq 50$ nm)", zorder=3)
    ax_b.bar(x_pos, up_v, bw, bottom=gap_v + low_v, color=B60, label="Upper NF ($d_{\\mathrm{sph}} \\leq 50$ nm)", zorder=3)
    ax_b.bar(x_pos, plm_v, bw, bottom=gap_v + low_v + up_v, color=D80, label="Open plume ($> 50$ nm)", zorder=3)

    # Subtle separator before H2O bar
    ax_b.axvline(8.5, color=G50, linestyle=":", linewidth=0.55, zorder=4)

    for i, gv in enumerate(gap_v):
        ax_b.text(i, gv * 0.5, f"{gv:.0f}", ha="center", va="center", fontsize=6.0, color="white", fontweight="normal", zorder=5)

    ax_b.set_xlim(-0.6, len(b_order) - 0.4)
    ax_b.set_ylim(0.0, 128.0)
    ax_b.set_xticks(x_pos)
    ax_b.set_xticklabels([lbl for _, _, lbl in b_order], fontsize=6.5)
    ax_b.set_yticks([0, 25, 50, 75, 100])
    ax_b.grid(True, axis="y", color="black", alpha=0.10, linewidth=0.50, zorder=1)
    ax_b.tick_params(axis="x", length=0, pad=2.5)
    ax_b.tick_params(axis="y", labelsize=7.0)
    ax_b.set_xlabel("Two-Wavelength Modal Optimum (Basin)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_b.set_ylabel("Spatial Region Share (%)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_b.set_title("(b)  Four-Zone EE Partition (Two-Frequency)", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)
    ax_b.legend(
        loc="upper center", bbox_to_anchor=(0.5, 0.995), ncol=2,
        fontsize=6.0, frameon=True, facecolor="white", edgecolor="none", framealpha=0.50,
        handlelength=1.0, columnspacing=0.85, labelspacing=0.22, borderpad=0.2,
    )

    # =========================================================================
    # Panel (c): Exact SO(3) Depolarization Sensitivity (yy & unpol)
    # =========================================================================
    ax_c = fig.add_subplot(gs[1, 0])
    rhos = np.array([0.0, 0.05, 0.13, 0.25, 0.50, 0.75])
    rkeys = [f"{r:g}" for r in rhos]

    ax_c.axvspan(0.0, 0.13, facecolor=(0.0, 0.0, 0.0, 0.10), edgecolor="none", zorder=1)
    ax_c.axhline(1.0, color=G50, linestyle=":", linewidth=0.55, zorder=2)

    # Plot full envelope of all 9 EEvBroad + 11 EEvL for co-pol yy and unpolarized/yy
    broad_recs = [r for r in records if r["group"] == "EEvBroad"]
    h2o_rec = _find_rec(records, "EEvH2O", "2|3")
    yy_mat = np.array([[r["depolarization"]["ratio_to_iso_yy_by_rho"][k] for k in rkeys] for r in broad_recs])
    unp_mat = np.array([[r["cross_pol_c3"]["unpol_over_yy_by_rho"][k] for k in rkeys] for r in broad_recs])
    rho_dense = np.linspace(rhos[0], rhos[-1], 240)
    _mk = lambda yv: Akima1DInterpolator(rhos, yv, method="makima")(rho_dense)

    yy_mean = yy_mat.mean(axis=0)
    unp_mean = unp_mat.mean(axis=0)

    ax_c.fill_between(rho_dense, _mk(yy_mat.min(axis=0)), _mk(yy_mat.max(axis=0)), color=A60, alpha=0.30, lw=0, zorder=3)
    ax_c.plot(rho_dense, _mk(yy_mean), color=A40, lw=1.20, zorder=5)
    ax_c.plot(rhos, yy_mean, linestyle="none", marker="o", ms=3.2, mec=A40, mfc=A80, mew=0.85, zorder=5.2)
    ax_c.plot([], [], color=A40, lw=1.20, marker="o", ms=3.2, mec=A40, mfc=A80, mew=0.85,
              label="Co-pol $\\mathrm{EE}_V^{yy}(\\rho_{\\mathrm{dep}})/\\mathrm{EE}_V^{yy}(0)$")

    # Highlight 1|1 (broad) max slope & H2O 2|3
    r11b = _find_rec(records, "EEvBroad", "1|1")
    y_11b = np.array([r11b["depolarization"]["ratio_to_iso_yy_by_rho"][k] for k in rkeys])
    max_copol_pct = 100.0 * (y_11b[-1] - 1.0)
    ax_c.plot(rho_dense, _mk(y_11b), color=B50, lw=0.90, ls="--", zorder=4)
    ax_c.plot(rhos, y_11b, linestyle="none", marker="s", ms=3.0, mec=B50, mfc=B80, mew=0.85, zorder=4.2)
    ax_c.plot([], [], color=B50, lw=0.90, ls="--", marker="s", ms=3.0, mec=B50, mfc=B80, mew=0.85,
              label=f"Max co-pol drift (1|1 broad: +{max_copol_pct:.1f}%)")

    ax_c.fill_between(rho_dense, _mk(unp_mat.min(axis=0)), _mk(unp_mat.max(axis=0)), color=C70, alpha=0.30, lw=0, zorder=3)
    ax_c.plot(rho_dense, _mk(unp_mean), color=C60, lw=1.20, zorder=5)
    ax_c.plot(rhos, unp_mean, linestyle="none", marker="D", ms=3.0, mec=C60, mfc=C80, mew=0.85, zorder=5.2)
    ax_c.plot([], [], color=C60, lw=1.20, marker="D", ms=3.0, mec=C60, mfc=C80, mew=0.85,
              label="Unpol $\\mathrm{EE}_V^{\\mathrm{unpol}}/\\mathrm{EE}_V^{yy}$ (same $\\rho_{\\mathrm{dep}}$)")

    # Annotate H2O 2|3 endpoints subtly
    ax_c.text(0.065, 1.385, "Gas\nbands", fontsize=6.2, color=C40, ha="center", va="top")
    ax_c.text(
        0.02, 0.725,
        "9-basin $\\mathrm{EE}_V^{\\mathrm{broad}}$: Spearman $\\rho_S = 1.000$\n(100% #1 winner invariance, $\\rho_{\\mathrm{dep}} \\in [0, 0.75]$)",
        fontsize=6.2, color=G30, ha="left", va="bottom",
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(1.0, 1.0, 1.0, 0.50), edgecolor="none"),
    )

    ax_c.set_xlim(-0.015, 0.765)
    ax_c.set_ylim(0.70, 1.42)
    ax_c.set_xticks([0.0, 0.13, 0.25, 0.50, 0.75])
    ax_c.set_xticklabels(["0", "0.13", "0.25", "0.50", "0.75"])
    ax_c.set_yticks([0.8, 1.0, 1.2, 1.4])
    ax_c.grid(True, which="major", color="black", alpha=0.10, linewidth=0.50)
    ax_c.set_xlabel("Depolarization Ratio $\\rho_{\\mathrm{dep}}$", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_c.set_ylabel("Relative $\\mathrm{EE}_V$ Ratio", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_c.tick_params(labelsize=7.0)
    ax_c.set_title("(c)  SO(3) Depolarization Sensitivity (Eq. 3)", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)
    ax_c.legend(
        loc="upper right", fontsize=6.2, frameon=True, facecolor="white",
        edgecolor="none", framealpha=0.50, handlelength=1.4, labelspacing=0.25, borderpad=0.32,
    )

    # =========================================================================
    # Panel (d): Cross-polarized EE_yx / EE_yy via C3 rotation vs. 1/3 limit
    # =========================================================================
    ax_d = fig.add_subplot(gs[1, 1])
    basins_11 = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"]
    xb = np.arange(len(basins_11))

    y_eevl = [100.0 * _find_rec(records, "EEvL", b)["cross_pol_c3"]["yx_over_yy_iso"] for b in basins_11]
    y_broad_map = {b: 100.0 * _find_rec(records, "EEvBroad", b)["cross_pol_c3"]["yx_over_yy_iso"] for b in basins_11[2:]}
    y_h2o = 100.0 * h2o_rec["cross_pol_c3"]["yx_over_yy_iso"]

    ax_d.axhline(100.0 / 3.0, color=D70, linestyle="--", linewidth=0.95, zorder=2, label="Dipolar limit $1/3$ (33.33%)")

    x_eevl, h_eevl, w_eevl = [], [], []
    x_br, h_br, w_br = [], [], []
    for i, b in enumerate(basins_11):
        if i < 2:
            x_eevl.append(xb[i])
            h_eevl.append(y_eevl[i])
            w_eevl.append(0.42)
        elif b == "2|3":
            bw3 = 0.25
            x_eevl.append(xb[i] - bw3)
            h_eevl.append(y_eevl[i])
            w_eevl.append(bw3)
            x_br.append(xb[i])
            h_br.append(y_broad_map[b])
            w_br.append(bw3)
        else:
            bw2 = 0.36
            x_eevl.append(xb[i] - 0.5 * bw2)
            h_eevl.append(y_eevl[i])
            w_eevl.append(bw2)
            x_br.append(xb[i] + 0.5 * bw2)
            h_br.append(y_broad_map[b])
            w_br.append(bw2)

    ax_d.bar(x_eevl, h_eevl, width=w_eevl, color=B50, edgecolor="none",
             label="$\\mathrm{EE}_V^L$ (11 basins, $\\lambda_L=785$ nm)", zorder=3)
    ax_d.bar(x_br, h_br, width=w_br, color=A40, edgecolor="none",
             label="$\\mathrm{EE}_V^{\\mathrm{broad}}$ (9 basins, two-freq)", zorder=3)
    ax_d.bar([8 + 0.25], [y_h2o], width=0.25, color=C60, edgecolor="none",
             label="2|3 (H₂O: 33.16%)", zorder=3)

    c6_max = max(abs(r["cross_pol_c3"]["c6_xx_vs_yy_diff_pct"]) for r in records)
    c3_min = 100.0 * min(min(r["cross_pol_c3"]["hit_rate_p120"], r["cross_pol_c3"]["hit_rate_m120"]) for r in records)
    c3_max = 100.0 * max(max(r["cross_pol_c3"]["hit_rate_p120"], r["cross_pol_c3"]["hit_rate_m120"]) for r in records)
    ax_d.text(
        0.975, 0.045,
        f"$C_6$ check: $|\\mathrm{{EE}}_{{xx}}-\\mathrm{{EE}}_{{yy}}|/\\mathrm{{EE}}_{{yy}} \\leq {c6_max:.2f}\\%$\n"
        f"$C_3$ tet hit rate: {c3_min:.2f}–{c3_max:.2f}%",
        transform=ax_d.transAxes, ha="right", va="bottom", fontsize=6.0, color=G30,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(1.0, 1.0, 1.0, 0.75), edgecolor="none"),
        zorder=6,
    )

    ax_d.set_xlim(-0.55, 10.55)
    ax_d.set_ylim(26.5, 34.4)
    ax_d.set_xticks(xb)
    ax_d.set_xticklabels([_fmt_basin(b) for b in basins_11], fontsize=6.5)
    ax_d.set_yticks([27, 29, 31, 33])
    ax_d.tick_params(axis="x", length=0, pad=2.5)
    ax_d.grid(True, which="major", axis="y", color="black", alpha=0.10, linewidth=0.50, zorder=1)
    ax_d.set_xlabel("Modal Basin ($m|n_p^{\\pm}$)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_d.set_ylabel("Cross-Pol Ratio $\\mathrm{EE}_{yx}/\\mathrm{EE}_{yy}$ (%)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_d.tick_params(axis="y", labelsize=7.0)
    ax_d.set_title("(d)  Cross-Pol Channel via C₃ Rotation (ρ = 0)", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)
    leg_d = ax_d.legend(
        loc="lower right", bbox_to_anchor=(0.98, 0.21), fontsize=6.0, frameon=True,
        facecolor="white", edgecolor="none", framealpha=0.75, handlelength=1.1,
        labelspacing=0.20, borderpad=0.25, ncol=1,
    )
    leg_d.set_zorder(6)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT_DIR / "field-physics-audit.pdf"
    png_path = OUT_DIR / "field-physics-audit.png"
    fig.savefig(pdf_path, format="pdf", facecolor="none", edgecolor="none")
    fig.savefig(png_path, format="png", dpi=300, facecolor="none", edgecolor="none")
    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(fig, OUT_DIR, "field-physics-audit", dpi=300)
        print(f"[field-physics-audit] Saved dark {d_pdf}\n[field-physics-audit] Saved dark {d_png}")
    plt.close(fig)
    print(f"[field-physics-audit] Saved {pdf_path}\n[field-physics-audit] Saved {png_path}")


if __name__ == "__main__":
    main()
