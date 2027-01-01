#!/usr/bin/env python3
"""Generate publication-grade Stage D4c (P-3) SI figure and booktabs LaTeX tables:
  - Deliverables/Visualizations/mirrorless-and-axial-confocal-audit/out/
      mirrorless-and-axial-confocal-audit.{pdf,png}  (16.2 x 16.8 cm, 3x2 composite)
      dark/mirrorless-and-axial-confocal-audit.{pdf,png}  (when PUB_EXPORT_DARK=1)
  - Deliverables/Tables/mirrorless-and-axial-confocal-summary/out/
      mirrorless-brackets-and-stokes-summary.tex
      axial-confinement-and-confocal-summary.tex

Reads strictly from canonical Stage D4c (P-3) archives:
  - Database/Raw/Simulation/d4-physical-realism/p3a_mirrorless_brackets.csv
  - Database/Raw/Simulation/d4-physical-realism/d4c_p3_analytics_summary.json
  - Database/Raw/Simulation/d4-physical-realism/p3c_axial_confocal_audit.json

Conforms strictly to STYLE.md & NOTATION.md:
  - OKHSL palette only, Fira Sans 6.0-9.0 pt print hierarchy (8 pt Regular axis
    labels, 8 pt Bold subplot titles/panel tags, 7 pt Regular ticks).
  - 16.2 cm full-width canvas for 1:1 inclusion at width=\\textwidth in si.tex.
  - Modified Akima ('makima') curves with raw COMSOL knots overlaid for
    continuous series (log10 space on log axes).
  - Grouped column bars (alpha=1.0, edgecolor="none", linewidth=0.0) for discrete categories.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager
import numpy as np
from scipy.interpolate import Akima1DInterpolator

# Canonical paths
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
RAW_D4 = REPO_ROOT / "Database" / "Raw" / "Simulation" / "d4-physical-realism"

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "mirrorless-and-axial-confocal-summary" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TBL_DIR.mkdir(parents=True, exist_ok=True)

# OKHSL Canonical Palette (STYLE.md §1)
A40 = "#241ec3"  # Blue
A60 = "#5d78da"
A80 = "#a7bbf9"
B50 = "#7f00e0"  # Purple
B60 = "#994ef3"
B80 = "#c8aef9"
C40 = "#005350"
C60 = "#27928d"  # Teal
C80 = "#6bd1cb"
D60 = "#a77600"
D70 = "#c9942c"  # Gold
D90 = "#fcd99f"
G30 = "#2e2e2e"
G60 = "#808080"
W = "#ffffff"
K = "#000000"

LIGHTER_FILL = {
    A40: A80,
    B50: B80,
    C60: C80,
    D70: D90,
}

N_SUB_GLASS = 1.454
GAS_KEYS = ["SF6", "SO2", "CO2", "C2H2", "H2S", "CH4", "C2H4", "NH3", "H2O"]
GAS_LABELS = ["SF₆", "SO₂", "CO₂", "C₂H₂", "H₂S", "CH₄", "C₂H₄", "NH₃", "H₂O"]

GEOM_P_NM = {
    "F0": 670.73,
    "F3": 887.77,
    "F1": 904.34,
    "F4": 881.93,
    "F2b": 1218.71,
    "F2": 1232.63,
}


def register_fira_fonts() -> None:
    for root in (
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
    ):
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
        "figure.facecolor": "none",
        "axes.facecolor": (1.0, 1.0, 1.0, 0.10),
        "axes.linewidth": 0.50,
        "axes.edgecolor": K,
        "axes.labelcolor": K,
        "axes.labelsize": 8.0,
        "axes.labelweight": "normal",
        "axes.titlesize": 8.0,
        "axes.titleweight": "bold",
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
        "xtick.major.width": 0.50,
        "ytick.major.width": 0.50,
        "xtick.minor.width": 0.35,
        "ytick.minor.width": 0.35,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "legend.fontsize": 6.0,
        "legend.frameon": True,
        "legend.facecolor": W,
        "legend.framealpha": 0.50,
        "legend.edgecolor": "none",
        "grid.linewidth": 0.50,
        "grid.alpha": 0.10,
        "grid.color": K,
        "savefig.dpi": 300,
    })


def load_p3a_groups() -> dict[str, list[tuple[float, float]]]:
    groups: dict[str, dict[float, float]] = defaultdict(dict)
    with (RAW_D4 / "p3a_mirrorless_brackets.csv").open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") == "ok" and r.get("Flag_PMLPositive") == "1" and r.get("Flag_ATotalPhysical") == "1":
                wl = round(float(r["lambda_nm"]), 4)
                groups[r["caseTag"]][wl] = float(r["EE_V_top_mono"])
    out: dict[str, list[tuple[float, float]]] = {}
    for k, m in groups.items():
        out[k] = sorted(m.items(), key=lambda p: p[0])
    return out


def plot_makima(
    ax: plt.Axes,
    x: np.ndarray,
    y: np.ndarray,
    *,
    log_x: bool = False,
    log_y: bool = False,
    n_dense: int = 420,
    color: str = A40,
    ls: str = "-",
    lw: float = 1.05,
    marker: str | None = "o",
    ms: float = 2.1,
    mfc: str | None = None,
    label: str | None = None,
    zorder: float = 3.0,
) -> None:
    xa = np.asarray(x, float)
    ya = np.asarray(y, float)
    ok = np.isfinite(xa) & np.isfinite(ya)
    if log_x:
        ok &= xa > 0
    if log_y:
        ok &= ya > 0
    xa, ya = xa[ok], ya[ok]
    order = np.argsort(xa)
    xa, ya = xa[order], ya[order]
    xu, idx = np.unique(np.round(xa, 8), return_index=True)
    yu = ya[idx]
    if len(xu) < 2:
        return
    xt = np.log10(xu) if log_x else xu
    yt = np.log10(yu) if log_y else yu
    xdt = np.linspace(xt[0], xt[-1], n_dense)
    if len(xu) >= 3:
        ydt = Akima1DInterpolator(xt, yt, method="makima")(xdt)
    else:
        ydt = np.interp(xdt, xt, yt)
    xd = np.power(10.0, xdt) if log_x else xdt
    yd = np.power(10.0, ydt) if log_y else ydt
    if not log_y:
        yd = np.maximum(0.0, yd)
    ax.plot(xd, yd, color=color, ls=ls, lw=lw, label=label, zorder=zorder)
    if marker is not None:
        resolved_mfc = LIGHTER_FILL.get(color, color) if mfc is None else mfc
        ax.plot(
            xu, yu, color=color, ls="none", marker=marker, ms=ms,
            markeredgecolor=color, markerfacecolor=resolved_mfc,
            markeredgewidth=0.85, zorder=zorder + 0.3,
        )


def fmt_int_tex(v: float) -> str:
    return f"{round(v):,}".replace(",", "{,}")


def build_figure(p3a_grp: dict[str, list[tuple[float, float]]], summary: dict, p3c: dict) -> None:
    fig = plt.figure(figsize=(16.2 / 2.54, 17.2 / 2.54))
    gs = fig.add_gridspec(
        3, 2, hspace=0.42, wspace=0.25,
        left=0.088, right=0.985, top=0.900, bottom=0.056,
    )

    # Panel a: F3 (1|0, D=204 nm) — Auguie 2010 small-sphere SLR suppression on glass
    ax = fig.add_subplot(gs[0, 0])
    ra_a = (math.sqrt(3.0) / 2.0) * GEOM_P_NM["F3"]
    ra_s = N_SUB_GLASS * ra_a
    for vt, col, ls, mk, lbl in [
        ("npom_ref",  A40, "-", "o", "Au-mirror NPoM"),
        ("air_free",  C60, "-", "s", "Free-standing air (top)"),
        ("glass_sub", D70, "-", "D", r"Glass $\mathrm{SiO}_2$ ($n = 1.454$)"),
    ]:
        pts = p3a_grp[f"p3a_F3_{vt}"]
        plot_makima(ax, [p[0] for p in pts], [p[1] for p in pts], log_y=True,
                    color=col, ls=ls, lw=1.1, marker=mk, ms=2.5, label=lbl)
    ax.axvline(785.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.axvline(ra_a, color=C60, ls="--", lw=0.55, alpha=0.75, zorder=1)
    ax.axvline(ra_s, color=D70, ls="--", lw=0.55, alpha=0.80, zorder=1)
    ax.text(ra_a - 5, 7.8e3, r"$\mathrm{RA}_a$", fontsize=6.2, color=C40, va="top", ha="right")
    ax.text(ra_s - 5, 7.8e3, r"$\mathrm{RA}_s$", fontsize=6.2, color=D60, va="top", ha="right")
    ax.set_yscale("log")
    ax.set_ylim(0.8, 1.0e4)
    ax.set_xlim(675, 1175)
    ax.yaxis.set_major_locator(mticker.LogLocator(base=10.0, numticks=5))
    ax.set_xlabel(r"Wavelength $\lambda$ (nm)")
    ax.set_ylabel(r"Monochromatic $\mathrm{EE}_V$ (top 3 $\mu$m)")
    ax.set_title("(a)  Small-Sphere F3 (1|0, D = 204 nm)", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.set_axisbelow(True)

    # Panel b: F2b (2|3 broad, D=802 nm) — strong air SLR + seated-glass invariance
    ax = fig.add_subplot(gs[0, 1])
    ra_a = (math.sqrt(3.0) / 2.0) * GEOM_P_NM["F2b"]
    ra_s2 = N_SUB_GLASS * GEOM_P_NM["F2b"] / 2.0
    for vt, col, ls, mk, mfc, lbl in [
        ("npom_ref",     A40, "-", "o", None, "Au-mirror NPoM"),
        ("air_free",     C60, "-", "s", None, "Free-standing air (top)"),
        ("glass_sub",    D70, "-", "D", None, r"Glass $\mathrm{SiO}_2$ ($n = 1.454$)"),
        ("glass_seated", B50, ":", "v", W,    "Glass seated (5.2 nm)"),
    ]:
        pts = p3a_grp[f"p3a_F2b_{vt}"]
        plot_makima(ax, [p[0] for p in pts], [p[1] for p in pts], log_y=True,
                    color=col, ls=ls, lw=1.1, marker=mk, ms=2.6, mfc=mfc, label=lbl)
    ax.axvline(785.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.axvline(ra_a, color=C60, ls="--", lw=0.55, alpha=0.75, zorder=1)
    ax.axvline(ra_s2, color=D70, ls="--", lw=0.55, alpha=0.70, zorder=1)
    ax.text(ra_s2 + 4, 2.3e3, r"$\mathrm{RA}_s^{(2)}$", fontsize=6.0, color=D60, va="top", ha="left")
    ax.text(ra_a - 4, 2.3e3, r"$\mathrm{RA}_a$", fontsize=6.2, color=C40, va="top", ha="right")
    ax.set_yscale("log")
    ax.set_ylim(0.8, 3.0e3)
    ax.set_xlim(735, 1175)
    ax.yaxis.set_major_locator(mticker.LogLocator(base=10.0, numticks=5))
    ax.set_xlabel(r"Wavelength $\lambda$ (nm)")
    ax.set_ylabel(r"Monochromatic $\mathrm{EE}_V$ (top 3 $\mu$m)")
    ax.set_title("(b)  Super-Rayleigh F2b (2|3, D = 802 nm)", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.set_axisbelow(True)

    # Shared top-row legend bar (clears all curves and Rayleigh-anomaly markers)
    row1_handles = [
        plt.Line2D([0], [0], color=A40, ls="-", lw=1.1, marker="o", ms=2.6,
                   markeredgecolor=A40, markerfacecolor=A80, markeredgewidth=0.85, label="Au-mirror NPoM"),
        plt.Line2D([0], [0], color=C60, ls="-", lw=1.1, marker="s", ms=2.6,
                   markeredgecolor=C60, markerfacecolor=C80, markeredgewidth=0.85, label="Free-standing air (top)"),
        plt.Line2D([0], [0], color=D70, ls="-", lw=1.1, marker="D", ms=2.6,
                   markeredgecolor=D70, markerfacecolor=D90, markeredgewidth=0.85, label=r"Glass $\mathrm{SiO}_2$ ($n = 1.454$)"),
        plt.Line2D([0], [0], color=B50, ls=":", lw=1.1, marker="v", ms=2.7,
                   markeredgecolor=B50, markerfacecolor=W, markeredgewidth=0.85, label="Glass seated (5.2 nm)"),
    ]
    fig.legend(handles=row1_handles, loc="upper center", bbox_to_anchor=(0.535, 0.968),
               ncol=4, frameon=False, fontsize=6.4, handlelength=1.8, columnspacing=1.25)

    # Panel c: Broadband EE_V^broad across F1, F2b, F4, F3 (grouped column bars)
    ax = fig.add_subplot(gs[1, 0])
    metrics = summary["p3b_metrics"]
    g_ord = ["F1", "F2b", "F4", "F3"]
    g_lbls = ["F1\n(1|3⁻)", "F2b\n(2|3 broad)", "F4\n(1|3⁺)", "F3\n(1|0)"]
    xc = np.arange(len(g_ord))
    wc = 0.20
    for j, (vt, col, lbl) in enumerate([
        ("npom_ref",  A40, "NPoM"),
        ("air_free",  C80, "Air (top)"),
        ("air_both",  C40, "Air (both)"),
        ("glass_sub", D70, "Glass"),
    ]):
        vals = [metrics[gt][vt]["EE_V_broad"] for gt in g_ord]
        bars = ax.bar(xc + (j - 1.5) * wc, vals, width=wc * 0.94, color=col,
                      edgecolor="none", linewidth=0.0, alpha=1.0, label=lbl, zorder=3)
        for rect in bars:
            hv = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2.0, hv * 1.18,
                    f"{hv:.0f}" if hv >= 20 else f"{hv:.1f}",
                    ha="center", va="bottom", fontsize=6.0, color=G30, rotation=90)
    ax.set_yscale("log")
    ax.set_ylim(0.5, 3.0e3)
    ax.set_xticks(xc)
    ax.set_xticklabels(g_lbls)
    ax.set_ylabel(r"Broadband $\mathrm{EE}_V^{\mathrm{broad}}$")
    ax.set_title("(c)  Two-Frequency Broadband EE (100–4200 cm⁻¹)", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", ncol=2, fontsize=6.0,
              columnspacing=0.8, handlelength=1.1, handletextpad=0.35)

    # Panel d: Nine-gas best-of-4 volumetric mirror gain
    ax = fig.add_subplot(gs[1, 1])
    b4 = summary["p3b_best4_9gas"]
    xg = np.arange(len(GAS_KEYS))
    wg = 0.25
    for j, (gk_fld, col, lbl) in enumerate([
        ("gain_vs_air_top",  C80, "NPoM / Air (top)"),
        ("gain_vs_air_both", C40, "NPoM / Air (both)"),
        ("gain_vs_glass",    D70, "NPoM / Glass"),
    ]):
        vals = [b4[gk][gk_fld] for gk in GAS_KEYS]
        ax.bar(xg + (j - 1.0) * wg, vals, width=wg * 0.92, color=col,
               edgecolor="none", linewidth=0.0, alpha=1.0, label=lbl, zorder=3)
    ax.axhline(10.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.set_yscale("log")
    ax.set_ylim(1.0, 1.0e3)
    ax.set_xticks(xg)
    ax.set_xticklabels(GAS_LABELS, fontsize=6.6)
    ax.set_ylabel(r"Best-of-4 Mirror Gain Ratio")
    ax.set_title("(d)  Nine-Gas Mirror Gain (Best of F1, F2b, F4, F3)", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", ncol=1, fontsize=6.0,
              handlelength=1.1, labelspacing=0.22)

    # Panel e: Zero-FEM axial density df / d(log10 z)
    ax = fig.add_subplot(gs[2, 0])
    ds_l = {r["basin_label"]: r for r in p3c["datasets"]["EEvL"]}
    ds_b = {r["basin_label"]: r for r in p3c["datasets"]["EEvBroad"]}
    ds_h = p3c["datasets"]["EEvH2O"][0]
    curves = [
        (ds_l["1|3-"], A40, "-",  r"$\mathrm{EE}_V^L$  1|3⁻ ($z_{90}$=1028 nm)"),
        (ds_l["1|1"],  A60, "--", r"$\mathrm{EE}_V^L$  1|1 ($z_{90}$=657 nm)"),
        (ds_b["1|3-"], B50, "-",  r"$\mathrm{EE}_V^{\mathrm{broad}}$ 1|3⁻ ($z_{90}$=21 nm)"),
        (ds_b["2|3"],  C60, "-",  r"$\mathrm{EE}_V^{\mathrm{broad}}$ 2|3 ($z_{90}$=18 nm)"),
        (ds_b["2|5"],  D70, "-.", r"$\mathrm{EE}_V^{\mathrm{broad}}$ 2|5 ($z_{90}$=539 nm)"),
        (ds_h,         C40, "--", r"$\mathrm{EE}_V^{\mathrm{H_2O}}$ 2|3 ($z_{90}$=18 nm)"),
    ]
    for rec, col, ls, lbl in curves:
        z = np.asarray(rec["profile_log"]["centers_nm"], float)
        y = np.asarray(rec["profile_log"]["d_f_dlogz"], float)
        m = (z >= 0.5) & (z <= 3000.0) & (y >= 0.0)
        plot_makima(ax, z[m], y[m], log_x=True, log_y=False,
                    color=col, ls=ls, lw=1.05, marker=None, label=lbl)
    ax.axvline(5.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.axvline(50.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.set_xscale("log")
    ax.set_xlim(0.5, 3000.0)
    ax.set_ylim(0.0, 2.55)
    ax.set_xlabel(r"Height above Au Mirror $z_{\mathrm{rel}}$ (nm)")
    ax.set_ylabel(r"Axial Density $\mathrm{d}f / \mathrm{d}(\log_{10} z)$")
    ax.set_title("(e)  RA Plume vs. Broadband Confinement", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", fontsize=6.0, handlelength=1.45, labelspacing=0.19)

    # Panel f: Spearman rho_S rank stability under thin-cell & confocal PSF weighting
    ax = fig.add_subplot(gs[2, 1])
    rk_l = p3c["rank_stability"]["EEvL_11"]
    rk_b = p3c["rank_stability"]["EEvBroad_9"]
    cats = [
        ("h=0.1\nμm",  rk_l["thin_cell_renorm"]["0.1"]["spearman_rho"],                     rk_b["thin_cell_renorm"]["0.1"]["spearman_rho"]),
        ("h=0.5\nμm",  rk_l["thin_cell_renorm"]["0.5"]["spearman_rho"],                     rk_b["thin_cell_renorm"]["0.5"]["spearman_rho"]),
        ("h=1.0\nμm",  rk_l["thin_cell_renorm"]["1"]["spearman_rho"],                       rk_b["thin_cell_renorm"]["1"]["spearman_rho"]),
        ("G-mir\n0.5", rk_l["gaussian"]["mirror"]["0.5"]["vcell_weighted"]["spearman_rho"], rk_b["gaussian"]["mirror"]["0.5"]["vcell_weighted"]["spearman_rho"]),
        ("G-eq\n0.5",  rk_l["gaussian"]["equator"]["0.5"]["vcell_weighted"]["spearman_rho"],rk_b["gaussian"]["equator"]["0.5"]["vcell_weighted"]["spearman_rho"]),
        ("L-mir\n.75", rk_l["lorentzian"]["mirror"]["0.75"]["vcell_weighted"]["spearman_rho"],rk_b["lorentzian"]["mirror"]["0.75"]["vcell_weighted"]["spearman_rho"]),
        ("L-eq\n.50",  rk_l["lorentzian"]["equator"]["0.50"]["vcell_weighted"]["spearman_rho"],rk_b["lorentzian"]["equator"]["0.50"]["vcell_weighted"]["spearman_rho"]),
        ("L-eq\n.75",  rk_l["lorentzian"]["equator"]["0.75"]["vcell_weighted"]["spearman_rho"],rk_b["lorentzian"]["equator"]["0.75"]["vcell_weighted"]["spearman_rho"]),
    ]
    xr = np.arange(len(cats))
    b1 = ax.bar(xr - 0.19, [c[1] for c in cats], width=0.36, color=A40,
                edgecolor="none", linewidth=0.0, alpha=1.0, label=r"$\mathrm{EE}_V^L$ (11 basins)", zorder=3)
    b2 = ax.bar(xr + 0.19, [c[2] for c in cats], width=0.36, color=C60,
                edgecolor="none", linewidth=0.0, alpha=1.0, label=r"$\mathrm{EE}_V^{\mathrm{broad}}$ (9 basins)", zorder=3)
    ax.axhline(0.95, color=D70, ls="--", lw=0.6, zorder=1)
    for rect in list(b1) + list(b2):
        hv = rect.get_height()
        if hv < 0.90:
            ax.text(rect.get_x() + rect.get_width() / 2.0, hv + 0.010, f"{hv:.2f}",
                    ha="center", va="bottom", fontsize=6.0, color=G30, rotation=90)
    ax.set_xticks(xr)
    ax.set_xticklabels([c[0] for c in cats], fontsize=6.0)
    ax.set_ylim(0.15, 1.22)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel(r"Spearman $\rho_S$ vs. 3 $\mu$m Unweighted")
    ax.set_title("(f)  Ranking Stability Under Axial Weighting ρ(z)", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.50, 1.00), ncol=2,
              fontsize=6.0, handlelength=1.2, columnspacing=1.0)

    out_pdf = OUT_DIR / "mirrorless-and-axial-confocal-audit.pdf"
    out_png = OUT_DIR / "mirrorless-and-axial-confocal-audit.png"
    fig.savefig(out_pdf, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(
            fig, OUT_DIR, "mirrorless-and-axial-confocal-audit",
            dpi=300, bbox_inches="tight", pad_inches=0.04,
        )
        print(f"[FIG] Saved dark {d_pdf} and {d_png}")
    plt.close(fig)
    print(f"[FIG] Saved {out_pdf} and {out_png}")


def write_mirrorless_table(summary: dict) -> None:
    p3a = summary["p3a_brackets"]
    p3b = summary["p3b_metrics"]
    g_tex = {
        "F0":  r"$\text{F0}$ ($\text{0|1}$)",
        "F3":  r"$\text{F3}$ ($\text{1|0}$)",
        "F1":  r"$\text{F1}$ ($\text{1|3}^-$)",
        "F4":  r"$\text{F4}$ ($\text{1|3}^+$)",
        "F2b": r"$\text{F2b}$ ($\text{2|3}$ broad)",
        "F2":  r"$\text{F2}$ ($\text{2|3}$ $\ce{H2O}$)",
    }
    tdiff_map = {"F1": "54.2", "F2b": "69.6", "F4": "55.0", "F3": "14.7"}

    lines = [
        r"% Auto-generated by Deliverables/Visualizations/mirrorless-and-axial-confocal-audit/src/generate_mirrorless_and_axial_confocal_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{2.6pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{8}{l}{\tpanel{Part A: Monochromatic Peak-Recovery Brackets (Top $3\,\mu\text{m}$ $\mathrm{EE}_V$)}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum (Basin)} & \thdr{\tstack{$P, D$}{(nm)}} & \thdr{\tstack{NPoM}{($\lambda$ nm)}} & \thdr{\tstack{Air}{($\lambda$ nm)}} & \thdr{\tstack{Glass}{($\lambda$ nm)}} & \thdr{\tstack{785 Gain}{(A / G)}} & \thdr{\tstack{Peak Gain}{(A / G)}} & \thdr{\tstack{Air /}{Glass}} \\",
        r"\midrule",
    ]
    for gt in ("F0", "F3", "F1", "F4", "F2b", "F2"):
        s = p3a[gt]
        star = r"$^*$" if s["air_free"]["at_edge"] else ""
        lines.append(
            f"{g_tex[gt]} & ${GEOM_P_NM[gt]:.1f},\\,{ {'F0':386.7,'F3':203.7,'F1':749.0,'F4':779.9,'F2b':802.5,'F2':789.0}[gt]:.1f}$ "
            f"& \\tstack{{${fmt_int_tex(s['npom_ref']['raw_peak_val'])}$}}{{\\astTableSub{{${s['npom_ref']['raw_peak_wl_nm']:.1f}$}}}} "
            f"& \\tstack{{${s['air_free']['raw_peak_val']:.1f}$}}{{\\astTableSub{{${s['air_free']['raw_peak_wl_nm']:.0f}${star}}}}} "
            f"& \\tstack{{${s['glass_sub']['raw_peak_val']:.1f}$}}{{\\astTableSub{{${s['glass_sub']['raw_peak_wl_nm']:.0f}$}}}} "
            f"& ${fmt_int_tex(s['gain_785_vs_air'])}\\times$ / ${fmt_int_tex(s['gain_785_vs_glass'])}\\times$ "
            f"& ${s['gain_peak_vs_air']:.1f}\\times$ / ${fmt_int_tex(s['gain_peak_vs_glass'])}\\times$ "
            f"& ${s['air_over_glass_peak']:.1f}\\times$ \\\\"
        )
    lines.extend([
        r"\midrule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{8}{l}{\tpanel{Part B: Full $[100, 4200]\,\text{cm}^{-1}$ Two-Frequency Stokes Backscatter}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum (Basin)} & \thdr{\tstack{$\mathrm{EE}_V^{\text{broad}}$}{NPoM}} & \thdr{\tstack{Air Top}{(Gain)}} & \thdr{\tstack{Air Both}{(Gain)}} & \thdr{\tstack{Glass}{(Gain)}} & \thdr{\tstack{$\mathrm{EE}_S^{\text{broad}}$}{NPoM$^\dagger$}} & \thdr{\tstack{Air / Glass}{Sph.}} & \thdr{\tstack{max $T_{\text{diff}}$}{(G)}} \\",
        r"\midrule",
    ])
    for gt in ("F1", "F2b", "F4", "F3"):
        m = p3b[gt]
        v_np, v_at, v_ab, v_gs = m["npom_ref"]["EE_V_broad"], m["air_free"]["EE_V_broad"], m["air_both"]["EE_V_broad"], m["glass_sub"]["EE_V_broad"]
        s_np, s_at, s_gs = m["npom_ref"]["EE_S_broad"], m["air_free"]["EE_S_broad"], m["glass_sub"]["EE_S_broad"]
        lines.append(
            f"{g_tex[gt]} & ${v_np:.1f}$ & \\tstack{{${v_at:.2f}$}}{{\\astTableSub{{${v_np/v_at:.1f}\\times$}}}} "
            f"& \\tstack{{${v_ab:.2f}$}}{{\\astTableSub{{${v_np/v_ab:.1f}\\times$}}}} & \\tstack{{${v_gs:.2f}$}}{{\\astTableSub{{${v_np/v_gs:.1f}\\times$}}}} "
            f"& ${fmt_int_tex(s_np)}$ & ${s_at:.1f}$ / ${s_gs:.1f}$ & ${tdiff_map[gt]}\\%$ \\\\"
        )
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "mirrorless-brackets-and-stokes-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def write_axial_table(p3c: dict) -> None:
    ds_l = {r["basin_label"]: r for r in p3c["datasets"]["EEvL"]}
    ds_b = {r["basin_label"]: r for r in p3c["datasets"]["EEvBroad"]}
    ds_h = p3c["datasets"]["EEvH2O"][0]
    row_defs = [
        (r"$\mathrm{EE}_V^L$ ($\text{1|3}^-$)",             ds_l["1|3-"]),
        (r"$\mathrm{EE}_V^L$ ($\text{1|3}^+$)",             ds_l["1|3+"]),
        (r"$\mathrm{EE}_V^L$ ($\text{1|0}$)",               ds_l["1|0"]),
        (r"$\mathrm{EE}_V^L$ ($\text{1|1}$)",               ds_l["1|1"]),
        (r"$\mathrm{EE}_V^L$ ($\text{1|2}^-$)",             ds_l["1|2-"]),
        (r"$\mathrm{EE}_V^L$ ($\text{2|3}$)",               ds_l["2|3"]),
        (r"$\mathrm{EE}_V^{\text{broad}}$ ($\text{2|3}$)",  ds_b["2|3"]),
        (r"$\mathrm{EE}_V^{\text{broad}}$ ($\text{2|5}$)",  ds_b["2|5"]),
        (r"$\mathrm{EE}_V^{\text{broad}}$ ($\text{1|3}^-$)",ds_b["1|3-"]),
        (r"$\mathrm{EE}_V^{\text{broad}}$ ($\text{1|3}^+$)",ds_b["1|3+"]),
        (r"$\mathrm{EE}_V^{\ce{H2O}}$ ($\text{2|3}$)",      ds_h),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/mirrorless-and-axial-confocal-audit/src/generate_mirrorless_and_axial_confocal_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Dataset (Basin)} & \thdr{\tstack{$\mathrm{EE}_V$}{($3\,\mu\text{m}$)}} & \thdr{\tstack{$z_{50} / z_{90}$}{(nm)}} & \thdr{\tstack{$f_{\text{cum}}$ (\%)}{$0.1 / 0.5 / 1.0\,\mu\text{m}$}} & \thdr{$\langle\mathrm{EF}\rangle_{[2.5,3]\,\mu\text{m}}$} & \thdr{\tstack{Dil.\ (\%)}{$10 / 50\,\mu\text{m}$}} & \thdr{\tstack{Lor.\ Tail (\%)$^\dagger$}{$\mathrm{NA}=0.50 / 0.25$}} \\",
        r"\midrule",
    ]
    for gi, (lbl, r) in enumerate(row_defs):
        if gi == 6:
            lines.append(r"\midrule")
        q = r["quantiles_nm"]
        tc = r["thin_cell"]
        dl = r["dilution"]
        lm = r["lorentzian"]["mirror"]
        z50_s = f"{q['z_50']:.0f}" if q['z_50'] >= 100 else f"{q['z_50']:.1f}"
        z90_s = f"{q['z_90']:.0f}" if q['z_90'] >= 100 else f"{q['z_90']:.1f}"
        ef_v = r['EF_outer_2500_3000_mean']
        ef_s = f"{ef_v:.1f}" if ef_v >= 10 else f"{ef_v:.2f}"
        lines.append(
            f"{lbl} & ${fmt_int_tex(r['EE_V_g4'])}$ & ${z50_s}$ / ${z90_s}$ "
            f"& ${100*tc['0.1']['f_cum']:.1f}$ / ${100*tc['0.5']['f_cum']:.1f}$ / ${100*tc['1']['f_cum']:.1f}$ "
            f"& ${ef_s}$ "
            f"& ${100*dl['10']['retention_vs_3um_unit']:.1f}$ / ${100*dl['50']['retention_vs_3um_unit']:.1f}$ "
            f"& ${100*lm['0.50']['tail_share_inf_emp']:.2f}$ / ${100*lm['0.25']['tail_share_inf_emp']:.2f}$ \\\\"
        )
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "axial-confinement-and-confocal-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    import sys
    tables_only = "--tables-only" in sys.argv
    configure_style()
    p3a_grp = load_p3a_groups() if not tables_only else None
    summary = json.loads((RAW_D4 / "d4c_p3_analytics_summary.json").read_text(encoding="utf-8"))
    p3c = json.loads((RAW_D4 / "p3c_axial_confocal_audit.json").read_text(encoding="utf-8"))
    if not tables_only:
        build_figure(p3a_grp, summary, p3c)
    write_mirrorless_table(summary)
    write_axial_table(p3c)
    print("[DONE] generate_mirrorless_and_axial_confocal_audit.py completed.")


if __name__ == "__main__":
    main()
