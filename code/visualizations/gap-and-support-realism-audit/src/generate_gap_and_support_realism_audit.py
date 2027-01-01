#!/usr/bin/env python3
"""Generate publication-grade Stage D4a (P-1) SI figure and booktabs LaTeX tables:
  - Deliverables/Visualizations/gap-and-support-realism-audit/out/
      gap-and-support-realism-audit.{pdf,png}  (16.2 x 16.6 cm, 3x2 composite)
  - Deliverables/Tables/gap-and-support-realism-summary/out/
      gap-and-support-peak-summary.tex
      supported-stokes-and-broadband-summary.tex

Reads strictly from canonical Stage D4a (P-1) & Stage D3b raw CSV/JSON archives:
  - Database/Raw/Simulation/d4-physical-realism/
  - Database/Raw/Simulation/d3b-ibc-dispersion/c5c_adaptive_spectra.csv

Conforms strictly to STYLE.md & NOTATION.md:
  - OKHSL palette only, Fira Sans 6.0-9.0 pt print hierarchy (8 pt Regular axis
    labels, 8 pt Bold subplot titles/panel tags, 7 pt Regular ticks).
  - 16.2 cm full-width canvas for 1:1 inclusion at width=\\textwidth in si.tex.
  - Modified Akima ('makima') curves with raw COMSOL knots overlaid for
    continuous series (log10 space on log plots).
  - Grouped column bars for all discrete categories.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from scipy.interpolate import Akima1DInterpolator

# Canonical paths
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
RAW_D4 = REPO_ROOT / "Database" / "Raw" / "Simulation" / "d4-physical-realism"
RAW_D3B = REPO_ROOT / "Database" / "Raw" / "Simulation" / "d3b-ibc-dispersion"

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "gap-and-support-realism-summary" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TBL_DIR.mkdir(parents=True, exist_ok=True)

# OKHSL Canonical Palette (STYLE.md §1)
A40 = "#241ec3"  # Blue
A60 = "#5d78da"
A70 = "#809aec"
A80 = "#a7bbf9"
B50 = "#7f00e0"  # Purple
B60 = "#994ef3"
B80 = "#c8aef9"
C60 = "#27928d"  # Teal
C80 = "#6bd1cb"
D70 = "#c9942c"  # Gold
D80 = "#ebb34f"
D90 = "#fcd99f"
G30 = "#2e2e2e"  # Dark Gray
G60 = "#808080"  # Mid Gray
W = "#ffffff"
K = "#000000"

LIGHTER_FILL = {
    A40: A80,
    A60: A80,
    B50: B80,
    B60: B80,
    C60: C80,
    D70: D90,
}

LAMBDA_L_NM = 785.0
MODE_KEYS = ["brk_F1_laser", "brk_F2_laser", "brk_F2_h2o", "brk_F4_laser"]
MODE_SHORT = [
    "F1 (1|3⁻)\n" + r"$\lambda_L$",
    "F2 (2|3)\n"  + r"$\lambda_L$",
    "F2 (2|3)\nH₂O",
    "F4 (1|3⁺)\n" + r"$\lambda_L$",
]
MODE_COLORS = {
    "brk_F1_laser": A40,
    "brk_F2_laser": B50,
    "brk_F2_h2o":   C60,
    "brk_F4_laser": D70,
}
MODE_LS = {
    "brk_F1_laser": "-",
    "brk_F2_laser": "--",
    "brk_F2_h2o":   "-.",
    "brk_F4_laser": ":",
}
MODE_MARKERS = {
    "brk_F1_laser": "o",
    "brk_F2_laser": "s",
    "brk_F2_h2o":   "^",
    "brk_F4_laser": "D",
}
MODE_LEG = {
    "brk_F1_laser": "F1 (1|3⁻, 785 nm)",
    "brk_F2_laser": "F2 (2|3, 785 nm)",
    "brk_F2_h2o":   "F2 (2|3, H₂O 1101 nm)",
    "brk_F4_laser": "F4 (1|3⁺, 785 nm)",
}


def register_fira_fonts() -> None:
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


def load_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fval(row: dict[str, str], key: str) -> float:
    try:
        return float(row.get(key, "nan"))
    except (TypeError, ValueError):
        return float("nan")


def wl_to_shift(wl_nm: np.ndarray) -> np.ndarray:
    return (1.0 / LAMBDA_L_NM - 1.0 / wl_nm) * 1.0e7


def sort_unique_xy(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    ok = np.isfinite(xa) & np.isfinite(ya)
    xa, ya = xa[ok], ya[ok]
    if xa.size == 0:
        return xa, ya
    order = np.argsort(xa)
    xa, ya = xa[order], ya[order]
    xu, idx = np.unique(xa, return_index=True)
    return xu, ya[idx]


def dedup_rows_by_wl(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: dict[int, dict[str, str]] = {}
    for r in rows:
        if r.get("status") != "ok":
            continue
        k = int(round(fval(r, "lambda_nm") * 1000.0))
        if k not in seen:
            seen[k] = r
    return [seen[k] for k in sorted(seen.keys())]


def plot_makima(
    ax: plt.Axes,
    x: np.ndarray,
    y: np.ndarray,
    *,
    log_y: bool = False,
    n_dense: int = 450,
    color: str = A40,
    ls: str = "-",
    lw: float = 1.0,
    marker: str = "o",
    ms: float = 2.4,
    mfc: str | None = None,
    mew: float = 0.85,
    label: str | None = None,
    alpha: float = 1.0,
    marker_alpha: float | None = None,
    show_markers: bool = True,
    zorder: float = 3.0,
) -> None:
    xu, yu = sort_unique_xy(x, y)
    if log_y:
        pos = yu > 0
        xu, yu = xu[pos], yu[pos]
    if xu.size == 0:
        return
    resolved_mfc = LIGHTER_FILL.get(color, color) if mfc is None else mfc
    m_alpha = alpha if marker_alpha is None else marker_alpha
    mk: dict = {
        "marker": marker, "markersize": ms, "linestyle": "none",
        "color": color, "markeredgecolor": color, "markerfacecolor": resolved_mfc,
        "markeredgewidth": mew, "alpha": m_alpha, "zorder": zorder + 0.2,
    }
    if xu.size >= 3:
        xd = np.linspace(xu[0], xu[-1], n_dense)
        if log_y:
            yd = 10.0 ** Akima1DInterpolator(xu, np.log10(yu), method="makima")(xd)
        else:
            yd = Akima1DInterpolator(xu, yu, method="makima")(xd)
        ax.plot(xd, yd, color=color, ls=ls, lw=lw, alpha=alpha, zorder=zorder,
                label=(label if not show_markers else None))
        if show_markers:
            ax.plot(xu, yu, **mk)
            if label is not None:
                lk: dict = {"color": color, "ls": ls, "lw": lw, "marker": marker,
                            "ms": ms, "mew": mew, "mec": color, "mfc": resolved_mfc,
                            "alpha": alpha, "label": label}
                ax.plot([], [], **lk)
    else:
        ax.plot(xu, yu, color=color, ls=ls, lw=lw, alpha=alpha, marker=marker,
                ms=ms, mew=mew, mec=color, mfc=resolved_mfc,
                label=label, zorder=zorder)


def build_figure(summary: dict) -> None:
    c5c = load_csv(RAW_D3B / "c5c_adaptive_spectra.csv")
    p1b_brk = load_csv(RAW_D4 / "p1b_dielectric_spacer.csv")
    p1b_fine = load_csv(RAW_D4 / "p1b_f1_fine_probe.csv")
    p1b_uf = load_csv(RAW_D4 / "p1b_f1_sio2_ultrafine.csv")
    p1b_spc = load_csv(RAW_D4 / "p1b_spacer_spectra.csv")
    p1c_brk = load_csv(RAW_D4 / "p1c_nanopedestal.csv")
    p1c_spc = load_csv(RAW_D4 / "p1c_pedestal_spectra.csv")
    f2b_spc = load_csv(RAW_D4 / "p1_f2broad_spectra.csv")

    fig, axes = plt.subplots(3, 2, figsize=(16.2 / 2.54, 16.6 / 2.54), constrained_layout=True)
    fig.get_layout_engine().set(w_pad=0.06, h_pad=0.08, hspace=0.06, wspace=0.05)

    # ---- Panel (a): P-1a Gap-Height Scaling (2-10 nm, fixed-λ, log10-makima) ----
    ax = axes[0, 0]
    ax.axvspan(4.5, 5.5, facecolor=(0.0, 0.0, 0.0, 0.10), edgecolor="none", zorder=0, label="±0.5 nm window")
    ax.axvline(5.0, color=G60, ls=":", lw=0.65, zorder=1)
    for mk in MODE_KEYS:
        d = summary["p1a_sweep"][mk]
        plot_makima(
            ax,
            np.array(d["h_gap_nm"]),
            np.array(d["EE_V_mono"]),
            log_y=True,
            n_dense=400,
            color=MODE_COLORS[mk],
            ls=MODE_LS[mk],
            lw=1.05,
            marker=MODE_MARKERS[mk],
            ms=2.8,
            mfc=(W if mk in ("brk_F2_laser", "brk_F4_laser") else None),
            mew=0.85,
            label=MODE_LEG[mk],
        )
    ax.set_title("(a)  Gap-Height Scaling (Fixed λ, Open Air)", loc="left")
    ax.set_xlabel(r"Gap Height $h_{\mathrm{gap}}$ (nm)")
    ax.set_ylabel(r"Monochromatic $\mathrm{EE}_V(\lambda_{\mathrm{ref}})$")
    ax.set_xlim(1.75, 10.25)
    ax.set_xticks([2, 3, 4, 5, 6, 8, 10])
    ax.set_yscale("log")
    ax.set_ylim(22, 2.4e4)
    ax.grid(True)
    ax.legend(loc="lower center", fontsize=6.0, ncol=2, columnspacing=1.0, handletextpad=0.45)

    # ---- Panel (b): P-1c ped30 vs. D2 Steric Mask (Grouped Bars) ----
    ax = axes[0, 1]
    xb = np.arange(len(MODE_KEYS))
    wb = 0.25
    d2_vals = [summary["d2_geometric_mask"][mk]["r30_pct"] for mk in MODE_KEYS]
    pk_vals = [summary["cross_support"][mk]["ped30_sio2"]["peak_ret_pct"] for mk in MODE_KEYS]
    fx_vals = [summary["cross_support"][mk]["ped30_sio2"]["ref_ret_pct"] for mk in MODE_KEYS]
    b1 = ax.bar(xb - wb, d2_vals, width=wb, color=A40, label="3D-field steric mask (r = 30 nm)")
    b2 = ax.bar(xb,      pk_vals, width=wb, color=C60, label="Full-wave ped30 (peak-rec.)")
    b3 = ax.bar(xb + wb, fx_vals, width=wb, color=D70, label="Full-wave ped30 (fixed λ)")
    ax.axhline(100.0, color=G60, ls="--", lw=0.65, zorder=0)
    for bars in (b1, b2, b3):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, hv + 1.8, f"{hv:.0f}",
                    ha="center", va="bottom", fontsize=6.0, color=G30)
    ax.set_title("(b)  30 nm SiO₂ Pedestal vs. Steric Mask", loc="left")
    ax.set_xticks(xb)
    ax.set_xticklabels(MODE_SHORT)
    ax.set_ylabel(r"$\mathrm{EE}_V$ Retention vs. Open Air (%)")
    ax.set_ylim(0, 152)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", fontsize=6.0, ncol=2, columnspacing=0.9, handletextpad=0.45)

    # ---- Panel (c): P-1b Crevice vdW Regularization & 2× Mesh Parity (Bars) ----
    ax = axes[1, 0]
    mc_keys = ["F1_Al2O3_802.0", "F2_Al2O3_872.5", "F4_Al2O3_805.0", "F4_SiO2_800.0"]
    mc_lbls = ["F1 Al₂O₃\n802.0 nm", "F2 Al₂O₃\n872.5 nm", "F4 Al₂O₃\n805.0 nm", "F4 SiO₂\n800.0 nm"]
    xc = np.arange(len(mc_keys))
    wc = 0.20
    mc = summary["crevice_audit"]["meshchk_base_vs_fine2x"]
    v0  = [mc[k]["base_vdw0"] for k in mc_keys]
    v05 = [mc[k]["base_vdw05"] for k in mc_keys]
    v05f = [mc[k]["fine2x_vdw05"] for k in mc_keys]
    v10 = [mc[k]["base_vdw10"] for k in mc_keys]
    ax.bar(xc - 1.5 * wc, v0,   width=wc, color=A40, label=r"$d_{\mathrm{vdW}} = 0$ (base)")
    ax.bar(xc - 0.5 * wc, v05,  width=wc, color=B50, label=r"$d_{\mathrm{vdW}} = 0.5$ nm (base)")
    ax.bar(xc + 0.5 * wc, v05f, width=wc, color=C60, label=r"$d_{\mathrm{vdW}} = 0.5$ nm (2× mesh)")
    ax.bar(xc + 1.5 * wc, v10,  width=wc, color=D70, label=r"$d_{\mathrm{vdW}} = 1.0$ nm (base)")
    for idx, k in enumerate(mc_keys):
        surv = mc[k]["base_vdw05"] / mc[k]["base_vdw0"] * 100.0
        ax.text(xc[idx] - 1.5 * wc + 0.10, max(v0[idx], v05[idx]) + 320, f"{surv:.0f}%",
                ha="center", va="bottom", fontsize=6.0, color=B50)
    ax.text(0.985, 0.72, "base vs. 2× parity:\n≤0.05% (0 nm)\n≤0.94% (0.5 nm)",
            transform=ax.transAxes, ha="right", va="top", fontsize=6.0, color=G30,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=(1.0, 1.0, 1.0, 0.50), edgecolor="none"))
    ax.set_title("(c)  5.2 nm Spacer Crevice Exclusion & Mesh Check", loc="left")
    ax.set_xticks(xc)
    ax.set_xticklabels(mc_lbls)
    ax.set_ylabel(r"Peak $\mathrm{EE}_V(\lambda_{\mathrm{pk}})$")
    ax.set_ylim(0, 17800)
    ax.set_yticks([0, 3000, 6000, 9000, 12000])
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", fontsize=6.0, ncol=2, columnspacing=0.9, handletextpad=0.45)

    # ---- Panel (d): Cross-Support Peak-Recovered Retention (log10 Bars) ----
    ax = axes[1, 1]
    sup_defs = [
        ("open_3nm",   "Open 3 nm",   A70),
        ("open_8nm",   "Open 8 nm",   G60),
        ("ped30_sio2", "ped30 SiO₂",  C60),
        ("sio2_5p2nm", "SiO₂ 5.2 nm", A40),
        ("al2o3_5p2nm","Al₂O₃ 5.2 nm",B50),
        ("facet_0p20", "Facet 0.20",  D70),
        ("facet_0p30", "Facet 0.30",  G30),
    ]
    xd = np.arange(len(MODE_KEYS))
    wd = 0.115
    for i, (sk, slbl, scol) in enumerate(sup_defs):
        vals = [summary["cross_support"][mk][sk]["peak_ret_pct"] for mk in MODE_KEYS]
        bars = ax.bar(xd + (i - 3.0) * wd, vals, width=wd, color=scol, label=slbl)
        if sk == "sio2_5p2nm":
            # Mark F1 SiO2 quenched Fano dip clearly
            bar0 = bars[0]
            ax.text(bar0.get_x() + bar0.get_width() / 2.0, bar0.get_height() * 1.18,
                    "dip", ha="center", va="bottom", fontsize=6.0, color=A40, rotation=90)
    ax.axhline(100.0, color=G60, ls="--", lw=0.65, zorder=0)
    ax.set_title("(d)  Peak-Recovered Retention vs. Open 5 nm", loc="left")
    ax.set_xticks(xd)
    ax.set_xticklabels(MODE_SHORT)
    ax.set_ylabel(r"Peak $\mathrm{EE}_V^{\mathrm{pk}}$ / Open 5 nm (%)")
    ax.set_yscale("log")
    ax.set_ylim(1.4, 4800)
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", fontsize=6.0, ncol=3, columnspacing=0.75, handletextpad=0.35)

    # ---- Panel (e): Full Stokes Spectra (log10-makima, F1 & F2b) ----
    ax = axes[2, 0]
    def merged_f1(rows_list: list[list[dict[str, str]]]) -> tuple[np.ndarray, np.ndarray]:
        pool = []
        for rl in rows_list:
            pool.extend(rl)
        sr = dedup_rows_by_wl([r for r in pool if 784.9 <= fval(r, "lambda_nm") <= 1172.0])
        xs = wl_to_shift(np.array([fval(r, "lambda_nm") for r in sr]))
        ys = np.array([fval(r, "EE_V") for r in sr])
        return xs, ys

    f1_open = [r for r in c5c if r.get("auDataset") == "McPeak2015" and r.get("geomTag") == "F1"]
    f1_ped = [r for r in p1c_spc if r.get("caseTag") == "spec_F1_13m_ped30"] + \
             [r for r in p1c_brk if r.get("geomTag") == "F1" and abs(fval(r, "r_ped_nm") - 30.0) < 0.1]
    f1_sio = [r for r in p1b_spc if r.get("caseTag") == "spec_F1_13m_SiO2"] + \
             [r for r in p1b_brk if r.get("geomTag") == "F1" and abs(fval(r, "n_diel") - 1.454) < 0.01] + \
             [r for r in p1b_fine if r.get("geomTag") == "F1" and abs(fval(r, "n_diel") - 1.454) < 0.01] + \
             [r for r in p1b_uf if abs(fval(r, "h_spacer_nm") - 5.2) < 0.05]

    for lbl, col, ls, mrk, rl in [
        ("F1 open air", A40, "-",  "o", [f1_open]),
        ("F1 ped30",    A40, "--", "s", [f1_ped]),
        ("F1 SiO₂ 5.2", A40, ":",  "^", [f1_sio]),
    ]:
        xs, ys = merged_f1(rl)
        plot_makima(ax, xs, ys, log_y=True, n_dense=500, color=col, ls=ls, lw=0.95,
                    marker=mrk, ms=2.2, mfc=(W if ls != "-" else None), mew=0.85,
                    alpha=1.0, marker_alpha=0.30, label=lbl, zorder=3)

    for ctag, lbl, col, ls, mrk in [
        ("spec_F2b_23_open",  "F2b open air", B50, "-",  "o"),
        ("spec_F2b_23_ped30", "F2b ped30",    B50, "--", "s"),
        ("spec_F2b_23_sio2",  "F2b SiO₂ 5.2", B50, ":",  "^"),
    ]:
        sr = dedup_rows_by_wl([r for r in f2b_spc if r.get("caseTag") == ctag])
        xs = wl_to_shift(np.array([fval(r, "lambda_nm") for r in sr]))
        ys = np.array([fval(r, "EE_V") for r in sr])
        plot_makima(ax, xs, ys, log_y=True, n_dense=500, color=col, ls=ls, lw=1.05,
                    marker=mrk, ms=2.2, mfc=(W if ls != "-" else None), mew=0.85,
                    alpha=1.0, marker_alpha=0.30, label=lbl, zorder=4)

    ax.set_title("(e)  Supported Stokes Spectra (F1 vs. F2b Broad #1)", loc="left")
    ax.set_xlabel("Raman Shift Δν̃ (cm⁻¹)")
    ax.set_ylabel(r"Spectral $\mathrm{EE}_V(\Delta\tilde{\nu})$")
    ax.set_xlim(0, 4200)
    ax.set_yscale("log")
    ax.set_ylim(10, 2.8e4)
    ax.grid(True)
    ax.legend(loc="upper center", fontsize=6.0, ncol=3, columnspacing=0.85, handletextpad=0.4)

    # ---- Panel (f): Apples-to-Apples EE_V^broad Across Supports (Bars) ----
    ax = axes[2, 1]
    geoms = [("F1", "F1 (1|3⁻)"), ("F2b", "F2b (2|3 broad #1)"), ("F4", "F4 (1|3⁺)")]
    xf = np.arange(len(geoms))
    wf = 0.25
    oa_v, pd_v, sp_v = [], [], []
    for gk, _ in geoms:
        src = summary["f2b_broad_integrals"] if gk == "F2b" else summary["stokes_integrals"][gk]
        oa_v.append(src["open_air"]["EE_V_broad"])
        pd_v.append(src["ped30"]["EE_V_broad"])
        sp_v.append(src["sio2_5nm"]["EE_V_broad"])

    bf1 = ax.bar(xf - wf, oa_v, width=wf, color=A40, label="Open air (5 nm)")
    bf2 = ax.bar(xf,      pd_v, width=wf, color=C60, label="ped30 SiO₂")
    bf3 = ax.bar(xf + wf, sp_v, width=wf, color=B50, label=r"SiO₂ 5.2 nm ($d_{\mathrm{vdW}} = 0$)")
    # Overlay exact d_vdw = 0.5 nm markers on F2b (index 1)
    f2b_vdw05 = [
        summary["f2b_broad_integrals"]["open_air"]["EE_V_broad_vdw05"],
        summary["f2b_broad_integrals"]["ped30"]["EE_V_broad_vdw05"],
        summary["f2b_broad_integrals"]["sio2_5nm"]["EE_V_broad_vdw05"],
    ]
    ax.plot([1 - wf, 1, 1 + wf], f2b_vdw05, linestyle="none", marker="D", ms=4.2,
            mfc=D90, mec=D70, mew=0.95, zorder=5, label=r"$d_{\mathrm{vdW}} = 0.5$ nm (F2b)")
    for bars in (bf1, bf2, bf3):
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, hv + 14, f"{hv:.0f}",
                    ha="center", va="bottom", fontsize=6.0, color=G30)
    # Small callout for F2b SiO2 d_vdw=0.5 nm value
    ax.text(1 + wf, f2b_vdw05[2] - 34, f"{f2b_vdw05[2]:.0f}",
            ha="center", va="top", fontsize=6.0, color=K)

    ax.set_title("(f)  Apples-to-Apples Broadband EE", loc="left")
    ax.set_xticks(xf)
    ax.set_xticklabels([gl for _, gl in geoms])
    ax.set_ylabel(r"Broadband $\mathrm{EE}_V^{\mathrm{broad}}$")
    ax.set_ylim(0, 960)
    ax.set_yticks([0, 200, 400, 600])
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", fontsize=6.0, ncol=2, columnspacing=0.9, handletextpad=0.45)

    out_pdf = OUT_DIR / "gap-and-support-realism-audit.pdf"
    out_png = OUT_DIR / "gap-and-support-realism-audit.png"
    fig.savefig(out_pdf, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(
            fig, OUT_DIR, "gap-and-support-realism-audit",
            dpi=300, bbox_inches="tight", pad_inches=0.04,
        )
        print(f"[FIG] Saved dark {d_pdf} and {d_png}")
    plt.close(fig)
    print(f"[FIG] Saved {out_pdf} and {out_png}")


def write_peak_summary_table(summary: dict) -> None:
    rows_spec = [
        ("open_3nm",    r"Open air, $h_{\text{gap}} = 3\,\text{nm}$"),
        ("open_5nm",    r"Open air, $h_{\text{gap}} = 5\,\text{nm}$ (ref.)$^\dagger$"),
        ("open_8nm",    r"Open air, $h_{\text{gap}} = 8\,\text{nm}$"),
        ("ped20_sio2",  r"$\ce{SiO2}$ pedestal, $r_{\text{ped}} = 20\,\text{nm}$"),
        ("ped30_sio2",  r"$\ce{SiO2}$ pedestal, $r_{\text{ped}} = 30\,\text{nm}$"),
        ("ped40_sio2",  r"$\ce{SiO2}$ pedestal, $r_{\text{ped}} = 40\,\text{nm}$"),
        ("sio2_5p2nm",  r"$5.2\,\text{nm}$ $\ce{SiO2}$ spacer ($n = 1.454$)"),
        ("al2o3_5p2nm", r"$5.2\,\text{nm}$ $\ce{Al2O3}$ spacer ($n = 1.76$)"),
        ("facet_0p20",  r"Bottom facet, $a/r = 0.20$ ($5\,\text{nm}$ air)"),
        ("facet_0p30",  r"Bottom facet, $a/r = 0.30$ ($5\,\text{nm}$ air)"),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/gap-and-support-realism-audit/src/generate_gap_and_support_realism_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Configuration ($\rho = 0$ in Solid)} & \thdr{\tstack{$\text{F1}$ ($\text{1|3}^-$, $\lambda_L$)}{Peak ($\Delta\lambda$) / Ret.}} & \thdr{\tstack{$\text{F2}$ ($\text{2|3}$, $\lambda_L$)}{Peak ($\Delta\lambda$) / Ret.}} & \thdr{\tstack{$\text{F2}$ ($\text{2|3}$, $\ce{H2O}$)}{Peak ($\Delta\lambda$) / Ret.}} & \thdr{\tstack{$\text{F4}$ ($\text{1|3}^+$, $\lambda_L$)}{Peak ($\Delta\lambda$) / Ret.}} \\",
        r"\midrule",
    ]
    def fmt_int(x: float) -> str:
        return f"{x:,.0f}".replace(",", "{,}")

    for sk, label in rows_spec:
        cells = []
        for mk in MODE_KEYS:
            d = summary["cross_support"][mk][sk]
            if d.get("quenched_fano_dip"):
                cells.append(r"\tstack{Fano dip ($63$ at $785$)}{\astTableSub{min $12.4^\ddagger$}}")
            elif sk == "open_5nm":
                pk = d["makima_peak_EE_Vm"]
                wl = d["makima_peak_wl_nm"]
                cells.append(f"\\tstack{{${fmt_int(pk)}$}}{{\\astTableSub{{${wl:.1f}\\,\\text{{nm}}$}}}}")
            else:
                pk = d["makima_peak_EE_Vm"]
                dwl = d["delta_peak_wl_nm"]
                dwl_s = f"{dwl:+.1f}" if abs(dwl) >= 1.0 else f"{dwl:+.2f}"
                pr = d["peak_ret_pct"]
                fr = d["ref_ret_pct"]
                cells.append(
                    f"\\tstack{{${fmt_int(pk)}$ (${dwl_s}\\,\\text{{nm}}$)}}{{\\astTableSub{{${pr:.1f}\\%$ / ${fr:.1f}\\%$}}}}"
                )
        if sk in ("ped20_sio2", "sio2_5p2nm", "facet_0p20"):
            lines.append(r"\midrule")
        lines.append(f"{label} & " + " & ".join(cells) + r" \\")
    lines.extend([
        r"\midrule",
        r"Post-hoc 3D-field steric mask ($r_{\text{ped}} = 20 / 30\,\text{nm}$) & "
        + " & ".join([
            f"${summary['d2_geometric_mask'][mk]['r20_pct']:.1f}\\%$ / ${summary['d2_geometric_mask'][mk]['r30_pct']:.1f}\\%$"
            for mk in MODE_KEYS
        ])
        + r" \\",
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "gap-and-support-peak-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def write_stokes_broadband_table(summary: dict) -> None:
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/gap-and-support-realism-audit/src/generate_gap_and_support_realism_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{llcCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum} & \thdr{Support ($d_{\text{vdW}}$)} & \thdr{$\mathrm{EE}_V^{\text{broad}}$} & \thdr{\tstack{$\mathrm{EE}_S^{\text{broad}}$}{($\times 10^3$)}} & \thdr{$\ce{SF6}$} & \thdr{$\ce{CO2}$} & \thdr{$\ce{H2S}$} & \thdr{$\ce{CH4}$} & \thdr{$\ce{H2O}$} \\",
        r"\midrule",
    ]
    row_groups = [
        ("F1",  r"$\text{F1}$ ($\text{1|3}^-$)",       summary["stokes_integrals"]["F1"]),
        ("F2b", r"$\text{F2b}$ ($\text{2|3}$ broad)",  summary["f2b_broad_integrals"]),
        ("F4",  r"$\text{F4}$ ($\text{1|3}^+$)",       summary["stokes_integrals"]["F4"]),
    ]
    for gi, (gk, gtex, src) in enumerate(row_groups):
        if gi > 0:
            lines.append(r"\midrule")
        base_b = src["open_air"]["EE_V_broad"]
        for sk, stex in [
            ("open_air", r"Open air ($5\,\text{nm}$)"),
            ("ped30",    r"$\ce{SiO2}$ ped.\ ($30\,\text{nm}$)"),
            ("sio2_5nm", r"$\ce{SiO2}$ spacer ($5.2\,\text{nm}$)"),
        ]:
            d = src[sk]
            ret = d["EE_V_broad"] / base_b * 100.0
            b_cell = f"${d['EE_V_broad']:.1f}$ (ref.)" if sk == "open_air" else f"${d['EE_V_broad']:.1f}$ (${ret:.1f}\\%$)"
            s_cell = f"${d['EE_S_broad'] / 1000.0:.1f}$"
            g_cells = [f"${d['EE_V_' + gas]:,.0f}$".replace(",", "{,}") for gas in ("SF6", "CO2", "H2S", "CH4", "H2O")]
            lbl = gtex if sk == "open_air" else ""
            lines.append(f"{lbl} & {stex} & {b_cell} & {s_cell} & " + " & ".join(g_cells) + r" \\")
            if gk == "F2b":
                v05 = d["EE_V_broad_vdw05"]
                v10 = d["EE_V_broad_vdw10"]
                r05 = v05 / src["open_air"]["EE_V_broad_vdw05"] * 100.0
                lines.append(
                    f" & \\quad\\textit{{vdW check}} ($0.5 / 1.0\\,\\text{{nm}}$) & \\tstack{{${v05:.1f}$ / ${v10:.1f}$}}{{\\astTableSub{{(${r05:.1f}\\%$)$^\\dagger$}}}} & --- & --- & --- & --- & --- & --- \\\\"
                )
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "supported-stokes-and-broadband-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    import sys
    tables_only = "--tables-only" in sys.argv
    configure_style()
    summary = json.loads((RAW_D4 / "d4a_p1_analytics_summary.json").read_text(encoding="utf-8"))
    if not tables_only:
        build_figure(summary)
    write_peak_summary_table(summary)
    write_stokes_broadband_table(summary)
    print("[DONE] generate_gap_and_support_realism_audit.py completed.")


if __name__ == "__main__":
    main()
