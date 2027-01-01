#!/usr/bin/env python3
"""
Generate Publication-Grade Figure S31: sim-repeatability.{pdf,png}
==================================================================
Re-renders the Voronoi area-weighted FEM numerical noise-floor KDE curves
(extracted losslessly from the original IEEE-754 vector polylines in
src/fig_sim_rep.pdf and cached to src/sim-repeatability-curves.json) using
canonical STYLE.md OKHSL metric colors (STYLE.md §2), Fira Sans typography
(§3), and 16.2 cm print geometry (§4.1).

Exports:
    Deliverables/Visualizations/sim-repeatability/out/sim-repeatability.{pdf,png}
    Deliverables/Visualizations/sim-repeatability/out/dark/sim-repeatability.{pdf,png}
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import Polygon, Rectangle
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
SRC_PDF = THIS_DIR / "fig_sim_rep.pdf"
CACHE_JSON = THIS_DIR / "sim-repeatability-curves.json"
PALETTE_PATH = REPO_ROOT / "Codebase" / "ASSTEROID" / "docs" / "palette.json"
OUT_DIR = THIS_DIR.parent / "out"

CM_TO_IN = 1.0 / 2.54
FIG_W_CM = 16.2
FIG_H_CM = 8.2

# Expected Voronoi-weighted means from Table S23 (tab-si-noise-floor)
EXPECTED_MEANS_ABS = {
    "Abs_L":    4.53e-4,
    "EE_V_L":   9.49e-2,
    "EE_S_L":   4.45,
    "EF_max_L": 3.61e3,
}
EXPECTED_MEANS_REL = {
    "Abs_L":    0.00262,
    "EE_S_L":   0.00936,
    "EE_V_L":   0.0326,
    "EF_max_L": 0.1701,
}

# Original PDF drawing colors -> metric keys
ORIG_COLOR_MAP = {
    (0.153, 0.573, 0.553): "Abs_L",     # old teal  -> canonical D60 gold
    (0.788, 0.580, 0.173): "EF_max_L",  # old gold  -> canonical C60 teal
    (0.498, 0.000, 0.878): "EE_S_L",    # old purple -> canonical A60 blue
    (0.141, 0.118, 0.765): "EE_V_L",    # old blue   -> canonical B60 purple
}


def register_fira_fonts() -> None:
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
    raw = json.loads(PALETTE_PATH.read_text(encoding="utf-8"))
    pal: dict[str, str] = {}
    for k, v in raw["anchors"].items():
        pal[k] = v["hex"]
    for k, v in raw["base"].items():
        pal[k] = v["hex"]
    for fam in raw["series"].values():
        for k, v in fam["shades"].items():
            pal[k] = v["hex"]
    return pal


def polyline_points(drawing: dict) -> np.ndarray:
    pts: list[tuple[float, float]] = []
    for item in drawing["items"]:
        if item[0] == "l":
            p0, p1 = item[1], item[2]
            if not pts:
                pts.append((float(p0.x), float(p0.y)))
            pts.append((float(p1.x), float(p1.y)))
        elif item[0] == "c":
            # Cubic bezier endpoint fallback
            p3 = item[4]
            pts.append((float(p3.x), float(p3.y)))
    return np.asarray(pts, dtype=float)


def match_metric_key(rgb: tuple[float, float, float]) -> str | None:
    for ref, key in ORIG_COLOR_MAP.items():
        if all(abs(rgb[i] - ref[i]) < 0.01 for i in range(3)):
            return key
    return None


def extract_and_cache_curves() -> dict:
    """Extract calibrated IEEE-754 curve & mean data from src/fig_sim_rep.pdf."""
    import pymupdf as fitz

    doc = fitz.open(SRC_PDF)
    page = doc[0]
    ds = page.get_drawings()

    # Auto-detect major tick anchors for exact linear/log affine mapping
    bot_ticks_a, bot_ticks_b = [], []
    left_ticks_a, left_ticks_b = [], []
    for d in ds:
        r = d["rect"]
        if len(d["items"]) != 1:
            continue
        if abs(r.y1 - 612.5625) < 1.0 and 7.0 < (r.y1 - r.y0) < 11.0 and abs(r.x1 - r.x0) < 0.05:
            if r.x0 < 600:
                bot_ticks_a.append(float(r.x0))
            else:
                bot_ticks_b.append(float(r.x0))
        if 7.0 < (r.x1 - r.x0) < 11.0 and abs(r.y1 - r.y0) < 0.05:
            if abs(r.x0 - 41.25) < 1.0:
                left_ticks_a.append(float(r.y0))
            elif abs(r.x0 - 675.0) < 1.0:
                left_ticks_b.append(float(r.y0))

    bot_ticks_a.sort()
    bot_ticks_b.sort()
    left_ticks_a.sort(reverse=True)  # descending PDF y = ascending data y
    left_ticks_b.sort(reverse=True)

    assert len(bot_ticks_a) == 6, f"Expected 6 Panel A x-ticks, got {len(bot_ticks_a)}"
    assert len(bot_ticks_b) == 5, f"Expected 5 Panel B x-ticks, got {len(bot_ticks_b)}"
    assert len(left_ticks_a) == 11, f"Expected 11 Panel A y-ticks, got {len(left_ticks_a)}"
    assert len(left_ticks_b) == 10, f"Expected 10 Panel B y-ticks, got {len(left_ticks_b)}"

    # Affine fits: pdf_x = sx * log10(x) + ix ; pdf_y = sy * y + iy
    logx_a = np.array([-6, -4, -2, 0, 2, 4], dtype=float)
    sx_a, ix_a = np.polyfit(logx_a, bot_ticks_a, 1)
    y_a = np.linspace(0.0, 0.5, 11)
    sy_a, iy_a = np.polyfit(y_a, left_ticks_a, 1)

    logx_b = np.array([-4, -3, -2, -1, 0], dtype=float)
    sx_b, ix_b = np.polyfit(logx_b, bot_ticks_b, 1)
    y_b = np.linspace(0.0, 0.9, 10)
    sy_b, iy_b = np.polyfit(y_b, left_ticks_b, 1)

    data: dict = {
        "source": "fig_sim_rep.pdf",
        "panel_a": {"curves": {}, "means": {}},
        "panel_b": {"curves": {}, "means": {}},
    }

    for d in ds:
        if d["color"] is None:
            continue
        key = match_metric_key(tuple(d["color"]))
        if key is None:
            continue
        r = d["rect"]
        panel = "panel_a" if r.x1 < 600 else "panel_b"
        sx, ix, sy, iy = (sx_a, ix_a, sy_a, iy_a) if panel == "panel_a" else (sx_b, ix_b, sy_b, iy_b)

        if d["width"] == 2.0 and len(d["items"]) > 50:
            pts = polyline_points(d)
            x_vals = 10.0 ** ((pts[:, 0] - ix) / sx)
            y_vals = (pts[:, 1] - iy) / sy
            data[panel]["curves"][key] = {
                "x": [float(v) for v in x_vals],
                "y": [float(max(0.0, v)) for v in y_vals],
            }
        elif d["dashes"] and d["dashes"] != "[] 0" and len(d["items"]) == 1:
            mean_val = float(10.0 ** ((r.x0 - ix) / sx))
            data[panel]["means"][key] = mean_val

    doc.close()

    # Strict cross-check against Table S23 (within 1.0% relative tolerance)
    for k, exp in EXPECTED_MEANS_ABS.items():
        got = data["panel_a"]["means"][k]
        rel = abs(got - exp) / exp
        if rel > 0.01:
            raise ValueError(f"Panel A mean mismatch for {k}: got {got:.4e}, expected {exp:.4e} ({rel*100:.2f}%)")
    for k, exp in EXPECTED_MEANS_REL.items():
        got = data["panel_b"]["means"][k]
        rel = abs(got - exp) / exp
        if rel > 0.01:
            raise ValueError(f"Panel B mean mismatch for {k}: got {got:.4e}, expected {exp:.4e} ({rel*100:.2f}%)")

    CACHE_JSON.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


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
            "legend.fontsize": 6.8,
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
            "legend.borderpad": 0.24,
            "legend.handlelength": 1.25,
            "legend.labelspacing": 0.20,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def plot_violin_panel(
    ax: plt.Axes,
    panel_data: dict,
    specs: list[tuple[str, str, str, str, str, str]],
    pal: dict[str, str],
    *,
    panel_key: str,
    ylim: tuple[float, float],
    yticks_major: list[float],
    yticklabels: list[str],
    yticks_minor: list[float],
    label_dy_dex: float,
    ylabel: str,
    title: str,
) -> None:
    """Render upright symmetric log10 violins + candlesticks + Voronoi mean diamonds."""
    x_pos = [0.0, 1.0, 2.0, 3.0]
    violin_hw = 0.36
    box_hw = 0.085

    ax.set_xlim(-0.60, 3.60)
    ax.set_ylim(ylim)

    for xc, (key, label, col_main, col_txt, ann_a, ann_b) in zip(x_pos, specs):
        c = panel_data["curves"][key]
        m = float(panel_data["means"][key])
        ann = ann_a if panel_key == "panel_a" else ann_b

        lx = np.log10(np.asarray(c["x"], dtype=float))
        y = np.asarray(c["y"], dtype=float)

        # Full unclipped Voronoi-weighted CDF quantiles on log10(x)
        cdf = np.concatenate([[0.0], np.cumsum(0.5 * (y[:-1] + y[1:]) * np.diff(lx))])
        cdf /= cdf[-1]
        lq10, lq25, lq50, lq75, lq90 = [float(np.interp(q, cdf, lx)) for q in (0.10, 0.25, 0.50, 0.75, 0.90)]
        l_mean = float(np.log10(m))

        # Trim far zero-tails at 0.5% of peak density (1 endpoint sample kept per side)
        f_norm = y / np.max(y)
        idx = np.where(f_norm >= 0.005)[0]
        i0 = max(0, int(idx[0]) - 1)
        i1 = min(len(lx) - 1, int(idx[-1]) + 1)
        lx_trim = lx[i0 : i1 + 1]
        f_trim = f_norm[i0 : i1 + 1].copy()
        f_trim[0] = 0.0
        f_trim[-1] = 0.0

        # Symmetric violin PDF polygon (Patch -> dark_theme lifts saturated colors via "trace")
        xv = np.concatenate([xc - violin_hw * f_trim, (xc + violin_hw * f_trim)[::-1]])
        yv = np.concatenate([lx_trim, lx_trim[::-1]])
        verts = np.column_stack([xv, yv])
        ax.add_patch(
            Polygon(verts, closed=True, facecolor=col_main, edgecolor="none", linewidth=0.0, alpha=0.50, zorder=2)
        )

        # 10-90% whisker (1.0 pt solid K Line2D -> lifts to #eeeeee in dark mode)
        ax.plot([xc, xc], [lq10, lq90], "-", color=pal["K"], lw=1.0, zorder=3)

        # 25-75% IQR box (opaque borderless Rectangle)
        ax.add_patch(
            Rectangle(
                (xc - box_hw, lq25), 2.0 * box_hw, lq75 - lq25,
                facecolor=col_main, edgecolor="none", linewidth=0.0, alpha=1.0, zorder=4,
            )
        )

        # 50% median (0.5 pt dashed K line spanning violin PDF width)
        f_med = float(np.interp(lq50, lx, f_norm))
        w_med = max(box_hw, violin_hw * f_med)
        ax.plot([xc - w_med, xc + w_med], [lq50, lq50], "--", color=pal["K"], lw=0.5, zorder=6)

        # Voronoi-weighted mean diamond (W fill -> G10 dark, K outline -> #eeeeee dark)
        ax.plot(
            xc, l_mean, marker="D", ms=4.2,
            mfc=pal["W"], mec=pal["K"], mew=0.85, ls="none", zorder=7,
        )

        # Mean value label centered cleanly above violin top
        ax.text(
            xc, float(lx_trim[-1]) + label_dy_dex, ann,
            fontsize=6.5, fontweight="normal", color=col_txt,
            ha="center", va="bottom", zorder=8,
        )

        # Bold colored metric track label below x-axis (immune to dark_theme tick labelcolor)
        ax.text(
            xc, -0.055, label,
            transform=ax.get_xaxis_transform(),
            ha="center", va="top", fontsize=7.8, color=col_txt, clip_on=False,
        )

    ax.set_yticks(yticks_major)
    ax.set_yticklabels(yticklabels)
    ax.yaxis.set_minor_locator(mticker.FixedLocator(yticks_minor))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.tick_params(axis="y", which="both", left=True, right=True, direction="in")

    ax.set_xticks(x_pos)
    ax.set_xticklabels([])
    ax.tick_params(axis="x", which="both", length=0)

    ax.yaxis.grid(True, which="major")
    ax.xaxis.grid(False)
    ax.set_axisbelow(True)

    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=8.0, fontweight="bold", pad=5.0)


def main() -> None:
    pal = load_palette()
    configure_style(pal)

    if SRC_PDF.exists():
        data = extract_and_cache_curves()
    elif CACHE_JSON.exists():
        data = json.loads(CACHE_JSON.read_text(encoding="utf-8"))
    else:
        raise FileNotFoundError("Neither fig_sim_rep.pdf nor cached JSON found.")

    # Canonical STYLE.md §2 metric colors (uniform 60% OKHSL lightness) & Table S23 order
    metric_specs = [
        ("Abs_L",    r"$\mathbf{Abs}^{\mathit{L}}$",               pal["D60"], pal["D50"], "μ = 4.53×10⁻⁴", "μ = 0.0026%"),
        ("EF_max_L", r"$\mathbf{EF}_{\mathbf{max}}^{\mathit{L}}$", pal["C60"], pal["C40"], "μ = 3.61×10³",  "μ = 0.170%"),
        ("EE_S_L",   r"$\mathbf{EE}_{\mathit{S}}^{\mathit{L}}$",   pal["A60"], pal["A40"], "μ = 4.45",       "μ = 0.0094%"),
        ("EE_V_L",   r"$\mathbf{EE}_{\mathit{V}}^{\mathit{L}}$",   pal["B60"], pal["B40"], "μ = 0.095",      "μ = 0.033%"),
    ]

    fig = plt.figure(figsize=(FIG_W_CM * CM_TO_IN, FIG_H_CM * CM_TO_IN), facecolor="none")
    gs = fig.add_gridspec(
        1, 2,
        left=0.088, right=0.985, top=0.900, bottom=0.195,
        wspace=0.22,
    )

    # Panel (a): Absolute pairwise discrepancy |Δy|
    ax_a = fig.add_subplot(gs[0, 0])
    plot_violin_panel(
        ax_a, data["panel_a"], metric_specs, pal,
        panel_key="panel_a",
        ylim=(-6.85, 6.80),
        yticks_major=[-6, -4, -2, 0, 2, 4, 6],
        yticklabels=["10⁻⁶", "10⁻⁴", "10⁻²", "10⁰", "10²", "10⁴", "10⁶"],
        yticks_minor=[-5, -3, -1, 1, 3, 5],
        label_dy_dex=0.28,
        ylabel=r"Absolute Discrepancy $|\Delta y|$",
        title="(a)  Numerical Noise Floor (Absolute |Δy|)",
    )

    # Panel (b): Relative pairwise discrepancy |Δy| / y_avg (%)
    ax_b = fig.add_subplot(gs[0, 1])
    rel_minor = [
        float(d + np.log10(s))
        for d in range(-5, 1)
        for s in (2, 5)
        if -4.75 < d + np.log10(s) < 0.95
    ]
    plot_violin_panel(
        ax_b, data["panel_b"], metric_specs, pal,
        panel_key="panel_b",
        ylim=(-4.75, 0.95),
        yticks_major=[-4, -3, -2, -1, 0],
        yticklabels=["10⁻⁴", "10⁻³", "10⁻²", "10⁻¹", "10⁰"],
        yticks_minor=rel_minor,
        label_dy_dex=0.13,
        ylabel=r"Relative Discrepancy $|\Delta y| / y_{\mathrm{avg}}$ (%)",
        title="(b)  Numerical Noise Floor (Relative %)",
    )

    # Shared horizontal bottom legend (3 schematic entries)
    ax_leg = fig.add_axes([0.088, 0.012, 0.897, 0.072], facecolor="none")
    ax_leg.set_xlim(0.0, 1.0)
    ax_leg.set_ylim(0.0, 1.0)
    ax_leg.set_axis_off()

    # 1. Voronoi-Weighted PDF
    ax_leg.add_patch(
        Rectangle((0.155, 0.24), 0.022, 0.52, facecolor=pal["G60"], edgecolor="none", linewidth=0.0, alpha=0.50)
    )
    ax_leg.text(0.186, 0.50, "Voronoi-Weighted PDF", fontsize=7.2, color=pal["G20"], va="center", ha="left")

    # 2. 10-90%, IQR, Median candlestick
    cx_box = 0.445
    ax_leg.plot([cx_box, cx_box], [0.12, 0.88], "-", color=pal["K"], lw=1.0)
    ax_leg.add_patch(
        Rectangle((cx_box - 0.008, 0.30), 0.016, 0.40, facecolor=pal["G60"], edgecolor="none", linewidth=0.0, alpha=1.0)
    )
    ax_leg.plot([cx_box - 0.013, cx_box + 0.013], [0.50, 0.50], "--", color=pal["K"], lw=0.5)
    ax_leg.text(cx_box + 0.021, 0.50, "10–90%, IQR, Median", fontsize=7.2, color=pal["G20"], va="center", ha="left")

    # 3. Voronoi Mean (μ) diamond
    ax_leg.plot(
        0.720, 0.50, marker="D", ms=4.5,
        mfc=pal["W"], mec=pal["K"], mew=0.85, ls="none",
    )
    ax_leg.text(0.733, 0.50, "Voronoi Mean (μ)", fontsize=7.2, color=pal["G20"], va="center", ha="left")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT_DIR / "sim-repeatability.pdf"
    png_path = OUT_DIR / "sim-repeatability.png"
    fig.savefig(pdf_path, facecolor="none", edgecolor="none")
    fig.savefig(png_path, dpi=300, facecolor="none", edgecolor="none")
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(REPO_ROOT / "Deliverables" / "Visualizations" / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(fig, OUT_DIR, "sim-repeatability", dpi=300)
        print(f"[OK] Saved dark {d_pdf.relative_to(REPO_ROOT)} & {d_png.relative_to(REPO_ROOT)}")
    plt.close(fig)
    print(f"[OK] Saved {pdf_path.relative_to(REPO_ROOT)} ({pdf_path.stat().st_size:,} bytes)")
    print(f"[OK] Saved {png_path.relative_to(REPO_ROOT)} ({png_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
