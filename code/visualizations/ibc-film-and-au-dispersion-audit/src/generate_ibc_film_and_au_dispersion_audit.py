#!/usr/bin/env python3
"""Generate publication-grade Stage D3b SI figure and booktabs LaTeX table fragments:
  - Deliverables/Visualizations/ibc-film-and-au-dispersion-audit/out/
      ibc-film-and-au-dispersion-audit.{pdf,png}  (16.2 x 16.6 cm, 3x2 composite)
  - Deliverables/Tables/ibc-film-and-au-dispersion-summary/out/
      ibc-slab-ladder-summary.tex
      au-dispersion-summary.tex

Reads strictly from canonical Stage D3b raw CSV/JSON archives:
  - Database/Raw/Simulation/d3b-ibc-dispersion/
  - Database/Params/OpticalConstants/

Follows STYLE.md (OKHSL palette, Fira Sans 6.0-9.0 pt print hierarchy, 0.5 pt
axes/gridlines, 16.2 cm full-width canvas, makima curves with raw knots for
continuous series, grouped column bars for discrete categories).
"""
from __future__ import annotations

import csv
import json
import math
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
RAW_DIR = REPO_ROOT / "Database" / "Raw" / "Simulation" / "d3b-ibc-dispersion"
NK_DIR = REPO_ROOT / "Database" / "Params" / "OpticalConstants"

OUT_DIR = THIS_DIR.parent / "out"
TBL_DIR = REPO_ROOT / "Deliverables" / "Tables" / "ibc-film-and-au-dispersion-summary" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TBL_DIR.mkdir(parents=True, exist_ok=True)

# OKHSL Canonical Palette (STYLE.md §1)
A40 = "#241ec3"  # Blue
A80 = "#a7bbf9"
B50 = "#7f00e0"  # Purple
B80 = "#c8aef9"
C60 = "#27928d"  # Teal
C80 = "#6bd1cb"
D70 = "#c9942c"  # Gold
D90 = "#fcd99f"
G30 = "#2e2e2e"  # Dark Gray (half-space reference)
G60 = "#808080"  # Mid Gray (parity guide)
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
SLAB_ORDER = ["ibc_v2", "film_100nm", "film_200nm", "film_300nm", "film_1000nm"]
SLAB_LABELS = {
    "ibc_v2": "IBC (imp1)",
    "film_100nm": "100 nm Au",
    "film_200nm": "200 nm Au",
    "film_300nm": "300 nm Au",
    "film_1000nm": "1000 nm Au",
}
SLAB_COLORS = {
    "ibc_v2": A40,
    "film_100nm": C60,
    "film_200nm": B50,
    "film_300nm": D70,
    "film_1000nm": G30,
}
SLAB_LS = {
    "film_100nm": "-",
    "film_200nm": "--",
    "film_300nm": "-.",
    "film_1000nm": ":",
    "ibc_v2": "-",
}
SLAB_MARKERS = {
    "ibc_v2": "o",
    "film_100nm": "^",
    "film_200nm": "s",
    "film_300nm": "D",
    "film_1000nm": "x",
}

