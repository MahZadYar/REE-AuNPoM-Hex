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
FIG_H_CM = 6.9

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
            "axes.facecolor": "none",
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
            "legend.edgecolor": pal["G80"],
            "legend.framealpha": 0.78,
            "legend.borderpad": 0.30,
            "legend.handlelength": 1.5,
            "legend.labelspacing": 0.24,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def main() -> None:
    pal = load_palette()
    configure_style(pal)

    if SRC_PDF.exists():
        data = extract_and_cache_curves()
    elif CACHE_JSON.exists():
        data = json.loads(CACHE_JSON.read_text(encoding="utf-8"))
    else:
        raise FileNotFoundError("Neither fig_sim_rep.pdf nor cached JSON found.")

    # Canonical STYLE.md §2 metric colors (uniform 60% OKHSL lightness)
    metric_specs = [
        ("Abs_L",    r"Abs$^L$",                 pal["D60"], "μ = 4.53×10⁻⁴", "μ = 0.0026%"),
        ("EF_max_L", r"EF$_{\mathrm{max}}^L$",   pal["C60"], "μ = 3.61×10³",  "μ = 0.170%"),
        ("EE_S_L",   r"EE$_S^L$",                pal["A60"], "μ = 4.45",       "μ = 0.0094%"),
        ("EE_V_L",   r"EE$_V^L$",                pal["B60"], "μ = 0.095",      "μ = 0.033%"),
    ]

    fig = plt.figure(figsize=(FIG_W_CM * CM_TO_IN, FIG_H_CM * CM_TO_IN), facecolor="none")
    gs = fig.add_gridspec(
        1, 2,
        left=0.080, right=0.985, top=0.885, bottom=0.175,
        wspace=0.22,
    )

    # Panel (a): Absolute pairwise discrepancy |Δy|
    ax_a = fig.add_subplot(gs[0, 0])
    y_top_a = 0.56
    for key, label, col, ann_a, _ in metric_specs:
        c = data["panel_a"]["curves"][key]
        m = data["panel_a"]["means"][key]
        ax_a.semilogx(c["x"], c["y"], color=col, lw=1.15, label=label, zorder=3)
        ax_a.axvline(m, color=col, ls="--", lw=0.75, alpha=0.92, zorder=2)
        ax_a.text(
            m * 1.12, y_top_a * 0.96, ann_a,
            rotation=90, color=col, fontsize=6.2, fontweight="normal",
            ha="left", va="top", zorder=4,
            bbox=dict(boxstyle="square,pad=0.04", fc="white", ec="none", alpha=0.65),
        )

    ax_a.set_xlim(3.2e-7, 2.0e5)
    ax_a.set_ylim(0.0, y_top_a)
    ax_a.set_xticks([1e-6, 1e-4, 1e-2, 1e0, 1e2, 1e4])
    ax_a.set_xticklabels(["10⁻⁶", "10⁻⁴", "10⁻²", "10⁰", "10²", "10⁴"])
    ax_a.xaxis.set_minor_locator(mticker.LogLocator(base=10.0, subs=(2, 5), numticks=12))
    ax_a.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax_a.set_yticks([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    ax_a.set_xlabel(r"Pairwise Discrepancy $|\Delta y|$")
    ax_a.set_ylabel(r"Probability Density $\mathrm{d}F / \mathrm{d}(\log_{10} x)$ (dex$^{-1}$)")
    ax_a.set_title(r"a  Numerical Noise Floor (Absolute $|\Delta y|$)", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)
    ax_a.grid(True, which="major")
    ax_a.set_axisbelow(True)
    ax_a.legend(loc="upper left", fontsize=6.5, handlelength=1.4, labelspacing=0.22)

    # Panel (b): Relative pairwise discrepancy |Δy| / y_avg (%)
    ax_b = fig.add_subplot(gs[0, 1])
    y_top_b = 1.12
    # Slight horizontal label offset adjustment to keep Abs^L (0.0026%) & EE_S^L (0.0094%) airy
    rel_text_mult = {
        "Abs_L":    (0.84, "right"),
        "EE_S_L":   (1.16, "left"),
        "EE_V_L":   (1.16, "left"),
        "EF_max_L": (1.16, "left"),
    }
    for key, label, col, _, ann_b in metric_specs:
        c = data["panel_b"]["curves"][key]
        m = data["panel_b"]["means"][key]
        ax_b.semilogx(c["x"], c["y"], color=col, lw=1.15, label=label, zorder=3)
        ax_b.axvline(m, color=col, ls="--", lw=0.75, alpha=0.92, zorder=2)
        mult, ha = rel_text_mult[key]
        ax_b.text(
            m * mult, y_top_b * 0.96, ann_b,
            rotation=90, color=col, fontsize=6.2, fontweight="normal",
            ha=ha, va="top", zorder=4,
            bbox=dict(boxstyle="square,pad=0.04", fc="white", ec="none", alpha=0.65),
        )

    ax_b.set_xlim(3.1e-5, 1.5e0)
    ax_b.set_ylim(0.0, y_top_b)
    ax_b.set_xticks([1e-4, 1e-3, 1e-2, 1e-1, 1e0])
    ax_b.set_xticklabels(["10⁻⁴", "10⁻³", "10⁻²", "10⁻¹", "10⁰"])
    ax_b.xaxis.set_minor_locator(mticker.LogLocator(base=10.0, subs=(2, 5), numticks=12))
    ax_b.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax_b.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax_b.set_xlabel(r"Pairwise Discrepancy $|\Delta y| / y_{\mathrm{avg}}$ (%)")
    ax_b.set_ylabel(r"Probability Density $\mathrm{d}F / \mathrm{d}(\log_{10} x)$ (dex$^{-1}$)")
    ax_b.set_title("b  Numerical Noise Floor (Relative %)", loc="left", fontsize=8.0, fontweight="bold", pad=5.0)
    ax_b.grid(True, which="major")
    ax_b.set_axisbelow(True)
    ax_b.legend(loc="upper left", fontsize=6.5, handlelength=1.4, labelspacing=0.22)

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
