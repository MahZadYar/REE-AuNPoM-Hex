#!/usr/bin/env python3
"""Generate publication-grade Stage D4d (P-4 / P-4d) SI figure and booktabs LaTeX tables:
  - Deliverables/Visualizations/polarization-crosspol-anisotropic-audit/out/
      polarization-crosspol-anisotropic-audit.{pdf,png}  (16.2 x 16.8 cm, 3x2 composite)
      dark/polarization-crosspol-anisotropic-audit.{pdf,png}  (when PUB_EXPORT_DARK=1)
  - Deliverables/Tables/polarization-crosspol-anisotropic-summary/out/
      polarization-symmetry-and-circular-summary.tex
      anisotropic-raman-tensor-summary.tex

Reads strictly from canonical Stage D4d (P-4) archives:
  - Database/Raw/Simulation/d4-physical-realism/d4d_p4_analytics_summary.json
  - Database/Raw/Simulation/d4-physical-realism/p4b_twopol_stokes_and_aniso_spectra.csv
  - Codebase/utilities/audits/results_d2/d2_3d_field_physics_audit.json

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
import os
import sys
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
D2_JSON = REPO_ROOT / "Codebase" / "utilities" / "audits" / "results_d2" / "d2_3d_field_physics_audit.json"

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "polarization-crosspol-anisotropic-summary" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TBL_DIR.mkdir(parents=True, exist_ok=True)

# OKHSL Canonical Palette (STYLE.md §1)
A40 = "#241ec3"  # Blue
A60 = "#5d78da"
A70 = "#809aec"
A80 = "#a7bbf9"
B40 = "#5d00a6"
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
G90 = "#dedede"
W = "#ffffff"
K = "#000000"

LIGHTER_FILL = {
    A40: A80,
    B50: B80,
    C60: C80,
    D70: D90,
    G30: G90,
}

LAMBDA_L_NM = 785.0

B_GEOMS = ["F1", "F2b", "F2", "F4", "F3", "F11b"]
GEOM_LBL = {
    "F1":   r"F1 (1|3$^{-}$)",
    "F2b":  r"F2b (2|3 broad)",
    "F2":   r"F2 (2|3 H$_2$O)",
    "F4":   r"F4 (1|3$^{+}$)",
    "F3":   r"F3 (1|0)",
    "F11":  r"F11 (1|1 L)",
    "F11b": r"F11b (1|1 broad)",
}
GEOM_COL = {
    "F1":   A40,
    "F2b":  C60,
    "F2":   B50,
    "F4":   D70,
    "F3":   G30,
    "F11b": C60,
}
GEOM_LS = {
    "F1":   "-",
    "F2b":  "-",
    "F2":   "-",
    "F4":   "-",
    "F3":   "-",
    "F11b": "--",
}
GEOM_MK = {
    "F1":   "o",
    "F2b":  "o",
    "F2":   "o",
    "F4":   "o",
    "F3":   "o",
    "F11b": "s",
}
GEOM_TEX = {
    "F1":   r"$\text{F1}$ ($\text{1|3}^-$)",
    "F2b":  r"$\text{F2b}$ ($\text{2|3}$ broad)",
    "F2":   r"$\text{F2}$ ($\text{2|3}$ $\ce{H2O}$)",
    "F4":   r"$\text{F4}$ ($\text{1|3}^+$)",
    "F3":   r"$\text{F3}$ ($\text{1|0}$)",
    "F11":  r"$\text{F11}$ ($\text{1|1}$ $L$)",
    "F11b": r"$\text{F11b}$ ($\text{1|1}$ broad)",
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
        "xtick.minor.width": 0.40,
        "ytick.minor.width": 0.40,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.color": K,
        "ytick.color": K,
        "grid.linewidth": 0.50,
        "grid.alpha": 0.10,
        "grid.color": K,
        "legend.fontsize": 6.0,
        "legend.frameon": True,
        "legend.facecolor": W,
        "legend.framealpha": 0.50,
        "legend.edgecolor": "none",
        "figure.dpi": 300,
    })


def makima_xy(
    x: np.ndarray,
    y: np.ndarray,
    n: int = 360,
    logy: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    xa = np.asarray(x, float)
    ya = np.asarray(y, float)
    ok = np.isfinite(xa) & np.isfinite(ya)
    if logy:
        ok &= ya > 0
    xa, ya = xa[ok], ya[ok]
    order = np.argsort(xa)
    xa, ya = xa[order], ya[order]
    xu, idx = np.unique(np.round(xa, 7), return_index=True)
    yu = ya[idx]
    if len(xu) < 2:
        return xu, yu
    yt = np.log10(yu) if logy else yu
    xd = np.linspace(xu[0], xu[-1], n)
    yd = Akima1DInterpolator(xu, yt, method="makima")(xd) if len(xu) >= 3 else np.interp(xd, xu, yt)
    return xd, (np.power(10.0, yd) if logy else yd)


def wl_to_shift(wl_nm: np.ndarray) -> np.ndarray:
    return (1.0 / LAMBDA_L_NM - 1.0 / np.asarray(wl_nm, float)) * 1.0e7


def load_p4b_data() -> dict[str, dict[str, np.ndarray]]:
    grouped: dict[str, list[dict[str, str]]] = {g: [] for g in B_GEOMS}
    with (RAW_D4 / "p4b_twopol_stokes_and_aniso_spectra.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "ok" and row["geomTag"] in grouped:
                grouped[row["geomTag"]].append(row)
    out: dict[str, dict[str, np.ndarray]] = {}
    for g in B_GEOMS:
        rows = sorted(grouped[g], key=lambda r: float(r["lambda_nm"]))
        wl = np.array([float(r["lambda_nm"]) for r in rows])
        out[g] = {
            "wl": wl,
            "nu": wl_to_shift(wl),
            "EE_V_yy_I1": np.array([float(r["EE_V_yy_I1"]) for r in rows]),
            "EE_V_yx_I1": np.array([float(r["EE_V_yx_I1"]) for r in rows]),
            "EE_S_yy_nn": np.array([float(r["EE_S_yy_nn"]) for r in rows]),
            "EE_S_yx_nn": np.array([float(r["EE_S_yx_nn"]) for r in rows]),
            "EE_S_yy_tt": np.array([float(r["EE_S_yy_tt"]) for r in rows]),
            "EE_S_yx_tt": np.array([float(r["EE_S_yx_tt"]) for r in rows]),
        }
    return out


def fmt_int_tex(v: float) -> str:
    return f"{round(v):,}".replace(",", "{,}")


def style_ax(ax: plt.Axes) -> None:
    ax.grid(True, which="major")
    ax.set_axisbelow(True)


def build_figure(summary: dict, p4b_data: dict, d2_map: dict) -> None:
    az = summary["p4a_azimuthal"]
    d2_dir = summary["p4a_d2_direct"]
    bm = summary["p4b_metrics"]
    p4c = summary["p4c_circular"]

    fig = plt.figure(figsize=(16.2 / 2.54, 16.8 / 2.54))
    gs = fig.add_gridspec(
        3, 2,
        hspace=0.40, wspace=0.25,
        left=0.088, right=0.985, top=0.960, bottom=0.068,
    )

    # ------------------------------------------------------------------
    # Panel a: Continuous C6 Azimuthal Ripple (0-90 deg, 7 angles)
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[0, 0])
    style_ax(ax)
    az_keys = [
        "F1@785", "F4@785", "F2b@785", "F2@785", "F2@1101.1",
        "F3@785", "F11@785", "F11b@785", "F11b@840.3",
    ]
    xb = np.arange(len(az_keys))
    w = 0.20
    ax.set_yscale("log")
    y0_a = 3.0e-4
    bar_handles = []
    for j, (fld, col, lbl) in enumerate([
        ("Abs_pp",        A40, "Abs"),
        ("EEV_ptp_pct",   C60, r"$\mathrm{EE}_V$"),
        ("EES_ptp_pct",   B50, r"$\mathrm{EE}_S$"),
        ("EFmax_ptp_pct", D70, r"$\mathrm{EF}_{\max}$"),
    ]):
        vals = np.array([az[k][fld] for k in az_keys], dtype=float)
        bc = ax.bar(
            xb + (j - 1.5) * w, np.maximum(vals - y0_a, 1.0e-6), bottom=y0_a, width=w,
            color=col, edgecolor="none", linewidth=0.0, alpha=1.0,
            label=lbl, zorder=3,
        )
        bar_handles.append(bc)
    ref_line = ax.axhline(0.14, color=K, ls="--", lw=0.65, label=r"0$^\circ$/90$^\circ$", zorder=2)
    ax.set_ylim(y0_a, 10.0)
    ax.yaxis.set_major_locator(mticker.FixedLocator([1e-3, 1e-2, 1e-1, 1.0, 10.0]))
    ax.yaxis.set_major_formatter(mticker.FixedFormatter(["0.001", "0.01", "0.1", "1", "10"]))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xticks(xb)
    ax.set_xticklabels([k.replace("@", "\n").replace("1101.1", "1101") for k in az_keys], fontsize=6.0)
    ax.set_ylabel(r"Peak-to-Peak Ripple (pp or %)")
    ax.set_title("(a)  Continuous C₆ Azimuthal Ripple (0°–90°)", loc="left", pad=4)
    leg_bars = ax.legend(
        handles=bar_handles, loc="upper left", bbox_to_anchor=(0.005, 1.005),
        ncol=4, fontsize=6.0, handlelength=0.85, handletextpad=0.28,
        columnspacing=0.52, borderpad=0.18, borderaxespad=0.22,
    )
    ax.add_artist(leg_bars)
    ax.legend(
        handles=[ref_line], loc="upper right", bbox_to_anchor=(0.995, 1.005),
        ncol=1, fontsize=6.0, handlelength=1.1, handletextpad=0.30,
        borderpad=0.18, borderaxespad=0.22,
    )

    # ------------------------------------------------------------------
    # Panel b: Direct 2-Pol Quadratic-FEM vs. D2 C3 Cross-Pol Parity
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[0, 1])
    style_ax(ax)
    d2_pairs = [
        ("F1",   ("EEvBroad", "1|3-")),
        ("F4",   ("EEvBroad", "1|3+")),
        ("F2b",  ("EEvBroad", "2|3")),
        ("F2",   ("EEvH2O",   "2|3")),
        ("F11b", ("EEvBroad", "1|1")),
        ("F11",  ("EEvL",     "1|1")),
    ]
    xd = np.arange(len(d2_pairs))
    vals_d2V  = [100.0 * d2_map[k]["cross_pol_c3"]["yx_over_yy_iso"] for _, k in d2_pairs]
    vals_dirV = [d2_dir[g]["V_yx_over_yy_pct"] for g, _ in d2_pairs]
    vals_dirS = [d2_dir[g]["S_yx_over_yy_pct"] for g, _ in d2_pairs]
    ax.bar(xd - 0.26, vals_d2V,  width=0.26, color=B50, edgecolor="none", linewidth=0.0, alpha=1.0, label=r"$C_3$-Rotated Vol.", zorder=3)
    ax.bar(xd,        vals_dirV, width=0.26, color=A40, edgecolor="none", linewidth=0.0, alpha=1.0, label=r"Direct 2-Pol Vol.", zorder=3)
    ax.bar(xd + 0.26, vals_dirS, width=0.26, color=C60, edgecolor="none", linewidth=0.0, alpha=1.0, label=r"Direct 2-Pol Surf.", zorder=3)
    ax.axhline(100.0 / 3.0, color=K, ls="--", lw=0.70, label="Uniaxial 1/3", zorder=2)
    ax.set_ylim(20.0, 41.5)
    ax.set_yticks([20, 25, 30, 35, 40])
    ax.set_xticks(xd)
    ax.set_xticklabels([f"{g}\n({k[1].replace('-', '⁻').replace('+', '⁺')})" for g, k in d2_pairs], fontsize=6.0)
    ax.set_ylabel(r"Cross / Co Ratio $\mathrm{EE}_{yx}/\mathrm{EE}_{yy}$ (%)")
    ax.set_title("(b)  Direct 2-Pol vs. C₃-Rotated Cross-Pol Parity", loc="left", pad=4)
    ax.legend(loc="upper left", ncol=2, fontsize=6.0, handlelength=1.2, columnspacing=0.8)

    # ------------------------------------------------------------------
    # Panel c: Full-Spectrum Stokes Depolarization rho_SERS,V(dnu)
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[1, 0])
    style_ax(ax)
    h_geom = []
    for gt in B_GEOMS:
        d = p4b_data[gt]
        m = (d["nu"] >= 80.0) & (d["nu"] <= 4250.0)
        rv = d["EE_V_yx_I1"][m] / np.maximum(1e-30, d["EE_V_yy_I1"][m])
        xn, yn = makima_xy(d["nu"][m], rv, n=380)
        col = GEOM_COL[gt]
        ls = GEOM_LS[gt]
        mk = GEOM_MK[gt]
        mfc = LIGHTER_FILL[col]
        ax.plot(xn, yn, color=col, ls=ls, lw=1.05, zorder=3)
        ax.plot(d["nu"][m], rv, color=col, ls="none", marker=mk, ms=2.3,
                mec=col, mfc=mfc, mew=0.85, alpha=1.0, zorder=4)
        hl, = ax.plot([], [], color=col, ls=ls, lw=1.05, marker=mk, ms=2.4,
                      mec=col, mfc=mfc, mew=0.85, label=GEOM_LBL[gt])
        h_geom.append(hl)
    ax.axhline(1.0 / 3.0, color=K, ls="--", lw=0.70, zorder=2)

    # Dynamic F2 Fano dip annotation
    df2 = p4b_data["F2"]
    mf2 = (df2["nu"] >= 80.0) & (df2["nu"] <= 4250.0)
    rvf2 = df2["EE_V_yx_I1"][mf2] / np.maximum(1e-30, df2["EE_V_yy_I1"][mf2])
    i_dip = int(np.argmin(rvf2))
    nu_dip = float(df2["nu"][mf2][i_dip])
    wl_dip = float(df2["wl"][mf2][i_dip])
    y_dip = float(rvf2[i_dip])
    ax.annotate(
        f"F2 Fano dip\n({wl_dip:.0f} nm, {100*y_dip:.2f}%)",
        xy=(nu_dip, y_dip),
        xytext=(nu_dip - 1020.0, 0.222),
        fontsize=6.0, color=B40, ha="center", va="center",
        arrowprops=dict(arrowstyle="->", lw=0.60, color=B40, shrinkA=1, shrinkB=2.5),
    )

    ax.set_xlim(100.0, 4200.0)
    ax.set_ylim(0.20, 0.40)
    ax.set_yticks([0.20, 0.25, 0.30, 0.35, 0.40])
    ax.set_xlabel(r"Raman Shift $\Delta\tilde{\nu}$ ($\mathrm{cm}^{-1}$)")
    ax.set_ylabel(r"Volume $\rho_{\mathrm{SERS},V}(\Delta\tilde{\nu})$")
    ax.set_title("(c)  Full-Spectrum Stokes Depolarization (ρ = 0)", loc="left", pad=4)
    ax.legend(handles=h_geom, loc="upper center", ncol=3,
              fontsize=6.0, handlelength=1.25, columnspacing=0.65, handletextpad=0.35, bbox_to_anchor=(0.50, 0.99))

    # ------------------------------------------------------------------
    # Panel d: Native RHCP/LHCP Depression & 1|1 Helicity Flip
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[1, 1])
    style_ax(ax)
    clbls = [f"{r['geomTag']}\n{float(r['lambda_nm']):.0f}" for r in p4c]
    xc = np.arange(len(p4c))
    vpp = [float(r["V_pp_over_yy"]) for r in p4c]
    vpm = [float(r["V_pm_over_yy"]) for r in p4c]
    ax.bar(xc - 0.18, vpp, width=0.36, color=A40, edgecolor="none", linewidth=0.0, alpha=1.0,
           label=r"Co-handed $\mathrm{EE}_V^{++}/\mathrm{EE}_V^{yy}$", zorder=3)
    ax.bar(xc + 0.18, vpm, width=0.36, color=C60, edgecolor="none", linewidth=0.0, alpha=1.0,
           label=r"Opp.-handed $\mathrm{EE}_V^{+-}/\mathrm{EE}_V^{yy}$", zorder=3)
    ax.axhline(2.0 / 3.0, color=K, ls="--", lw=0.75, label=r"Uniaxial $2/3$ ($-33.3\%$)", zorder=2)
    # Clean callout for F11 helicity flip
    i_f11 = len(p4c) - 1
    ax.text(xc[i_f11], vpm[i_f11] + 0.018, "++/+- =\n0.762", ha="center", va="bottom",
            fontsize=6.0, color=G30)
    ax.set_ylim(0.35, 0.90)
    ax.set_yticks([0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    ax.set_xticks(xc)
    ax.set_xticklabels(clbls, fontsize=6.0)
    ax.set_ylabel(r"Circular / Linear Co-Pol Ratio")
    ax.set_title("(d)  Native RHCP/LHCP Depression & Helicity Flip", loc="left", pad=4)
    ax.legend(loc="upper left", fontsize=6.0, handlelength=1.25)

    # ------------------------------------------------------------------
    # Panel e: Curved-Surface Selection-Rule Contrast EE_S,nn / EE_S,tt
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[2, 0])
    style_ax(ax)
    for gt in B_GEOMS:
        d = p4b_data[gt]
        m = (d["nu"] >= 80.0) & (d["nu"] <= 4250.0)
        rnn = (d["EE_S_yy_nn"][m] + d["EE_S_yx_nn"][m]) / np.maximum(1e-30, d["EE_S_yy_tt"][m] + d["EE_S_yx_tt"][m])
        xn, yn = makima_xy(d["nu"][m], rnn, n=380, logy=True)
        col = GEOM_COL[gt]
        ls = GEOM_LS[gt]
        mk = GEOM_MK[gt]
        mfc = LIGHTER_FILL[col]
        ax.plot(xn, yn, color=col, ls=ls, lw=1.05, zorder=3)
        ax.plot(d["nu"][m], rnn, color=col, ls="none", marker=mk, ms=2.3,
                mec=col, mfc=mfc, mew=0.85, alpha=1.0, zorder=4)
    ax.set_yscale("log")
    ax.set_xlim(100.0, 4200.0)
    ax.set_ylim(1.5e3, 7.8e4)
    ax.yaxis.set_major_locator(mticker.FixedLocator([2e3, 5e3, 1e4, 2e4, 5e4]))
    ax.yaxis.set_major_formatter(mticker.FixedFormatter([r"$2\times10^3$", r"$5\times10^3$", r"$10^4$", r"$2\times10^4$", r"$5\times10^4$"]))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xlabel(r"Raman Shift $\Delta\tilde{\nu}$ ($\mathrm{cm}^{-1}$)")
    ax.set_ylabel(r"Surface Contrast $\mathrm{EE}_{S,nn}/\mathrm{EE}_{S,tt}$")
    ax.set_title("(e)  Curved-Surface Normal / Tangential Contrast", loc="left", pad=4)
    ax.legend(handles=h_geom, loc="upper center", ncol=3,
              fontsize=6.0, handlelength=1.25, columnspacing=0.65, handletextpad=0.35, bbox_to_anchor=(0.50, 0.985))

    # ------------------------------------------------------------------
    # Panel f: Volume Orientation-Locked Tensor Archetypes (broadband)
    # ------------------------------------------------------------------
    ax = fig.add_subplot(gs[2, 1])
    style_ax(ax)
    xg = np.arange(len(B_GEOMS))
    wt = 0.20
    all_v = []
    for j, (ak, col, lbl) in enumerate([
        ("iso", A40, r"Isotropic ($\mathbf{I}$)"),
        ("zz",  C60, r"Vertical ($\alpha_{zz}$)"),
        ("zx",  B50, r"Bending ($\alpha_{zx}$)"),
        ("xy",  D70, r"Planar 2D ($\alpha_{xy}$)"),
    ]):
        vals = [bm[g]["aniso_V"][ak] for g in B_GEOMS]
        all_v.extend(vals)
        ax.bar(xg + (j - 1.5) * wt, vals, width=wt,
               color=col, edgecolor="none", linewidth=0.0, alpha=1.0,
               label=lbl, zorder=3)
    ax.set_yscale("log")
    ax.set_ylim(min(all_v) / 1.8, max(all_v) * 18.0)
    ax.yaxis.set_major_locator(mticker.LogLocator(base=10.0, numticks=5))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xticks(xg)
    ax.set_xticklabels([GEOM_LBL[g].replace(" (", "\n(") for g in B_GEOMS], fontsize=6.0)
    ax.set_ylabel(r"Unpol. $\mathrm{EE}_V^{\mathrm{broad}}$ (Norm. to $I_{\mathrm{tot}}$)")
    ax.set_title("(f)  Volume Orientation-Locked Tensor Archetypes", loc="left", pad=4)
    ax.legend(loc="upper center", ncol=2, fontsize=6.0, handlelength=1.25, columnspacing=1.0)

    out_pdf = OUT_DIR / "polarization-crosspol-anisotropic-audit.pdf"
    out_png = OUT_DIR / "polarization-crosspol-anisotropic-audit.png"
    fig.savefig(out_pdf, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(
            fig, OUT_DIR, "polarization-crosspol-anisotropic-audit",
            dpi=300, bbox_inches="tight", pad_inches=0.04,
        )
        print(f"[FIG] Saved dark {d_pdf} and {d_png}")
    plt.close(fig)
    print(f"[FIG] Saved {out_pdf} and {out_png}")


def write_polarization_circular_table(summary: dict) -> None:
    az = summary["p4a_azimuthal"]
    d2_dir = summary["p4a_d2_direct"]
    p4c = summary["p4c_circular"]

    # Map Part A rows (azimuthal 785 + direct 2-wl D2 parity where available)
    part_a_specs = [
        ("F1",   "F1@785",     "F1"),
        ("F4",   "F4@785",     "F4"),
        ("F2b",  "F2b@785",    "F2b"),
        ("F2",   "F2@785",     "F2"),
        ("F2",   "F2@1101.1",  None),
        ("F3",   "F3@785",     None),
        ("F11b", "F11b@785",   "F11b"),
        ("F11b", "F11b@840.3", None),
        ("F11",  "F11@785",    "F11"),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/polarization-crosspol-anisotropic-audit/src/generate_polarization_crosspol_anisotropic_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{2.2pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{10}{l}{\tpanel{Part A: Continuous $C_6$ Azimuthal Ripple (0\textdegree--90\textdegree, 7 Angles) and Direct 2-Pol Cross-Pol Parity}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{\tstack{State}{($\lambda$ nm)}} & \thdr{\tstack{Abs ptp}{(pp)}} & \thdr{\tstack{$\mathrm{EE}_V$}{ptp}} & \thdr{\tstack{$\mathrm{EE}_S$}{ptp}} & \thdr{\tstack{$\mathrm{EF}_{\max}$}{ptp}} & \thdr{Ratio$^\dagger$} & \thdr{\tstack{2-Pol}{$\lambda_R$}} & \thdr{\tstack{$V$ $yx/yy$}{($S$)}} & \thdr{\tstack{$|C_6|$}{($V$)}} & \thdr{\tstack{Recip.}{($V$)}} \\",
        r"\midrule",
    ]
    for gt, akey, dkey in part_a_specs:
        a = az[akey]
        wl_str = akey.split("@")[1]
        ratio = a["EFmax_ptp_pct"] / a["EEV_ptp_pct"]
        if dkey is not None and dkey in d2_dir:
            dd = d2_dir[dkey]
            c_wl = f"${dd['wl_R']:.1f}$"
            c_yx = f"\\tstack{{${dd['V_yx_over_yy_pct']:.2f}\\%$}}{{\\astTableSub{{(${dd['S_yx_over_yy_pct']:.2f}\\%$)}}}}"
            c_c6 = f"${abs(dd['V_c6_pct']):.3f}$\\%"
            c_rc = f"${dd['V_recip_pct']:.3f}$\\%"
        else:
            c_wl, c_yx, c_c6, c_rc = "---", "---", "---", "---"
        lines.append(
            f"{GEOM_TEX[gt]} (${wl_str}$) & ${a['Abs_pp']:.3f}$ & ${a['EEV_ptp_pct']:.3f}$\\% "
            f"& ${a['EES_ptp_pct']:.3f}$\\% & ${a['EFmax_ptp_pct']:.2f}$\\% & ${ratio:.1f}\\times$ "
            f"& {c_wl} & {c_yx} & {c_c6} & {c_rc} \\\\"
        )

    lines.extend([
        r"\midrule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{10}{l}{\tpanel{Part B: Native Circular-Polarization (\texttt{RHCP}/\texttt{LHCP}) Ablation and Sum Conservation}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{\tstack{State}{($\lambda$ nm)}} & \thdr{\tstack{$\mathrm{Abs}$}{$S_0$ / $R$}} & \thdr{\tstack{$V$}{$++/yy$}} & \thdr{\tstack{$V$}{$+-/yy$}} & \thdr{$++/+- $} & \thdr{\tstack{$V$}{Cons.$^\ddagger$}} & \thdr{\tstack{$S$}{$++/yy$}} & \thdr{\tstack{$S$}{$+-/yy$}} & \thdr{\tstack{$S$}{Cons.$^\ddagger$}} & \thdr{\tstack{$zz_{++}$ /}{$xy_{+-}$}} \\",
        r"\midrule",
    ])
    for r in p4c:
        gt = r["geomTag"]
        wl = float(r["lambda_nm"])
        zz_sh = 100.0 * float(r["EE_V_pp_zz"]) / float(r["EE_V_pp"])
        xy_sh = 100.0 * float(r["EE_V_pm_xy"]) / float(r["EE_V_pm"])
        lines.append(
            f"{GEOM_TEX[gt]} (${wl:.1f}$) & \\tstack{{${float(r['Abs_S0']):.2f}\\%$}}{{\\astTableSub{{${float(r['Abs_RHCP']):.2f}\\%$}}}} "
            f"& ${float(r['V_pp_over_yy']):.3f}$ & ${float(r['V_pm_over_yy']):.3f}$ "
            f"& ${float(r['V_pp_over_pm']):.3f}$ & ${float(r['V_sum_cons_pct']):+.3f}$\\% "
            f"& ${float(r['S_pp_over_yy']):.3f}$ & ${float(r['S_pm_over_yy']):.3f}$ "
            f"& ${float(r['S_sum_cons_pct']):+.3f}$\\% & ${zz_sh:.1f}$ / ${xy_sh:.1f}$\\% \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "polarization-symmetry-and-circular-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def write_anisotropic_table(summary: dict) -> None:
    bm = summary["p4b_metrics"]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/polarization-crosspol-anisotropic-audit/src/generate_polarization_crosspol_anisotropic_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{2.8pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{9}{l}{\tpanel{Part A: Volumetric Broadband Unpolarized $\mathrm{EE}_V^{\text{broad}}$ (Norm.\ to $I_{\text{tot}}$) and Depolarization Collapse}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum (Basin)} & \thdr{\tstack{Iso.}{($\mathbf{I}$)}} & \thdr{\tstack{Vert.}{($\alpha_{zz}$)}} & \thdr{\tstack{Bend.}{($\alpha_{zx}$)}} & \thdr{\tstack{Planar}{($\alpha_{xy}$)}} & \thdr{$B_{1g}$} & \thdr{$zz/xy$} & \thdr{\tstack{$\rho_{\text{SERS},V}$}{($\rho=0$)}} & \thdr{\tstack{$\rho_{\text{SERS},V}$}{($0.75$)}} \\",
        r"\midrule",
    ]
    for gt in B_GEOMS:
        m = bm[gt]
        av = m["aniso_V"]
        lines.append(
            f"{GEOM_TEX[gt]} & ${av['iso']:.1f}$ & \\tstack{{${fmt_int_tex(av['zz'])}$}}{{\\astTableSub{{${av['zz']/av['iso']:.2f}\\times$}}}} "
            f"& ${av['zx']:.1f}$ & ${av['xy']:.1f}$ & ${av['b1g']:.1f}$ & ${av['raw_zz_over_xy']:.1f}$ "
            f"& ${100*m['sers_rho_V']['0.00']:.2f}$\\% & ${100*m['sers_rho_V']['0.75']:.2f}$\\% \\\\"
        )

    lines.extend([
        r"\midrule",
        r"\rowcolor{astTableSubhead}",
        r"\multicolumn{9}{l}{\tpanel{Part B: Surface Broadband Unpolarized $\mathrm{EE}_S^{\text{broad}}$ (Norm.\ to $I_{\text{tot}}$) and Curved-Surface Selection Rules}} \\",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum (Basin)} & \thdr{\tstack{Iso.}{($\mathbf{I}$)}} & \thdr{\tstack{Normal}{($\alpha_{nn}$)}} & \thdr{\tstack{Tilt}{($\alpha_{nt}$)}} & \thdr{\tstack{Tang.}{($\alpha_{tt}$)}} & \thdr{\tstack{Lab}{$\alpha_{xy}$}} & \thdr{$nn/tt$} & \thdr{\tstack{$\rho_{\text{SERS},S}$}{($\rho=0$)}} & \thdr{\tstack{$\rho_{\text{SERS},S}$}{($0.75$)}} \\",
        r"\midrule",
    ])
    for gt in B_GEOMS:
        m = bm[gt]
        as_ = m["aniso_S"]
        lines.append(
            f"{GEOM_TEX[gt]} & ${fmt_int_tex(as_['iso'])}$ & \\tstack{{${fmt_int_tex(as_['nn'])}$}}{{\\astTableSub{{${as_['nn']/as_['iso']:.2f}\\times$}}}} "
            f"& ${fmt_int_tex(as_['nt'])}$ & ${as_['tt']:.0f}$ & ${fmt_int_tex(as_['xy'])}$ & ${fmt_int_tex(as_['raw_nn_over_tt'])}$ "
            f"& ${100*m['sers_rho_S']['0.00']:.2f}$\\% & ${100*m['sers_rho_S']['0.75']:.2f}$\\% \\\\"
        )

    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "anisotropic-raman-tensor-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    import sys
    tables_only = "--tables-only" in sys.argv
    configure_style()
    summary = json.loads((RAW_D4 / "d4d_p4_analytics_summary.json").read_text(encoding="utf-8"))
    if not tables_only:
        p4b_data = load_p4b_data()
        d2_raw = json.loads(D2_JSON.read_text(encoding="utf-8"))
        d2_map = {(r["group"], r["basin"]): r for r in d2_raw["records"]}
        build_figure(summary, p4b_data, d2_map)
    write_polarization_circular_table(summary)
    write_anisotropic_table(summary)
    print("[DONE] generate_polarization_crosspol_anisotropic_audit.py completed.")


if __name__ == "__main__":
    main()
