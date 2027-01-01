#!/usr/bin/env python3
"""
Generate Curated 6-Panel Publication Figure: comsol-convergence-audit.{pdf,png}
===============================================================================
Promotes the Batch D3 (Stages C-2b, C-1b, C-1d, C-1e, C-3b, and C-3c) numerical
verification suite into a single publication-grade Supplementary Note S5 visual.

Reads strictly from:
    Database/Raw/Simulation/d3-convergence/
    Codebase/ASSTEROID/docs/palette.json

Exports (16.2 cm x 16.8 cm physical size, Fira Sans, OKHSL palette per STYLE.md):
    Deliverables/Visualizations/comsol-convergence-audit/out/comsol-convergence-audit.{pdf,png}
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager
import numpy as np
from scipy.interpolate import Akima1DInterpolator

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
DATA_DIR = REPO_ROOT / "Database" / "Raw" / "Simulation" / "d3-convergence"
PALETTE_PATH = REPO_ROOT / "Codebase" / "ASSTEROID" / "docs" / "palette.json"
OUT_DIR = THIS_DIR.parent / "out"

CM_TO_IN = 1.0 / 2.54
FIG_W_CM = 16.2
FIG_H_CM = 16.2


def register_fira_fonts() -> None:
    """Register Fira Sans fonts from standard user/system/MiKTeX locations."""
    candidates = [
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
        Path.home() / "AppData/Local/Programs/MiKTeX/fonts/opentype/public/fira",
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


def load_palette() -> dict[str, str]:
    with open(PALETTE_PATH, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    pal: dict[str, str] = {}
    for k, v in raw["anchors"].items():
        pal[k] = v["hex"]
    for k, v in raw["base"].items():
        pal[k] = v["hex"]
    for fam in raw["series"].values():
        for k, v in fam["shades"].items():
            pal[k] = v["hex"]
    return pal


def configure_style(pal: dict[str, str]) -> None:
    register_fira_fonts()
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Fira Sans", "DejaVu Sans"],
            "mathtext.fontset": "custom",
            "mathtext.rm": "Fira Sans",
            "mathtext.it": "Fira Sans:italic",
            "mathtext.bf": "Fira Sans:bold",
            "font.size": 8.0,
            "axes.titlesize": 8.0,
            "axes.titleweight": "bold",
            "axes.labelsize": 8.0,
            "axes.labelweight": "normal",
            "xtick.labelsize": 7.0,
            "ytick.labelsize": 7.0,
            "legend.fontsize": 6.4,
            "axes.linewidth": 0.5,
            "axes.edgecolor": pal["K"],
            "axes.facecolor": (1.0, 1.0, 1.0, 0.10),
            "figure.facecolor": "none",
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": True,
            "ytick.right": True,
            "xtick.major.width": 0.5,
            "ytick.major.width": 0.5,
            "xtick.minor.width": 0.4,
            "ytick.minor.width": 0.4,
            "xtick.major.size": 2.8,
            "ytick.major.size": 2.8,
            "xtick.minor.size": 1.6,
            "ytick.minor.size": 1.6,
            "grid.linewidth": 0.5,
            "grid.color": pal["K"],
            "grid.alpha": 0.10,
            "legend.frameon": True,
            "legend.facecolor": pal["W"],
            "legend.edgecolor": "none",
            "legend.framealpha": 0.50,
            "legend.borderpad": 0.30,
            "legend.handlelength": 1.5,
            "legend.labelspacing": 0.24,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def fval(row: dict[str, str], key: str, default: float = float("nan")) -> float:
    raw = row.get(key, "")
    if raw is None or raw == "" or raw.lower() in ("nan", "none"):
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def safe_pos(vals: np.ndarray, floor: float = 1e-12) -> np.ndarray:
    arr = np.asarray(vals, dtype=float)
    return np.where(np.isfinite(arr), np.maximum(np.abs(arr), floor), np.nan)


def add_panel_title(ax: plt.Axes, tag: str, title: str, pad: float = 4.5) -> None:
    ax.set_title(f"({tag})  {title}", loc="left", fontsize=8.0, fontweight="bold", pad=pad)


def lighter_fill(color_hex: str, pal: dict[str, str]) -> str:
    """Map an OKHSL identifier color to a lighter same-family fill shade (light theme).
    In dark theme, dark_theme.py automatically remaps these shades to darker A30/B30/C30/D30."""
    mapping = {
        pal["A40"].lower(): pal["A80"],
        pal["A50"].lower(): pal["A80"],
        pal["A60"].lower(): pal["A90"],
        pal["B40"].lower(): pal["B80"],
        pal["B50"].lower(): pal["B80"],
        pal["B60"].lower(): pal["B90"],
        pal["B70"].lower(): pal["B90"],
        pal["C40"].lower(): pal["C80"],
        pal["C50"].lower(): pal["C80"],
        pal["C60"].lower(): pal["C80"],
        pal["D50"].lower(): pal["D80"],
        pal["D60"].lower(): pal["D80"],
        pal["D70"].lower(): pal["D90"],
    }
    return mapping.get(color_hex.lower(), pal["G90"])


def plot_makima_curve(
    ax: plt.Axes,
    x: Any,
    y: Any,
    *,
    pal: dict[str, str] | None = None,
    log_x: bool = False,
    log_y: bool = False,
    n_pts: int = 240,
    color: str,
    ls: str = "-",
    lw: float = 1.05,
    alpha: float = 1.0,
    marker: str | None = None,
    ms: float = 3.8,
    mfc: str | None = None,
    mew: float = 0.90,
    label: str | None = None,
    zorder: int = 3,
) -> Any:
    """Connect discrete points smoothly using modified Akima (makima) interpolation,
    while overlaying exact raw data markers separately (outline = identifier color,
    interior = lighter same-family shade in light mode)."""
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    mask = np.isfinite(xa) & np.isfinite(ya)
    if log_x:
        mask &= xa > 0.0
    if log_y:
        mask &= ya > 0.0
    xa, ya = xa[mask], ya[mask]
    if xa.size == 0:
        return None
    order = np.argsort(xa)
    xa, ya = xa[order], ya[order]
    # Remove duplicate x values keeping the first occurrence for Akima1DInterpolator
    _, uniq_idx = np.unique(xa, return_index=True)
    xa_u, ya_u = xa[uniq_idx], ya[uniq_idx]

    if xa_u.size >= 3:
        tx = np.log10(xa_u) if log_x else xa_u
        ty = np.log10(ya_u) if log_y else ya_u
        tx_dense = np.linspace(tx[0], tx[-1], n_pts)
        ty_dense = Akima1DInterpolator(tx, ty, method="makima")(tx_dense)
        xd = 10.0 ** tx_dense if log_x else tx_dense
        yd = 10.0 ** ty_dense if log_y else ty_dense
    else:
        xd, yd = xa_u, ya_u

    if log_x:
        ax.set_xscale("log")
    if log_y:
        ax.set_yscale("log")

    resolved_mfc = mfc if mfc is not None else (lighter_fill(color, pal) if pal is not None else color)

    # Draw smooth makima line; marker outline always carries the identifier color
    ax.plot(xd, yd, color=color, ls=ls, lw=lw, alpha=alpha, zorder=zorder)
    if marker is not None:
        ax.plot(
            xa, ya,
            color=color, ls="none", marker=marker, ms=ms,
            mec=color, mfc=resolved_mfc, mew=mew, alpha=alpha,
            zorder=zorder + 0.2,
        )
    handle = None
    if label is not None:
        handle, = ax.plot(
            [], [],
            color=color, ls=ls, lw=lw, alpha=alpha,
            marker=marker if marker is not None else "none",
            ms=ms, mec=color, mfc=resolved_mfc, mew=mew,
            label=label,
        )
    return handle


def spearman_rho(a: np.ndarray, b: np.ndarray) -> float:
    ra = np.argsort(np.argsort(-a)).astype(float)
    rb = np.argsort(np.argsort(-b)).astype(float)
    da = ra - np.mean(ra)
    db = rb - np.mean(rb)
    denom = float(np.sqrt(np.sum(da * da) * np.sum(db * db)))
    return float(np.sum(da * db) / denom) if denom > 0 else float("nan")


# ---------------------------------------------------------------------------
# Panel (a): Stage C-2b Solver Pivot Sweep & Precision Parity
# ---------------------------------------------------------------------------
def plot_panel_a(ax: plt.Axes, pal: dict[str, str]) -> None:
    sum_rows = read_csv_rows(DATA_DIR / "c2b_field_norms_summary.csv")
    by_tag: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for r in sum_rows:
        by_tag[r["caseTag"]].append(
            (abs(fval(r, "relErr_EE_V")) * 100.0, fval(r, "L2_E_rel") * 100.0)
        )

    def worst(tag: str) -> tuple[int, float, float]:
        vals = by_tag.get(tag, [])
        if not vals:
            return (0, math.nan, math.nan)
        return (len(vals), max(v[0] for v in vals), max(v[1] for v in vals))

    # Full 4/4 survivors (solid lines + filled markers) and partial survivors (hollow markers)
    dp_full_eps, dp_full_ee, dp_full_l2 = [], [], []
    sp_full_eps, sp_full_ee, sp_full_l2 = [], [], []
    sp_off_eps, sp_off_ee = [], []
    partial_pts: list[tuple[float, float, str, str, str]] = []

    for exp in (7, 6, 5, 4):
        eps = 10.0 ** (-exp)
        n_dp, ee_dp, l2_dp = worst(f"cudss_dp_1e-{exp}_ir")
        if n_dp == 4:
            dp_full_eps.append(eps)
            dp_full_ee.append(max(ee_dp, 1e-11))
            dp_full_l2.append(max(l2_dp, 1e-11))
        elif n_dp > 0:
            partial_pts.append((eps, max(ee_dp, 1e-11), pal["A40"], "o", f"F1 only ({n_dp}/4)"))

        n_sp, ee_sp, l2_sp = worst(f"cudss_sp_1e-{exp}_ir")
        if n_sp == 4:
            sp_full_eps.append(eps)
            sp_full_ee.append(max(ee_sp, 1e-11))
            sp_full_l2.append(max(l2_sp, 1e-11))
        elif n_sp > 0:
            partial_pts.append((eps, max(ee_sp, 1e-11), pal["B50"], "s", ""))

        n_sn, ee_sn, _ = worst(f"cudss_sp_1e-{exp}_noir")
        if n_sn == 4:
            sp_off_eps.append(eps)
            sp_off_ee.append(max(ee_sn, 1e-11))
        elif n_sn > 0:
            partial_pts.append((eps, max(ee_sn, 1e-11), pal["D70"], "D", "2/4"))

    # Shaded failure cliff (90% transparent black in light theme; auto-flipped to 90% transparent white in dark)
    ax.axvspan(3e-4, 2e-1, facecolor=(0.0, 0.0, 0.0, 0.10), edgecolor="none", zorder=0)
    ax.axvline(3e-4, color=pal["D70"], ls="--", lw=0.65, alpha=0.85, zorder=1)
    ax.text(
        8.5e-3, 1.2e-2,
        "Solver pivot cliff\n(F2, T1a ≥ 10⁻⁴;\nall ≥ 10⁻³)",
        fontsize=6.1, color=pal["G30"], ha="center", va="center", zorder=2,
    )

    # Horizontal reference lines
    ax.axhline(1.0, color=pal["C60"], ls="-.", lw=0.65, alpha=0.85, zorder=1)
    ax.axhline(0.05, color=pal["G60"], ls=":", lw=0.6, alpha=0.75, zorder=1)
    ax.text(6.0e-8, 1.45, "1%", fontsize=6.1, color=pal["C40"], va="bottom")
    ax.text(2.4e-4, 0.068, "0.05%", fontsize=6.1, color=pal["G50"], ha="right", va="bottom")

    # Main curves (makima-interpolated in log-log space with exact raw markers; lighter same-family fill)
    plot_makima_curve(ax, dp_full_eps, dp_full_ee, pal=pal, log_x=True, log_y=True, color=pal["A40"], ls="-", lw=1.15, marker="o", ms=4.2, label="cuDSS DP (IR on)", zorder=4)
    plot_makima_curve(ax, dp_full_eps, dp_full_l2, pal=pal, log_x=True, log_y=True, color=pal["A40"], ls=":", lw=0.85, alpha=0.55, zorder=3)
    plot_makima_curve(ax, sp_full_eps, sp_full_ee, pal=pal, log_x=True, log_y=True, color=pal["B50"], ls="-", lw=1.15, marker="s", ms=4.2, label="cuDSS SP (IR on)", zorder=4)
    plot_makima_curve(ax, sp_full_eps, sp_full_l2, pal=pal, log_x=True, log_y=True, color=pal["B50"], ls=":", lw=0.85, alpha=0.55, zorder=3)

    # Connect SP IR-off 1e-6 (4/4) to 1e-5 (2/4) faintly dashed
    if sp_off_eps:
        ax.loglog(sp_off_eps, sp_off_ee, color=pal["D70"], ls="none", marker="D", ms=4.2, mec=pal["D70"], mfc=pal["D90"], mew=0.95, label="cuDSS SP (IR off, 4/4)", zorder=4)
    # Draw dashed connector from 1e-6 to 1e-5 SP IR-off
    if sp_off_eps and any(p[2] == pal["D70"] for p in partial_pts):
        p_part = [p for p in partial_pts if p[2] == pal["D70"]][0]
        ax.loglog([sp_off_eps[0], p_part[0]], [sp_off_ee[0], p_part[1]], color=pal["D70"], ls="--", lw=0.9, zorder=3)

    # Connect DP and SP IR-on to hollow 1e-4 F1-only points faintly
    for eps, yv, col, mk, note in partial_pts:
        if col == pal["A40"] and dp_full_eps:
            ax.loglog([dp_full_eps[-1], eps], [dp_full_ee[-1], yv], color=col, ls="--", lw=0.75, alpha=0.7, zorder=3)
        if col == pal["B50"] and sp_full_eps:
            ax.loglog([sp_full_eps[-1], eps], [sp_full_ee[-1], yv], color=col, ls="--", lw=0.75, alpha=0.7, zorder=3)
        ax.loglog([eps], [yv], color=col, marker=mk, ms=4.4, mfc=pal["W"], mew=0.95, ls="none", zorder=5)
        if note == "2/4":
            ax.annotate("2/4", xy=(eps, yv), xytext=(7, -1), textcoords="offset points", fontsize=6.0, color=pal["D50"], ha="left", va="center")
        elif note:
            ax.annotate("F1 only\n(1/4)", xy=(eps, yv), xytext=(-22, -26), textcoords="offset points", fontsize=6.0, color=pal["G30"], ha="right", va="top")

    # Clean callouts
    ax.annotate(
        "Baseline DP 10⁻⁷\n≤ 2.6×10⁻¹⁰%",
        xy=(1e-7, dp_full_ee[0]), xytext=(1.4e-7, 2.5e-8),
        fontsize=6.05, color=pal["A40"], ha="left", va="bottom",
        arrowprops=dict(arrowstyle="-", color=pal["A60"], lw=0.5),
    )
    ax.annotate(
        "Mixed-prec. SP 10⁻⁶\n≤ 0.024%",
        xy=(1e-6, sp_full_ee[1]), xytext=(1.0e-6, 1.4e-3),
        fontsize=6.05, color=pal["B40"], ha="center", va="top",
        arrowprops=dict(arrowstyle="-", color=pal["B70"], lw=0.5),
    )

    ax.set_xlim(5e-8, 2e-1)
    ax.set_ylim(3e-11, 2e1)
    ax.set_xticks([1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1])
    ax.set_xticklabels(["10⁻⁷", "10⁻⁶", "10⁻⁵", "10⁻⁴", "10⁻³", "10⁻²", "10⁻¹"])
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.set_yticks([1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1e0])
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlabel(r"Pivot threshold $\varepsilon$ (DP or SP)")
    ax.set_ylabel(r"Max $|\Delta\mathrm{EE}_V|$ vs. MUMPS (%)")
    ax.grid(True, which="major")
    ax.legend(loc="lower right", fontsize=6.05, bbox_to_anchor=(0.985, 0.02), handlelength=1.4)
    add_panel_title(ax, "a", "Solver Pivot Sweep & Precision Parity")


# ---------------------------------------------------------------------------
# Panel (b): Stage C-1b Unclamped Global Mesh Convergence & GCI21
# ---------------------------------------------------------------------------
def plot_panel_b(ax: plt.Axes, pal: dict[str, str]) -> None:
    raw_rows = read_csv_rows(DATA_DIR / "c1b_global_gci.csv")
    c1_sum = json.loads((DATA_DIR / "c1_analytics_summary.json").read_text(encoding="utf-8"))
    gci_table = c1_sum["c1b"]["gci_table"]

    geoms = ["F1", "F2", "F3", "F4", "F5", "F0"]
    g_colors = {
        "F0": pal["C60"],
        "F3": pal["C40"],
        "F1": pal["B50"],
        "F4": pal["B70"],
        "F2": pal["A40"],
        "F5": pal["D70"],
    }
    g_markers = {"F0": "o", "F3": "v", "F1": "s", "F4": "^", "F2": "D", "F5": "P"}
    g_names = {
        "F0": "F0 (0|1)",
        "F3": "F3 (1|0)",
        "F1": r"F1 (1|3$^-$)",
        "F4": r"F4 (1|3$^+$)",
        "F2": "F2 (2|3)",
        "F5": "F5 (2|5)",
    }

    ok_rows = [
        r for r in raw_rows
        if r.get("status", "") == "ok" and abs(fval(r, "lambda_nm") - 785.0) < 0.1
    ]
    by_g_tag = {(r["geomTag"], r["caseTag"]): r for r in ok_rows}

    for g in geoms:
        ref = by_g_tag.get((g, "ref_ord3_s100"))
        if not ref:
            continue
        ee_ref = fval(ref, "EE_V")
        pts = []
        for r in ok_rows:
            if r["geomTag"] == g and r["caseTag"].startswith("glob_ord2_s"):
                sg = int(r["caseTag"].split("s")[-1]) / 100.0
                err = max(abs((fval(r, "EE_V") - ee_ref) / ee_ref) * 100.0, 3.5e-3)
                pts.append((sg, err))
        pts.sort()
        gci_val = gci_table[g]["EE_V_by_dof"]["GCI21_pct"]
        plot_makima_curve(
            ax,
            [p[0] for p in pts],
            [p[1] for p in pts],
            pal=pal,
            log_x=False,
            log_y=True,
            color=g_colors[g],
            marker=g_markers[g],
            ms=3.8,
            lw=1.05,
            label=f"{g_names[g]}: {gci_val:.2f}%",
            zorder=4,
        )

    ax.axvline(1.0, color=pal["D70"], ls="--", lw=0.65, alpha=0.85, zorder=1)
    ax.axhline(1.0, color=pal["G60"], ls=":", lw=0.6, alpha=0.8, zorder=1)
    ax.text(1.03, 52.0, "baseline scale\n" + r"($s_{\mathrm{global}} = 1.0$)", fontsize=6.0, color=pal["D50"], ha="left", va="top")
    ax.text(2.44, 1.25, "1%", fontsize=6.1, color=pal["G50"], ha="right", va="bottom")

    ax.set_yscale("log")
    ax.set_xlim(0.28, 2.50)
    ax.set_ylim(3e-3, 8e1)
    ax.set_xticks([0.5, 1.0, 1.5, 2.0, 2.35])
    ax.set_xticklabels(["0.5", "1.0", "1.5", "2.0", "2.35"])
    ax.set_yticks([1e-2, 1e-1, 1e0, 1e1])
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlabel(r"Global mesh refinement factor $s_{\mathrm{global}}$")
    ax.set_ylabel(r"$|\Delta\mathrm{EE}_V|$ vs. cubic ref. (%)")
    ax.grid(True, which="major")
    ax.legend(
        loc="lower left",
        ncol=2,
        fontsize=6.0,
        title=r"$\mathrm{GCI}_{21}$ ($\mathrm{DOF}^{-1/3}$)",
        title_fontsize=6.1,
        columnspacing=0.8,
        handlelength=1.25,
    )
    add_panel_title(ax, "b", "Global Mesh Convergence & GCI₂₁ (785 nm)")


# ---------------------------------------------------------------------------
# Panel (c): Stage C-1d Engineered Mesh–Solver Pareto Frontier
# ---------------------------------------------------------------------------
def plot_panel_c(ax: plt.Axes, pal: dict[str, str]) -> None:
    raw_rows = read_csv_rows(DATA_DIR / "c1d_sweetspot_benchmark.csv")
    sum_rows = read_csv_rows(DATA_DIR / "c1d_field_norms_summary.csv")

    # Exact Table S27 total solve time = sum(secPerWl) across all 8 rows per preset
    tot_time: dict[str, float] = defaultdict(float)
    for r in raw_rows:
        if r.get("status") == "ok":
            tot_time[r["caseTag"]] += fval(r, "secPerWl")

    by_preset: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in sum_rows:
        if r["caseTag"] != "ref_ord3_m030":
            by_preset[r["caseTag"]].append(r)

    presets = []
    for ptag, grp in by_preset.items():
        ee_all = max(abs(fval(r, "relErr_EE_V")) * 100.0 for r in grp)
        ee_off = max(abs(fval(r, "relErr_EE_V")) * 100.0 for r in grp if r["geomTag"] != "F1")
        presets.append((ptag, tot_time[ptag], ee_all, ee_off))
    presets.sort(key=lambda t: t[1])

    for thr in (0.5, 1.0, 2.0, 5.0):
        ax.axhline(thr, color=pal["G60"], ls=":", lw=0.55, alpha=0.8, zorder=1)
        ax.text(2260, thr, f"{thr:g}%", fontsize=6.0, color=pal["G50"], va="center", ha="right")

    # Connect All and Off-RA pairs vertically
    for ptag, ts, ea, eo in presets:
        ax.plot([ts, ts], [eo, ea], color=pal["G80"], lw=0.7, zorder=2)

    xs = [t[1] for t in presets]
    ys_all = [t[2] for t in presets]
    ys_off = [t[3] for t in presets]
    ax.scatter(xs, ys_all, facecolors=pal["B80"], edgecolors=pal["B50"], linewidths=0.95, s=36, marker="o", zorder=4, label="All 6 geoms (incl. F1)")
    ax.scatter(xs, ys_off, facecolors=pal["C80"], edgecolors=pal["C60"], linewidths=0.95, s=32, marker="s", zorder=4, label="Off-RA (excl. F1)")

    # Highlight S4_BL3_Bulk_SP with star ring and prod with subtle gold ring
    # Highlight S4_BL3_Bulk_SP column & both endpoints clearly, plus prod baseline ring
    for ptag, ts, ea, eo in presets:
        if ptag == "S4_BL3_Bulk_SP":
            ax.plot([ts, ts], [eo, ea], color=pal["A40"], lw=1.35, zorder=3)
            ax.scatter([ts, ts], [ea, eo], s=92, facecolors="none", edgecolors=pal["A40"], linewidths=1.15, zorder=5)
        elif ptag == "prod_ord2_m030":
            ax.plot([ts, ts], [eo, ea], color=pal["D70"], lw=1.2, zorder=3)
            ax.scatter([ts], [ea], s=84, facecolors="none", edgecolors=pal["D70"], linewidths=1.05, zorder=5)

    # Non-overlapping annotation layout (offsets in points)
    ann_cfg = {
        "S1_UltraFast_SP":   ("S1 Ultra-fast SP",       (6,   0),   "left",   "center", pal["B40"], "normal", False),
        "S2_FastProd_SP":    ("S2 Fast SP",             (-10, 12),  "right",  "bottom", pal["B40"], "normal", True),
        "S4_BL3_Bulk_SP":    ("Refined mesh\n(BL3+Bulk SP)", (-16, -11), "right", "top", pal["A40"], "bold",  True),
        "S3_Z2Z5_Opt_SP":    ("S3 Z2+Z5 SP",            (16, -14),  "left",   "top",    pal["B40"], "normal", True),
        "prod_ord2_m030":    ("Baseline (ord=2 DP)",    (8,   9),   "left",   "bottom", pal["D60"], "bold",   True),
        "S5_HighAcc_BL3_DP": ("S5 High-acc.\nBL3 DP",   (-6,  8),   "right",  "bottom", pal["B40"], "normal", False),
    }
    for ptag, ts, ea, eo in presets:
        lbl, offset, ha, va, col, fw, use_arr = ann_cfg[ptag]
        y_anchor = eo if ptag in ("S4_BL3_Bulk_SP", "S3_Z2Z5_Opt_SP") else ea
        ax.annotate(
            lbl,
            xy=(ts, y_anchor),
            xytext=offset,
            textcoords="offset points",
            fontsize=6.05,
            fontweight=fw,
            color=col,
            ha=ha,
            va=va,
            arrowprops=dict(
                arrowstyle="-|>" if ptag == "S4_BL3_Bulk_SP" else "-",
                color=pal["A40"] if ptag == "S4_BL3_Bulk_SP" else pal["G70"],
                lw=0.75 if ptag == "S4_BL3_Bulk_SP" else 0.45,
                shrinkA=1, shrinkB=5.5 if ptag == "S4_BL3_Bulk_SP" else 2,
            ) if use_arr else None,
            zorder=6,
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(30.0, 2400.0)
    ax.set_ylim(6e-2, 110.0)
    ax.set_xticks([50, 100, 200, 500, 1000, 2000])
    ax.set_xticklabels(["50", "100", "200", "500", "1000", "2000"])
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.set_yticks([0.1, 1.0, 10.0, 100.0])
    ax.set_yticklabels(["0.1", "1", "10", "100"])
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlabel("Total solve time across 6 geometries (s)")
    ax.set_ylabel(r"Max $|\Delta\mathrm{EE}_V|$ vs. cubic ref. (%)")
    ax.grid(True, which="major")
    ax.legend(loc="upper right", fontsize=6.1)
    add_panel_title(ax, "c", "Engineered Mesh–Solver Pareto Frontier")


# ---------------------------------------------------------------------------
# Panel (d): Stage C-1e All-11-Basin R11 Ranking Invariance
# ---------------------------------------------------------------------------
def plot_panel_d(ax: plt.Axes, pal: dict[str, str]) -> None:
    r11_rows = read_csv_rows(DATA_DIR / "c1e_r11_ranking.csv")
    tag_to_basin = {
        "R11_01": "0|1", "R11_10": "1|0", "R11_11": "1|1",
        "R11_12m": r"1|2$^-$", "R11_12p": r"1|2$^+$", "R11_13m": r"1|3$^-$", "R11_13p": r"1|3$^+$",
        "R11_22": "2|2", "R11_23": "2|3", "R11_24": "2|4", "R11_25": "2|5",
    }
    m2 = {r["geomTag"]: r for r in r11_rows if r["caseTag"] == "prod_ord2_m030" and r.get("status") == "ok"}
    m3 = {r["geomTag"]: r for r in r11_rows if r["caseTag"] == "ref_ord3_m030" and r.get("status") == "ok"}

    pairs = []
    for gtag, bname in tag_to_basin.items():
        e2 = fval(m2[gtag], "EE_V")
        e3 = fval(m3[gtag], "EE_V")
        pairs.append((bname, e2, e3, (e2 - e3) / e3 * 100.0))

    # Compute exact Spearman rho before sorting
    a_o2 = np.array([p[1] for p in pairs])
    a_o3 = np.array([p[2] for p in pairs])
    rho = spearman_rho(a_o2, a_o3)
    med_abs = float(np.median([abs(p[3]) for p in pairs]))

    # Order strictly by rank #1 -> #11 (descending ref EE_V)
    pairs.sort(key=lambda p: p[2], reverse=True)

    xb = np.arange(len(pairs))
    errs = [p[3] for p in pairs]
    cols = [pal["B50"] if abs(e) > 2.0 else pal["C60"] for e in errs]
    ax.bar(xb, errs, color=cols, width=0.66, alpha=0.92, edgecolor=pal["K"], linewidth=0.3, zorder=3)
    ax.axhline(0.0, color=pal["K"], lw=0.5, zorder=4)
    ax.axhline(2.0, color=pal["G60"], ls=":", lw=0.6, zorder=1)
    ax.axhline(-2.0, color=pal["G60"], ls=":", lw=0.6, zorder=1)

    for i, e in enumerate(errs):
        if abs(e) > 2.0:
            ax.text(
                i, e - 0.18, f"{e:+.1f}%",
                ha="center", va="top", fontsize=6.0, color=pal["B40"], fontweight="normal",
            )

    ax.text(
        0.97, 0.05,
        f"11/11 exact rank match\n$\\rho_S = {rho:.4f}$, med $|\\Delta| = {med_abs:.2f}\\%$",
        transform=ax.transAxes,
        ha="right", va="bottom",
        fontsize=6.15, color=pal["G30"],
        bbox=dict(boxstyle="round,pad=0.30", facecolor=(1.0, 1.0, 1.0, 0.50), edgecolor="none"),
        zorder=5,
    )

    ax.set_xticks(xb)
    ax.set_xticklabels([p[0] for p in pairs], rotation=35, ha="right", fontsize=6.6)
    ax.set_ylim(-6.0, 2.8)
    ax.set_yticks([-6, -4, -2, 0, 2])
    ax.set_xlabel("Canonical modal basin (ordered #1 → #11)")
    ax.set_ylabel(r"$\Delta\mathrm{EE}_V$: baseline vs. cubic (%)")
    ax.grid(True, axis="y", which="major")
    add_panel_title(ax, "d", f"All-11-Basin R₁₁ Ranking (Spearman ρ = {rho:.4f})")


# ---------------------------------------------------------------------------
# Panel (e): Stage C-3b Interior PML Decay (F1 @ 785 nm)
# ---------------------------------------------------------------------------
def plot_panel_e(ax: plt.Axes, pal: dict[str, str]) -> None:
    decays = json.loads((DATA_DIR / "c3b_shootout_decays.json").read_text(encoding="utf-8"))
    profiles = [
        ("live_apml_30u",         "First-shell APML (30u, baseline)", pal["A40"], "-",  1.35),
        ("vial_smooth_20g_fj98",  r"Smooth APML ($C^1$, 20g)",         pal["B50"], "-",  1.15),
        ("vial_true_16g_fj95",    "Vial APML (16g)",                   pal["C60"], "--", 1.05),
        ("modave_sh_log_16g_b01", "Modave log-PML (16g)",              pal["D60"], "-.", 1.05),
        ("comsol_rational_16",    "COMSOL rational (non-passive)",     pal["G30"], ":",  1.15),
        ("comsol_poly_12",        "COMSOL polynomial (non-passive)",   pal["G60"], "-.", 0.95),
    ]

    # Partial plot background fill (90% transparent black in light; auto-flipped to 90% transparent white in dark)
    ax.axvspan(0.0, 1.02, facecolor=(0.0, 0.0, 0.0, 0.10), edgecolor="none", zorder=0)
    ax.axvline(0.0, color=pal["D70"], ls="--", lw=0.65, alpha=0.85, zorder=1)
    ax.text(0.03, 0.35, "ξ = 0\n(PML in)", fontsize=6.05, color=pal["D50"], ha="left", va="top")

    for ptag, lbl, col, ls, lw in profiles:
        match = [
            d for d in decays
            if d.get("geomTag") == "F1"
            and d.get("profileTag") == ptag
            and abs(float(d.get("lambda_nm", 0.0)) - 785.0) < 0.25
        ]
        if not match:
            continue
        d = match[0]
        xi = np.asarray(d["xi"], dtype=float)
        h_avg = safe_pos(np.asarray(d["H_avg"], dtype=float), 1e-8)
        plot_makima_curve(ax, xi, h_avg, log_x=False, log_y=True, color=col, ls=ls, lw=lw, label=lbl, zorder=3)

    ax.set_xlim(-0.35, 1.02)
    ax.set_ylim(1e-6, 6e1)
    ax.set_xticks([-0.3, 0.0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticks([1e-6, 1e-4, 1e-2, 1e0])
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlabel(r"Normalized PML coordinate $\xi$ ($0 =$ entrance, $1 =$ wall)")
    ax.set_ylabel(r"Mean $|\widetilde{\mathbf{H}}(\xi)| / |H_0|$")
    ax.grid(True, which="major")
    ax.legend(loc="lower left", fontsize=5.9, handlelength=1.4, borderpad=0.26, labelspacing=0.19)
    add_panel_title(ax, "e", "Interior PML Decay Near RA (F1, 785 nm)")


# ---------------------------------------------------------------------------
# Panel (f): Stage C-3c Superstrate Height h_sup & L_eff Convergence
# ---------------------------------------------------------------------------
def plot_panel_f(ax: plt.Axes, pal: dict[str, str]) -> None:
    rows = read_csv_rows(DATA_DIR / "c3c_hsup_convergence.csv")
    curves = [
        ("F1",  785.00,  "F1 (785 nm)",       pal["C60"], "o"),
        ("F2",  785.00,  "F2 (785 nm)",       pal["A40"], "s"),
        ("F2",  1101.10, "F2 (1101, H₂O)",    pal["A60"], "^"),
        ("F2",  1067.49, "F2 (1067.5, RA)",   pal["B50"], "D"),
        ("T1a", 820.86,  "T1a (820.9, RA)",   pal["D60"], "v"),
    ]

    ax.axvline(3.0, color=pal["D70"], ls="--", lw=0.65, alpha=0.85, zorder=1)
    ax.axhline(0.5, color=pal["G60"], ls=":", lw=0.6, alpha=0.8, zorder=1)
    ax.text(2.93, 115.0, "canonical\n" + r"$h_{\mathrm{sup}} = 3\,\mu$m", fontsize=6.0, color=pal["D50"], ha="right", va="top")
    ax.text(5.38, 0.56, "0.5%", fontsize=6.0, color=pal["G50"], ha="right", va="bottom")

    legend_handles = []
    for gtag, lam, lbl, col, mk in curves:
        for ptag in ("live_apml_30u", "vial_smooth_20g_fj98"):
            sub = [
                r for r in rows
                if r.get("status") == "ok"
                and r["profileTag"] == ptag
                and r["geomTag"] == gtag
                and abs(fval(r, "lambda_nm") - lam) < 0.25
                and fval(r, "h_sup_nm") < 7999
            ]
            if not sub:
                continue
            sub.sort(key=lambda r: fval(r, "h_sup_nm"))
            xs = np.array([fval(r, "h_sup_nm") / 1000.0 for r in sub])
            ys = safe_pos(np.array([abs(fval(r, "relEEV_vsRef")) * 100.0 for r in sub]), 1e-3)
            is_live = (ptag == "live_apml_30u")
            line = plot_makima_curve(
                ax, xs, ys,
                pal=pal,
                log_x=False, log_y=True,
                color=col,
                ls="-" if is_live else "--",
                lw=1.25 if is_live else 0.90,
                marker=mk,
                ms=4.2 if is_live else 4.6,
                mfc=lighter_fill(col, pal) if is_live else pal["W"],
                mew=0.90,
                label=lbl if is_live else None,
                zorder=4 if is_live else 3,
            )
            if is_live and line is not None:
                legend_handles.append(line)

    # Compact 2-column legend strictly below 0.03% (zero overlap with lines/markers)
    leg_labels = [h.get_label() for h in legend_handles]
    ax.legend(
        legend_handles, leg_labels,
        loc="lower left", bbox_to_anchor=(0.015, 0.015),
        ncol=2, fontsize=6.0,
        title="Filled: First-shell APML (30u)  |  Open: Smooth APML (20g)",
        title_fontsize=5.8,
        handlelength=1.2, columnspacing=0.8, borderpad=0.22, labelspacing=0.16,
    )

    ax.set_xlim(1.72, 5.55)
    ax.set_ylim(3e-4, 1.8e2)
    ax.set_xticks([2, 3, 5])
    ax.set_xticklabels(["2", "3", "5"])
    ax.set_yticks([1e-3, 1e-2, 1e-1, 1e0, 1e1, 1e2])
    ax.set_yticklabels(["0.001", "0.01", "0.1", "1", "10", "100"])
    ax.yaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlabel(r"Superstrate height $h_{\mathrm{sup}}$ ($\mu$m, ref. $= 8\,\mu$m)")
    ax.set_ylabel(r"$|\Delta L_{\mathrm{eff}} / L_{\mathrm{eff}}|$ vs. $8\,\mu$m (%)")
    ax.grid(True, which="major")
    add_panel_title(ax, "f", "Superstrate Height & Effective Length")


def main() -> None:
    pal = load_palette()
    configure_style(pal)

    fig = plt.figure(figsize=(FIG_W_CM * CM_TO_IN, FIG_H_CM * CM_TO_IN), facecolor="none")
    gs = fig.add_gridspec(
        3, 2,
        left=0.092, right=0.985, top=0.958, bottom=0.068,
        wspace=0.275, hspace=0.455,
    )

    plot_panel_a(fig.add_subplot(gs[0, 0]), pal)
    plot_panel_b(fig.add_subplot(gs[0, 1]), pal)
    plot_panel_c(fig.add_subplot(gs[1, 0]), pal)
    plot_panel_d(fig.add_subplot(gs[1, 1]), pal)
    plot_panel_e(fig.add_subplot(gs[2, 0]), pal)
    plot_panel_f(fig.add_subplot(gs[2, 1]), pal)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT_DIR / "comsol-convergence-audit.pdf"
    png_path = OUT_DIR / "comsol-convergence-audit.png"
    fig.savefig(pdf_path, facecolor="none", edgecolor="none")
    fig.savefig(png_path, dpi=300, facecolor="none", edgecolor="none")
    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(REPO_ROOT / "Deliverables" / "Visualizations" / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(fig, OUT_DIR, "comsol-convergence-audit", dpi=300)
        print(f"[OK] Saved dark {d_pdf.relative_to(REPO_ROOT)} & {d_png.relative_to(REPO_ROOT)}")
    plt.close(fig)
    print(f"[OK] Saved {pdf_path.relative_to(REPO_ROOT)} ({pdf_path.stat().st_size:,} bytes)")
    print(f"[OK] Saved {png_path.relative_to(REPO_ROOT)} ({png_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
