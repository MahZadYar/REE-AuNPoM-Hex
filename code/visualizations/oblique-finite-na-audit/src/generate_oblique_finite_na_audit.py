#!/usr/bin/env python3
"""Generate publication-grade Stage D4b (P-2) SI figure and booktabs LaTeX tables:
  - Deliverables/Visualizations/oblique-finite-na-audit/out/
      oblique-finite-na-audit.{pdf,png}  (16.2 x 16.6 cm, 3x2 composite)
      dark/oblique-finite-na-audit.{pdf,png}  (when PUB_EXPORT_DARK=1)
  - Deliverables/Tables/oblique-finite-na-summary/out/
      oblique-angular-and-na-summary.tex
      oblique-stokes-and-broadband-summary.tex

Reads strictly from canonical Stage D4b (P-2) analytics archive:
  - Database/Raw/Simulation/d4-physical-realism/d4b_p2_analytics_summary.json

Conforms strictly to STYLE.md & NOTATION.md:
  - OKHSL palette only, Fira Sans 6.0-9.0 pt print hierarchy (8 pt Regular axis
    labels, 8 pt Bold subplot titles/panel tags, 7 pt Regular ticks).
  - 16.2 cm full-width canvas for 1:1 inclusion at width=\\textwidth in si.tex.
  - Modified Akima ('makima') curves with raw COMSOL knots overlaid for
    continuous series (log10 space on log plots).
  - Grouped column bars for all discrete categories.
"""
from __future__ import annotations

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

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "oblique-finite-na-summary" / "out"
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
    A70: A80,
    B50: B80,
    B60: B80,
    C60: C80,
    D70: D90,
}

LAMBDA_L_NM = 785.0
GAS_KEYS = ["SF6", "SO2", "CO2", "C2H2", "H2S", "CH4", "C2H4", "NH3", "H2O"]
GAS_LABELS = ["SF₆", "SO₂", "CO₂", "C₂H₂", "H₂S", "CH₄", "C₂H₄", "NH₃", "H₂O"]


def register_fira_fonts() -> None:
    candidates = [
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
    ]
    for root in candidates:
        if not root.exists():
            continue
        for fn in ("FiraSans-Regular.ttf", "FiraSans-Bold.ttf",
                   "FiraSans-Italic.ttf", "FiraSans-BoldItalic.ttf"):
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


def wl_to_shift(wl_nm: np.ndarray) -> np.ndarray:
    return (1.0 / LAMBDA_L_NM - 1.0 / wl_nm) * 1.0e7


def plot_makima(
    ax: plt.Axes,
    x: np.ndarray,
    y: np.ndarray,
    *,
    log_y: bool = False,
    n_dense: int = 420,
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
    zorder: float = 3.0,
) -> None:
    xa = np.asarray(x, float)
    ya = np.asarray(y, float)
    ok = np.isfinite(xa) & np.isfinite(ya)
    if log_y:
        ok &= ya > 0
    xa, ya = xa[ok], ya[ok]
    if xa.size == 0:
        return
    order = np.argsort(xa)
    xu, idx = np.unique(np.round(xa[order], 6), return_index=True)
    yu = ya[order][idx]
    resolved_mfc = LIGHTER_FILL.get(color, color) if mfc is None else mfc
    m_alpha = alpha if marker_alpha is None else marker_alpha
    if xu.size >= 3:
        xd = np.linspace(xu[0], xu[-1], n_dense)
        if log_y:
            yd = np.power(10.0, Akima1DInterpolator(xu, np.log10(yu), method="makima")(xd))
        else:
            yd = Akima1DInterpolator(xu, yu, method="makima")(xd)
        ax.plot(xd, yd, color=color, ls=ls, lw=lw, alpha=alpha, zorder=zorder)
    else:
        ax.plot(xu, yu, color=color, ls=ls, lw=lw, alpha=alpha, zorder=zorder)
    ax.plot(xu, yu, marker=marker, markersize=ms, ls="none", color=color,
            markeredgecolor=color, markerfacecolor=resolved_mfc, markeredgewidth=mew,
            alpha=m_alpha, zorder=zorder + 0.2)
    if label is not None:
        ax.plot([], [], color=color, ls=ls, lw=lw, marker=marker, markersize=ms,
                markeredgecolor=color, markerfacecolor=resolved_mfc, markeredgewidth=mew,
                alpha=alpha, label=label)


def fmt_int(x: float) -> str:
    return f"{x:,.0f}".replace(",", "{,}")