AU_ORDER = ["McPeak2015", "Olmon2012_TS", "Olmon2012_EV", "JohnsonChristy1972"]
AU_LABELS = {
    "McPeak2015": "McPeak (2015)",
    "Olmon2012_TS": "Olmon (2012) TS",
    "Olmon2012_EV": "Olmon (2012) EV",
    "JohnsonChristy1972": "Johnson & Christy (1972)",
}
AU_TEX_LABELS = {
    "McPeak2015": r"McPeak (2015)$^\dagger$",
    "Olmon2012_TS": r"Olmon (2012) TS",
    "Olmon2012_EV": r"Olmon (2012) EV",
    "JohnsonChristy1972": r"Johnson \& Christy (1972)",
}
AU_FILES = {
    "McPeak2015": "Au_McPeak2015.csv",
    "Olmon2012_TS": "Au_Olmon2012_TS.csv",
    "Olmon2012_EV": "Au_Olmon2012_EV.csv",
    "JohnsonChristy1972": "Au_JohnsonChristy1972.csv",
}
AU_COLORS = {
    "McPeak2015": A40,
    "Olmon2012_TS": B50,
    "Olmon2012_EV": C60,
    "JohnsonChristy1972": D70,
}
AU_LS = {
    "McPeak2015": "-",
    "Olmon2012_TS": "-.",
    "Olmon2012_EV": "--",
    "JohnsonChristy1972": ":",
}
AU_MARKERS = {
    "McPeak2015": "o",
    "Olmon2012_TS": "s",
    "Olmon2012_EV": "^",
    "JohnsonChristy1972": "D",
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
        "legend.fontsize": 6.2,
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
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fval(row: dict[str, str], key: str) -> float:
    try:
        return float(row.get(key, "nan"))
    except (TypeError, ValueError):
        return float("nan")


def wl_to_shift(wl_nm: np.ndarray) -> np.ndarray:
    return (1.0 / LAMBDA_L_NM - 1.0 / wl_nm) * 1.0e7


def dedup_rows_by_wl(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: dict[int, dict[str, str]] = {}
    for r in rows:
        k = int(round(fval(r, "lambda_nm") * 1000))
        if k not in seen:
            seen[k] = r
    return [seen[k] for k in sorted(seen.keys())]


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
    ms: float = 2.5,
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
    c5a = load_csv(RAW_DIR / "c5a_brackets.csv")
    c5b = load_csv(RAW_DIR / "c5b_r11_ranking.csv")
    c5c = load_csv(RAW_DIR / "c5c_adaptive_spectra.csv")
    c4a_brk = load_csv(RAW_DIR / "c4a_brackets.csv")
    c4a_spc = load_csv(RAW_DIR / "c4a_adaptive_spectra.csv")
    c4_slab = load_csv(RAW_DIR / "c4a_slab_thickness_ladder.csv")

    c4a_200 = [r for r in c4a_brk if abs(fval(r, "h_film_nm") - 200.0) < 1]
    c4a_100 = [r for r in c4a_brk if abs(fval(r, "h_film_nm") - 100.0) < 1]
    c4a_300 = [r for r in c4_slab if r["filmMode"] == "film_ibc" and abs(fval(r, "h_film_nm") - 300.0) < 1]
    c4a_1000 = [r for r in c4_slab if r["filmMode"] == "film_ibc" and abs(fval(r, "h_film_nm") - 1000.0) < 1]
    ibc_b = [r for r in c5a if r["auDataset"] == "McPeak2015"]

    # Exact 16.2 cm x 16.6 cm (fits one A4 page cleanly with shaded caption at width=\textwidth)
    fig, axes = plt.subplots(3, 2, figsize=(16.2 / 2.54, 16.6 / 2.54), constrained_layout=True)
    fig.get_layout_engine().set(w_pad=0.06, h_pad=0.08, hspace=0.06, wspace=0.05)

    # ---- Panel (a): C-4a F1 (1|3-) Pure Au Slab Ladder Bracket (makima) ----
    ax = axes[0, 0]
    slab_specs_a = [
        ("film_100nm",  3.0, [r for r in c4a_100 if r["geomTag"] == "F1"]),
        ("film_200nm",  3.5, [r for r in c4a_200 if r["substage"].startswith("brk_F1_laser")]),
        ("film_300nm",  4.0, [r for r in c4a_300 if r["geomTag"] == "F1"]),
        ("film_1000nm", 4.5, [r for r in c4a_1000 if r["geomTag"] == "F1"]),
        ("ibc_v2",      5.0, [r for r in ibc_b if r["substage"].startswith("brk_F1_laser")]),
    ]
    for sk, z_ord, pool in slab_specs_a:
        sr = dedup_rows_by_wl(pool)
        ms_val = {"ibc_v2": 2.7, "film_200nm": 2.8, "film_100nm": 3.3, "film_300nm": 3.8, "film_1000nm": 3.6}[sk]
        plot_makima(
            ax,
            [fval(r, "lambda_nm") for r in sr],
            [fval(r, "EE_V") for r in sr],
            color=SLAB_COLORS[sk],
            ls=SLAB_LS[sk],
            lw=1.15 if sk == "film_100nm" else (1.05 if sk in ("ibc_v2", "film_200nm") else 0.95),
            marker=SLAB_MARKERS[sk],
            ms=ms_val,
            mfc=(W if sk in ("film_100nm", "film_300nm") else None),
            mew=0.90 if sk == "film_1000nm" else 0.85,
            marker_alpha=(1.0 if sk == "ibc_v2" else 0.65),
            label=SLAB_LABELS[sk],
            zorder=z_ord,
        )
    ax.axvline(785.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.set_title("(a)  F1 (1|3⁻) Pure Au Slab Ladder", loc="left")
    ax.set_xlabel("Wavelength λ (nm)")
    ax.set_ylabel(r"$\mathrm{EE}_V$")
    ax.set_xlim(781.6, 792.9)
    ax.set_ylim(-120, 6250)
    ax.grid(True)
    ax.legend(loc="upper right", fontsize=6.1, ncol=1)

    # ---- Panel (b): C-4a Relative Deviation vs. 1000 nm Pure Au Limit (Bars) ----
    ax = axes[0, 1]
    l_tbl = summary["c4_slab_thickness_ladder"]["benchmarks"]
    b_keys = ["F1_785", "F2_785", "F2_1101", "F3_785", "F4_785", "F5_785"]
    b_lbls = [l_tbl[k]["label"] for k in b_keys]
    xb = np.arange(len(b_keys))
    cmp_keys = ["ibc_v2", "film_100nm", "film_200nm", "film_300nm"]
    wb = 0.19
    for i, sk in enumerate(cmp_keys):
        diffs = [max(abs(l_tbl[k]["values"][sk]["rel_EE_V_vs_1000nm_pct"]), 5e-4) for k in b_keys]
        ax.bar(xb + (i - 1.5) * wb, diffs, width=wb, color=SLAB_COLORS[sk], label=SLAB_LABELS[sk])
    ax.axhline(1.0, color=G60, ls="--", lw=0.65, zorder=0)
    ax.text(len(b_keys) - 0.50, 1.25, "1%", fontsize=6.2, color=G60, ha="right", va="bottom")
    ax.set_title("(b)  Deviation vs. 1000 nm Pure Au Limit", loc="left")
    ax.set_xticks(xb)
    ax.set_xticklabels(b_lbls, rotation=22, ha="right")
    ax.set_ylabel(r"$|\Delta\mathrm{EE}_V|$ vs. 1000 nm Au (%)")
    ax.set_yscale("log")
    ax.set_ylim(8e-4, 1.2e3)
    ax.grid(True, axis="y")
    ax.legend(loc="upper center", ncol=2, fontsize=6.0)

    # ---- Panel (c): C-4a Adaptive Stokes Spectra (log10-makima) ----
    ax = axes[1, 0]
    spec_cols = {"F1": A40, "F2": B50, "F4": C60}
    spec_lbls = {"F1": "1|3⁻ (F1)", "F2": "2|3 (F2)", "F4": "1|3⁺ (F4)"}
    for gt in ["F1", "F2", "F4"]:
        si = dedup_rows_by_wl([r for r in c5c if r["auDataset"] == "McPeak2015" and r["geomTag"] == gt])
        sf = dedup_rows_by_wl([r for r in c4a_spc if r["geomTag"] == gt])
        plot_makima(ax, wl_to_shift(np.array([fval(r, "lambda_nm") for r in si])),
                    [fval(r, "EE_V") for r in si], log_y=True, n_dense=500,
                    color=spec_cols[gt], ls="-", lw=1.0, marker="o", ms=2.2,
                    mew=0.85, alpha=1.0, marker_alpha=0.30,
                    label=f"{spec_lbls[gt]} IBC", zorder=3)
        plot_makima(ax, wl_to_shift(np.array([fval(r, "lambda_nm") for r in sf])),
                    [fval(r, "EE_V") for r in sf], log_y=True, n_dense=500,
                    color=spec_cols[gt], ls="--", lw=0.90, marker="s", ms=2.1,
                    mfc=W, mew=0.85, alpha=1.0, marker_alpha=0.30,
                    label=f"{spec_lbls[gt]} 200 nm", zorder=4)
    ax.set_title("(c)  Adaptive Stokes Spectra (IBC vs. 200 nm Au)", loc="left")
    ax.set_xlabel("Raman Shift Δν̃ (cm⁻¹)")
    ax.set_ylabel(r"Spectral $\mathrm{EE}_V(\Delta\tilde{\nu})$")
    ax.set_xlim(0, 4200)
    ax.set_yscale("log")
    ax.grid(True)
    ax.legend(ncol=2, fontsize=6.0, loc="lower left")

    # ---- Panel (d): C-5 Au Dielectric Loss ε₂ = 2nk (makima) ----
    ax = axes[1, 1]
    for dk in AU_ORDER:
        nk_rows = load_csv(NK_DIR / AU_FILES[dk])
        ws = np.array([fval(r, "wl_um") for r in nk_rows])
        ns = np.array([fval(r, "n") for r in nk_rows])
        ks = np.array([fval(r, "k") for r in nk_rows])
        mk = (ws >= 0.72) & (ws <= 1.25)
        is_jc = (dk == "JohnsonChristy1972")
        plot_makima(ax, ws[mk] * 1000.0, 2.0 * ns[mk] * ks[mk], n_dense=400,
                    color=AU_COLORS[dk], ls=AU_LS[dk], lw=1.10,
                    marker=AU_MARKERS[dk], ms=3.2 if is_jc else 2.2,
                    mew=0.85 if is_jc else 0.75,
                    alpha=1.0, marker_alpha=1.0 if is_jc else 0.50,
                    show_markers=True,
                    label=AU_LABELS[dk])
    ax.axvline(785.0, color=G60, ls=":", lw=0.6, zorder=1)
    ax.set_title("(d)  Au Dielectric Loss ε₂ = 2nk", loc="left")
    ax.set_xlabel("Wavelength λ (nm)")
    ax.set_ylabel("Dielectric Loss ε₂")
    ax.set_xlim(750, 1200)
    ax.grid(True)
    ax.legend(loc="upper left", fontsize=6.1)

    # ---- Panel (e): C-5 R11 Ranking at 785 nm (Bars) ----
    ax = axes[2, 0]
    ref_r = sorted([r for r in c5b if r["auDataset"] == "McPeak2015"], key=lambda r: -fval(r, "EE_V"))
    basins = [r["geomTag"] for r in ref_r]
    xr = np.arange(len(basins))
    wr = 0.20
    for i, dk in enumerate(AU_ORDER):
        sub_map = {r["geomTag"]: fval(r, "EE_V") for r in c5b if r["auDataset"] == dk}
        rho = summary["c5_r11_ranking"][dk]["spearman_EE_V"]
        lbl = AU_LABELS[dk] + (f" (ρ={rho:.2f})" if dk != "McPeak2015" else " [base]")
        ax.bar(xr + (i - 1.5) * wr, [sub_map[b] for b in basins], width=wr, color=AU_COLORS[dk], label=lbl)
    ax.set_title("(e)  R11 at 785 nm Across Au (n, k) Datasets", loc="left")
    ax.set_xticks(xr)
    ax.set_xticklabels([b.replace("-", "⁻").replace("+", "⁺") for b in basins], rotation=32, ha="right")
    ax.set_ylabel(r"Laser-Line $\mathrm{EE}_V^L$")
    ax.set_yscale("log")
    ax.set_ylim(130, 3.0e4)
    ax.grid(True, axis="y")
    ax.legend(fontsize=6.0, loc="upper right", ncol=1)

    # ---- Panel (f): C-5 Flagship Ratio 2|3 (F2) / 1|3- (F1) (Bars) ----
    ax = axes[2, 1]
    metrics = [
        ("EE_V_broad", "Broad"),
        ("EE_V_SF6",   "SF₆"),
        ("EE_V_CO2",   "CO₂"),
        ("EE_V_H2S",   "H₂S"),
        ("EE_V_CH4",   "CH₄"),
        ("EE_V_H2O",   "H₂O"),
    ]
    xm = np.arange(len(metrics))
    wm = 0.19
    for i, dk in enumerate(AU_ORDER):
        ratios = [
            summary["c5_stokes_integrals"]["F2"][dk][mk] / summary["c5_stokes_integrals"]["F1"][dk][mk]
            for mk, _ in metrics
        ]
        ax.bar(xm + (i - 1.5) * wm, ratios, width=wm, color=AU_COLORS[dk], label=AU_LABELS[dk])
    ax.axhline(1.0, color=G60, ls="--", lw=0.65, zorder=0)
    ax.set_title("(f)  Flagship Ratio: 2|3 (F2) / 1|3⁻ (F1)", loc="left")
    ax.set_xticks(xm)
    ax.set_xticklabels([ml for _, ml in metrics])
    ax.set_ylabel(r"$\mathrm{EE}_V$ Ratio (F2 / F1)")
    ax.set_yscale("log")
    ax.set_ylim(0.10, 150.0)
    ax.grid(True, axis="y")
    ax.legend(fontsize=6.0, loc="upper right", ncol=2)

    out_pdf = OUT_DIR / "ibc-film-and-au-dispersion-audit.pdf"
    out_png = OUT_DIR / "ibc-film-and-au-dispersion-audit.png"
    fig.savefig(out_pdf, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_png, dpi=300, facecolor="none", edgecolor="none", bbox_inches="tight", pad_inches=0.04)
    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(fig, OUT_DIR, "ibc-film-and-au-dispersion-audit", dpi=300, bbox_inches="tight", pad_inches=0.04)
        print(f"[FIG] Saved dark {d_pdf} and {d_png}")
    plt.close(fig)
    print(f"[FIG] Saved {out_pdf} and {out_png}")


def write_slab_ladder_table(summary: dict) -> None:
    lt = summary["c4_slab_thickness_ladder"]
    b_map = [
        ("F1_785",  r"$\text{F1}$ ($\text{1|3}^-$, $785\,\text{nm}$)"),
        ("F2_785",  r"$\text{F2}$ ($\text{2|3}$, $785\,\text{nm}$)"),
        ("F2_1101", r"$\text{F2}$ ($\text{2|3}$, $\ce{H2O}$ $1101.1\,\text{nm}$)"),
        ("F3_785",  r"$\text{F3}$ ($\text{1|0}$, $785\,\text{nm}$)"),
        ("F4_785",  r"$\text{F4}$ ($\text{1|3}^+$, $785\,\text{nm}$)"),
        ("F5_785",  r"$\text{F5}$ ($\text{2|5}$, $785\,\text{nm}$)"),
    ]
    lines = [
        r"% Auto-generated by Deliverables/Visualizations/ibc-film-and-au-dispersion-audit/src/generate_ibc_film_and_au_dispersion_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{3.0pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Benchmark} & \thdr{\tstack{Planar IBC}{(\texttt{imp1})}} & \thdr{\tstack{$100\,\text{nm}$}{Au}} & \thdr{\tstack{$200\,\text{nm}$}{Au}} & \thdr{\tstack{$300\,\text{nm}$}{Au}} & \thdr{\tstack{$1000\,\text{nm}$}{Au (ref.)}} \\",
        r"\midrule",
    ]
    for bk, label in b_map:
        vv = lt["benchmarks"][bk]["values"]
        def fmt(sk: str, is_ref: bool = False) -> str:
            val = vv[sk]["EE_V"]
            vs = f"${val:,.0f}$".replace(",", "{,}") if val >= 1000 else f"${val:,.1f}$".replace(",", "{,}")
            if is_ref:
                return vs
            pct = vv[sk]["rel_EE_V_vs_1000nm_pct"]
            if sk == "ibc_v2":
                return f"\\tstack{{{vs}}}{{\\astTableSub{{\\textbf{{{pct:+.1f}\\%}}}}}}"
            return f"\\tstack{{{vs}}}{{\\astTableSub{{${pct:+.2f}\\%$}}}}"
        lines.append(f"{label} & {fmt('ibc_v2')} & {fmt('film_100nm')} & {fmt('film_200nm')} & {fmt('film_300nm')} & {fmt('film_1000nm', True)} \\\\")
    # F1 makima peak row
    fp = lt["f1_peak_makima"]
    lines.append(r"\midrule")
    def fmt_pk(sk: str, is_ref: bool = False) -> str:
        wlp, pkv, pct = fp[sk]["wl_peak_nm"], fp[sk]["EE_V_peak"], fp[sk]["rel_peak_vs_1000nm_pct"]
        ps = f"${pkv:,.0f}$".replace(",", "{,}")
        if is_ref:
            return f"\\tstack{{{ps}}}{{\\astTableSub{{${wlp:.2f}\\,\\text{{nm}}$}}}}"
        if sk == "ibc_v2":
            return f"\\tstack{{{ps}}}{{\\astTableSub{{${wlp:.2f}\\,\\text{{nm}}$, \\textbf{{{pct:+.1f}\\%}}}}}}"
        return f"\\tstack{{{ps}}}{{\\astTableSub{{${wlp:.2f}\\,\\text{{nm}}$, ${pct:+.2f}\\%$}}}}"
    lines.append(
        r"$\text{F1}$ \texttt{makima} peak ($\mathrm{EE}_V^{\text{pk}}$)"
        + " & "
        + " & ".join([fmt_pk("ibc_v2"), fmt_pk("film_100nm"), fmt_pk("film_200nm"), fmt_pk("film_300nm"), fmt_pk("film_1000nm", True)])
        + r" \\"
    )
    # max A_imp1 leakage row
    def max_aimp(sk: str) -> str:
        mx = max(abs(lt["benchmarks"][bk]["values"][sk]["A_imp1"]) for bk, _ in b_map)
        exp = int(math.floor(math.log10(mx)))
        man = mx / (10.0 ** exp)
        return f"${man:.2f}\\times 10^{{{exp}}}$"
    lines.append(
        r"Max bottom leakage ($A_{\texttt{imp1}}$) & --- & "
        + " & ".join([max_aimp("film_100nm"), max_aimp("film_200nm"), max_aimp("film_300nm"), max_aimp("film_1000nm")])
        + r" \\"
    )
    # PEC vs IBC bottom-BC row
    pv = lt["pec_vs_ibc_f1_785"]
    lines.append(
        r"Bottom BC: \texttt{PEC} vs.\ \texttt{IBC} ($\text{F1}$, $785\,\text{nm}$) & --- & --- & "
        f"${pv['200nm']['rel_diff_pct']:+.5f}\\%$ & ${pv['300nm']['rel_diff_pct']:+.5f}\\%$ & ${pv['1000nm']['rel_diff_pct']:+.5f}\\%$ \\\\"
    )
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "ibc-slab-ladder-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def write_au_dispersion_table(summary: dict) -> None:
    def nk_785(dk: str) -> tuple[float, float, float, float, float, float]:
        rows = load_csv(NK_DIR / AU_FILES[dk])
        ws = np.array([fval(r, "wl_um") * 1000.0 for r in rows])
        ns = np.array([fval(r, "n") for r in rows])
        ks = np.array([fval(r, "k") for r in rows])
        n = float(np.interp(785.0, ws, ns))
        k = float(np.interp(785.0, ws, ks))
        e1 = n * n - k * k
        e2 = 2.0 * n * k
        q = abs(e1) / e2
        d = 785.0 / (2.0 * math.pi * k)
        return n, k, e1, e2, q, d

    lines = [
        r"% Auto-generated by Deliverables/Visualizations/ibc-film-and-au-dispersion-audit/src/generate_ibc_film_and_au_dispersion_audit.py",
        r"\begingroup",
        r"\setlength{\tabcolsep}{2.8pt}",
        r"\renewcommand{\arraystretch}{1.12}",
        r"\rowcolors{2}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{lCCCCCCCC}",
        r"\toprule",
        r"\rowcolor{astTableHead}",
        r"\thdr{Au $(n, k)$ Dataset} & \thdr{\tstack{$\varepsilon_1 / \varepsilon_2$}{($Q_{\text{SPP}}$)$^\ddagger$}} & \thdr{\tstack{$\text{F1}$ ($\text{1|3}^-$)}{Peak}} & \thdr{\tstack{$\text{F2}$ ($\text{2|3}$)}{Peak}} & \thdr{\tstack{$\text{F2}$ $\ce{H2O}$}{Peak}} & \thdr{\tstack{$\mathbf{R}_{11}$}{$\rho_S$ ($\#1$)}} & \thdr{\tstack{Broad}{$\text{F2}/\text{F1}$}} & \thdr{\tstack{$\ce{SF6}$}{$\text{F2}/\text{F1}$}} & \thdr{\tstack{$\ce{CO2}$}{$\text{F2}/\text{F1}$}} \\",
        r"\midrule",
    ]
    pk_ref = {
        "F1": summary["c5_brackets"]["brk_F1_laser"]["McPeak2015"]["EE_V_peak_makima"],
        "F2": summary["c5_brackets"]["brk_F2_laser"]["McPeak2015"]["EE_V_peak_makima"],
        "H2O": summary["c5_brackets"]["brk_F2_h2o"]["McPeak2015"]["EE_V_peak_makima"],
    }
    for dk in AU_ORDER:
        _, _, e1, e2, q, _ = nk_785(dk)
        def pk_cell(bkey: str, rkey: str) -> str:
            b = summary["c5_brackets"][bkey][dk]
            wl, pk = b["wl_peak_EE_V_makima"], b["EE_V_peak_makima"]
            ps = f"${pk:,.0f}$".replace(",", "{,}")
            if dk == "McPeak2015":
                return f"\\tstack{{{ps}}}{{\\astTableSub{{${wl:.1f}\\,\\text{{nm}}$}}}}"
            drop = (pk - pk_ref[rkey]) / pk_ref[rkey] * 100.0
            return f"\\tstack{{{ps}}}{{\\astTableSub{{${drop:+.1f}\\%$}}}}"
        rk = summary["c5_r11_ranking"][dk]
        rho_str = "ref." if dk == "McPeak2015" else f"${rk['spearman_EE_V']:+.2f}$"
        top_tex = r"$\text{1|3}^-$" if rk["top1_cmp"] == "1|3-" else r"$\mathbf{2|3}$"
        si = summary["c5_stokes_integrals"]
        rb = si["F2"][dk]["EE_V_broad"] / si["F1"][dk]["EE_V_broad"]
        rs = si["F2"][dk]["EE_V_SF6"] / si["F1"][dk]["EE_V_SF6"]
        rc = si["F2"][dk]["EE_V_CO2"] / si["F1"][dk]["EE_V_CO2"]
        rb_s = f"$\\mathbf{{{rb:.2f}\\times}}$" if rb > 1.0 else f"${rb:.2f}\\times$"
        lines.append(
            f"{AU_TEX_LABELS[dk]} & \\tstack{{${e1:.1f} / {e2:.2f}$}}{{\\astTableSub{{$Q = {q:.1f}$}}}} & "
            f"{pk_cell('brk_F1_laser','F1')} & {pk_cell('brk_F2_laser','F2')} & {pk_cell('brk_F2_h2o','H2O')} & "
            f"\\tstack{{{rho_str}}}{{\\astTableSub{{({top_tex})}}}} & {rb_s} & ${rs:.1f}\\times$ & ${rc:.1f}\\times$ \\\\"
        )
    lines.extend([
        r"\bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ])
    out = TBL_DIR / "au-dispersion-summary.tex"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[TBL] Saved {out}")


def main() -> None:
    import sys
    tables_only = "--tables-only" in sys.argv
    configure_style()
    summary = json.loads((RAW_DIR / "d3b_analytics_summary.json").read_text(encoding="utf-8"))
    if not tables_only:
        build_figure(summary)
    write_slab_ladder_table(summary)
    write_au_dispersion_table(summary)
    print("[DONE] generate_ibc_film_and_au_dispersion_audit.py completed.")


if __name__ == "__main__":
    main()