def build_figure(summary: dict) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(16.2 / 2.54, 16.6 / 2.54))
    fig.subplots_adjust(left=0.092, right=0.980, top=0.955, bottom=0.060, hspace=0.42, wspace=0.25)

    p2a_s = summary["p2a"]["series"]
    p2b = summary["p2b"]["brackets"]
    p2c_u = summary["p2c"]["unpol"]
    p2d = summary["p2d"]

    # ---- Panel a: Unpolarized Polar Roll-Off (0-15 deg) ----
    ax = axes[0, 0]
    roll_defs = [
        ("F1_785",  A40, "-",  "o", r"F1 (1|3⁻) $\lambda_L$ (0.14°)"),
        ("F4_785",  D70, "-",  "o", r"F4 (1|3⁺) $\lambda_L$ (1.32°)"),
        ("F2b_785", C60, "-",  "o", r"F2b (2|3) $\lambda_L$ (5.31°)"),
        ("F2_785",  B50, "-",  "o", r"F2 (2|3) $\lambda_L$ (4.21°)"),
        ("F2_1101", B50, "--", "s", r"F2 (2|3) H₂O (1.52°)"),
    ]
    for key, col, ls, mk, lbl in roll_defs:
        d = p2a_s[key]
        th = np.asarray(d["thetas"], float)
        yu = np.asarray(d["curves"]["full_unpol"], float)
        plot_makima(ax, th, yu, log_y=True, color=col, ls=ls, lw=1.0, marker=mk, ms=2.5, mew=0.85, label=lbl)
    ax.set_yscale("log")
    ax.set_xlim(0.0, 15.2)
    ax.set_xticks([0, 2.5, 5, 7.5, 10, 12.5, 15])
    ax.set_ylim(10, 2.8e4)
    ax.set_xlabel("Polar Angle θ (°)")
    ax.set_ylabel(r"Unpol. $\mathrm{EE}_V$ (unit-cell)")
    ax.set_title("(a)  Unpolarized Polar Roll-Off (θ₅₀% in Legend)", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.legend(loc="upper right", fontsize=6.0, ncol=1, handlelength=1.8, labelspacing=0.25)

    # ---- Panel b: Oblique Γ–M Dispersion Brackets — F2b (2|3 broad) ----
    ax = axes[0, 1]
    brk_defs = [
        ("p2b_F2b_laser_th2_ph0_S",  A40, "-",  "o", "2° TE (S)"),
        ("p2b_F2b_laser_th2_ph0_P",  A40, "--", "s", "2° TM (P)"),
        ("p2b_F2b_laser_th5_ph0_S",  C60, "-",  "o", "5° TE (S)"),
        ("p2b_F2b_laser_th5_ph0_P",  C60, "--", "s", "5° TM (P)"),
        ("p2b_F2b_laser_th10_ph0_S", D70, "-",  "o", "10° TE (S)"),
        ("p2b_F2b_laser_th10_ph0_P", D70, "--", "s", "10° TM (P)"),
    ]
    for key, col, ls, mk, lbl in brk_defs:
        d = p2b[key]
        plot_makima(ax, np.asarray(d["wl_nm"], float), np.asarray(d["EE_V_mono"], float),
                    log_y=True, color=col, ls=ls, lw=1.0, marker=mk, ms=2.5, mew=0.85, label=lbl)
    ax.axvline(785.0, color=B50, ls=":", lw=0.75, label=r"$\lambda_L$ = 785 nm")
    ax.set_yscale("log")
    ax.set_xlim(763, 838)
    ax.set_ylim(18, 4200)
    ax.set_xlabel("Wavelength λ (nm)")
    ax.set_ylabel(r"Monochromatic $\mathrm{EE}_V$ (unit-cell)")
    ax.set_title("(b)  F2b (2|3) Dispersion Brackets (Γ–M)", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.legend(loc="lower right", fontsize=6.0, ncol=2, columnspacing=0.8, handlelength=1.5)

    # ---- Panel c: Unpolarized Full Stokes Spectra (0° vs 5° Γ–M) ----
    ax = axes[1, 0]
    stk_defs = [
        ("F1_th0_ph0",  A40, "-",  "o", "F1 (1|3⁻), 0°"),
        ("F1_th5_ph0",  A40, "--", "s", "F1 (1|3⁻), 5° Γ–M"),
        ("F2b_th0_ph0", C60, "-",  "o", "F2b (2|3), 0°"),
        ("F2b_th5_ph0", C60, "--", "s", "F2b (2|3), 5° Γ–M"),
    ]
    for key, col, ls, mk, lbl in stk_defs:
        d = p2c_u[key]
        nu = wl_to_shift(np.asarray(d["wl_nm"], float))
        plot_makima(ax, nu, np.asarray(d["EE_V"], float),
                    log_y=True, color=col, ls=ls, lw=1.0, marker=mk, ms=2.2, mew=0.80,
                    alpha=1.0, marker_alpha=1.0, label=lbl)
    ax.set_yscale("log")
    ax.set_xlim(0, 4200)
    ax.set_ylim(8, 1.3e4)
    ax.set_xlabel(r"Raman Shift $\Delta\tilde{\nu}$ (cm$^{-1}$)")
    ax.set_ylabel(r"Unpol. $\mathrm{EE}_V(\Delta\tilde{\nu})$ (unit-cell)")
    ax.set_title("(c)  Full Stokes Spectra: Normal vs. 5° Tilt", loc="left", pad=4)
    ax.grid(True, which="major")
    ax.legend(loc="upper center", fontsize=6.0, ncol=2, columnspacing=1.0, handlelength=1.7)

    # ---- Panel d: Broadband Volumetric EE_V^broad vs Tilt ----
    ax = axes[1, 1]
    angs = [0, 2, 5, 10]
    xd = np.arange(len(angs))
    bw = 0.25
    for i, (gtag, col, lbl) in enumerate([
        ("F1",  A40, "F1 (1|3⁻)"),
        ("F4",  D70, "F4 (1|3⁺)"),
        ("F2b", C60, "F2b (2|3 broad)"),
    ]):
        vals = [p2c_u[f"{gtag}_th{th}_ph0"]["metrics"]["EE_V_broad"] for th in angs]
        bars = ax.bar(xd + (i - 1) * bw, vals, width=bw, color=col, edgecolor="none", linewidth=0.0, label=lbl, zorder=3)
        for bar in bars:
            hv = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, hv + 13, f"{hv:.0f}",
                    ha="center", va="bottom", fontsize=6.0, color=G30)
    ax.set_xticks(xd)
    ax.set_xticklabels([f"{th}°" for th in angs])
    ax.set_ylim(0, 790)
    ax.set_xlabel("Polar Angle θ (Γ–M)")
    ax.set_ylabel(r"Broadband $\mathrm{EE}_V^{\mathrm{broad}}$ (unpol.)")
    ax.set_title("(d)  Broadband EE Across Tilt", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.legend(loc="upper right", fontsize=6.0, ncol=1, handlelength=1.4)

    # ---- Panel e: 9-Gas F2b / F1 Ratio ----
    ax = axes[2, 0]
    xg = np.arange(len(GAS_KEYS))
    bwg = 0.26
    for i, (th, col, lbl) in enumerate([(0, B50, "0°"), (5, C60, "5° Γ–M"), (10, D70, "10° Γ–M")]):
        ratios = [
            p2c_u[f"F2b_th{th}_ph0"]["metrics"][f"EE_V_{gk}"]
            / max(1e-12, p2c_u[f"F1_th{th}_ph0"]["metrics"][f"EE_V_{gk}"])
            for gk in GAS_KEYS
        ]
        ax.bar(xg + (i - 1) * bwg, ratios, width=bwg, color=col, edgecolor="none", linewidth=0.0, label=lbl, zorder=3)
    ax.axhline(1.0, color=G30, ls="--", lw=0.6, zorder=4)
    ax.set_xticks(xg)
    ax.set_xticklabels(GAS_LABELS, fontsize=6.4)
    ax.set_ylim(0, 51)
    ax.set_xlabel("Reference Gas Analyte")
    ax.set_ylabel(r"Ratio $\mathrm{EE}_V^{\mathrm{gas}}$(F2b / F1)")
    ax.set_title("(e)  Nine-Gas Enhancement Ratio (F2b / F1)", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.legend(loc="upper right", fontsize=6.0, ncol=1, handlelength=1.4)

    # ---- Panel f: Decoupled P-2d NA-Cone Channel Retention (0°×NA vs NA×NA) ----
    ax = axes[2, 1]
    na_sel = [("NA_0.05", "0.05"), ("NA_0.10", "0.10"), ("NA_0.25", "0.25")]
    xf = np.arange(len(na_sel))
    bar_specs = [
        ("F1",  "collimated_0xNA", A40, 1.0, "F1 0°×NA"),
        ("F1",  "NAxNA_full",      A70, 1.0, "F1 NA×NA"),
        ("F4",  "collimated_0xNA", D70, 1.0, "F4 0°×NA"),
        ("F4",  "NAxNA_full",      D80, 1.0, "F4 NA×NA"),
        ("F2b", "collimated_0xNA", C60, 1.0, "F2b 0°×NA"),
        ("F2b", "NAxNA_full",      C80, 1.0, "F2b NA×NA"),
    ]
    bwf = 0.82 / len(bar_specs)
    for j, (gtag, ck, col, alp, lbl) in enumerate(bar_specs):
        vals = [p2d[gtag]["na_cones"][nk][ck]["retention_pct"] for nk, _ in na_sel]
        bars = ax.bar(xf + (j - (len(bar_specs) - 1) / 2.0) * bwf, vals,
                      width=bwf, color=col, edgecolor="none", linewidth=0.0, alpha=alp, label=lbl, zorder=3)
        for bar in bars:
            hv = bar.get_height()
            if hv >= 10.0:
                ax.text(bar.get_x() + bar.get_width() / 2.0, hv + 1.8, f"{hv:.0f}",
                        ha="center", va="bottom", fontsize=6.0, color=G30)
    ax.set_xticks(xf)
    ax.set_xticklabels([nl for _, nl in na_sel])
    ax.set_ylim(0, 130)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Objective Numerical Aperture (NA)")
    ax.set_ylabel("Retention vs. 0°×0° (%)")
    ax.set_title("(f)  Decoupled NA-Cone Retention (785 nm)", loc="left", pad=4)
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.01), fontsize=6.0, ncol=3,
              columnspacing=0.65, handlelength=1.0, handletextpad=0.32)

    out_pdf = OUT_DIR / "oblique-finite-na-audit.pdf"
    out_png = OUT_DIR / "oblique-finite-na-audit.png"
    fig.savefig(out_pdf, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(
            fig, OUT_DIR, "oblique-finite-na-audit",
            dpi=300, bbox_inches="tight", pad_inches=0.04,
        )
        print(f"[FIG] Saved dark {d_pdf} and {d_png}")
    plt.close(fig)
    print(f"[FIG] Saved {out_pdf} and {out_png}")


def write_angular_na_table(summary: dict) -> None:
    p2a_s = summary["p2a"]["series"]
    p2d = summary["p2d"]
    row_defs = [
        ("F1_785",  "F1",  r"$\text{F1}$ ($\text{1|3}^-$, $785\,\text{nm}$)"),
        ("F4_785",  "F4",  r"$\text{F4}$ ($\text{1|3}^+$, $785\,\text{nm}$)"),
        ("F2b_785", "F2b", r"$\text{F2b}$ ($\text{2|3}$ broad, $785\,\text{nm}$)"),
        ("F2_785",  None,  r"$\text{F2}$ ($\text{2|3}$, $785\,\text{nm}$)"),
        ("F2_1101", None,  r"$\text{F2}$ ($\text{2|3}$, $\ce{H2O}$ $1101.1\,\text{nm}$)"),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/oblique-finite-na-audit/src/generate_oblique_finite_na_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{2.8pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Benchmark Case} & \thdr{\tstack{$\mathrm{EE}_V$}{(0\textdegree)}} & \thdr{\tstack{$\theta_{50\%}$}{($\mathrm{NA}_{50\%}$)}} & \thdr{\tstack{Ret.\ (\%)}{2\textdegree / 5\textdegree / 10\textdegree}} & \thdr{\tstack{Diag.\ Cone (\%)}{$0.05 / 0.10 / 0.25$}} & \thdr{\tstack{0\textdegree $\times$ $\mathrm{NA}$ (\%)$^\dagger$}{$0.05 / 0.10 / 0.25$}} & \thdr{\tstack{$\mathrm{NA} \times \mathrm{NA}$ (\%)$^\dagger$}{$0.05 / 0.10 / 0.25$}} \\",
        r"\midrule",
    ]
    for sk, dg, label in row_defs:
        d = p2a_s[sk]
        ee0 = fmt_int(d["ref0_EE_V"])
        th50 = f"\\tstack{{${d['theta_50_unpol_deg']:.2f}^\\circ$}}{{\\astTableSub{{${d['NA_50_unpol']:.4f}$}}}}"
        ra = d["retention_at_angle_pct"]
        ret_str = f"${ra['2deg']:.1f} / {ra['5deg']:.1f} / {ra['10deg']:.1f}$"
        dc = d["na_cone_diag_retro"]
        diag_str = f"${dc['NA_0.05']['retention_pct']:.1f} / {dc['NA_0.10']['retention_pct']:.1f} / {dc['NA_0.25']['retention_pct']:.1f}$"
        if dg is not None:
            nd = p2d[dg]["na_cones"]
            c0_str = f"${nd['NA_0.05']['collimated_0xNA']['retention_pct']:.1f} / {nd['NA_0.10']['collimated_0xNA']['retention_pct']:.1f} / {nd['NA_0.25']['collimated_0xNA']['retention_pct']:.1f}$"
            cn_str = f"${nd['NA_0.05']['NAxNA_full']['retention_pct']:.1f} / {nd['NA_0.10']['NAxNA_full']['retention_pct']:.1f} / {nd['NA_0.25']['NAxNA_full']['retention_pct']:.1f}$"
        else:
            c0_str, cn_str = "---", "---"
        lines.append(f"{label} & ${ee0}$ & {th50} & {ret_str} & {diag_str} & {c0_str} & {cn_str} \\\\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "oblique-angular-and-na-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def write_stokes_table(summary: dict) -> None:
    u = summary["p2c"]["unpol"]
    groups = [
        ("F1",  r"$\text{F1}$ ($\text{1|3}^-$)",       [("0", "0", r"$0^\circ$ (ref.)"), ("2", "0", r"$2^\circ$ $\Gamma$--$M$"), ("5", "0", r"$5^\circ$ $\Gamma$--$M$"), ("5", "30", r"$5^\circ$ $\Gamma$--$K$"), ("10", "0", r"$10^\circ$ $\Gamma$--$M$")]),
        ("F2b", r"$\text{F2b}$ ($\text{2|3}$ broad)",  [("0", "0", r"$0^\circ$ (ref.)"), ("2", "0", r"$2^\circ$ $\Gamma$--$M$"), ("5", "0", r"$5^\circ$ $\Gamma$--$M$"), ("5", "30", r"$5^\circ$ $\Gamma$--$K$"), ("10", "0", r"$10^\circ$ $\Gamma$--$M$")]),
        ("F4",  r"$\text{F4}$ ($\text{1|3}^+$)",       [("0", "0", r"$0^\circ$ (ref.)"), ("2", "0", r"$2^\circ$ $\Gamma$--$M$"), ("5", "0", r"$5^\circ$ $\Gamma$--$M$"), ("10", "0", r"$10^\circ$ $\Gamma$--$M$")]),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/oblique-finite-na-audit/src/generate_oblique_finite_na_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{llCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Optimum} & \thdr{Incidence ($\theta, \phi$)} & \thdr{$\mathrm{EE}_V^{\text{broad}}$} & \thdr{\tstack{$\mathrm{EE}_S^{\text{broad}}$}{($\times 10^3$)}} & \thdr{$\ce{SF6}$} & \thdr{$\ce{CO2}$} & \thdr{$\ce{C2H2}$} & \thdr{$\ce{CH4}$} & \thdr{$\ce{H2O}$} \\",
        r"\midrule",
    ]
    for gi, (gtag, gtex, rows) in enumerate(groups):
        if gi > 0:
            lines.append(r"\midrule")
        base_v = u[f"{gtag}_th0_ph0"]["metrics"]["EE_V_broad"]
        for ri, (th, ph, inc_tex) in enumerate(rows):
            m = u[f"{gtag}_th{th}_ph{ph}"]["metrics"]
            ret = m["EE_V_broad"] / base_v * 100.0
            v_cell = f"${m['EE_V_broad']:.1f}$ (ref.)" if th == "0" else f"${m['EE_V_broad']:.1f}$ (${ret:.1f}\\%$)"
            s_cell = f"${m['EE_S_broad'] / 1000.0:.1f}$"
            g_cells = [f"${fmt_int(m['EE_V_' + gk])}$" for gk in ("SF6", "CO2", "C2H2", "CH4", "H2O")]
            lbl = gtex if ri == 0 else ""
            lines.append(f"{lbl} & {inc_tex} & {v_cell} & {s_cell} & " + " & ".join(g_cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "oblique-stokes-and-broadband-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    import sys
    tables_only = "--tables-only" in sys.argv
    configure_style()
    summary = json.loads((RAW_D4 / "d4b_p2_analytics_summary.json").read_text(encoding="utf-8"))
    if not tables_only:
        build_figure(summary)
    write_angular_na_table(summary)
    write_stokes_table(summary)
    print("[DONE] generate_oblique_finite_na_audit.py completed.")


if __name__ == "__main__":
    main()
