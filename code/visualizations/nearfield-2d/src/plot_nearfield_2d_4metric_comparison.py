#!/usr/bin/env python3
"""
Side-by-Side 3x4 Near-Field Comparison Across 4 Laser-Line Metric Optima
========================================================================
Plots the top-3 metric-divergent NPoM modal basins (1|1, 1|2−, 1|3−) across
the four laser-line optimization objectives (Abs^L, EF_max^L, EE_S^L, EE_V^L)
from Database/Raw/Simulation/nearfield-3d/*.mat on a regular 3x4 grid sized
to fit a single A4 manuscript/SI page (16.2 cm x <=22.0 cm).
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
import numpy as np
import scipy.io

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from plot_nearfield_2d_all import (
    load_assteroid_cmap,
    register_fira_fonts,
    render_mode_panel,
    save_with_retry,
    slice_tet_mesh_x0,
)


ROWS = [
    ("11", "1|1"),
    ("12m", "1|2−"),
    ("13m", "1|3−"),
]

COLS = [
    ("AbsL", "Abs$^{\\mathbf{L}}$-Opt."),
    ("E4L", "EF$_{\\mathbf{max}}^{\\mathbf{L}}$-Opt."),
    ("EEsL", "EE$_{\\mathbf{S}}^{\\mathbf{L}}$-Opt."),
    ("EEvL", "EE$_{\\mathbf{V}}^{\\mathbf{L}}$-Opt."),
]


def fmt_sci(val: float) -> str:
    """Format large values cleanly as a.bc×10^n for matplotlib mathtext."""
    if val <= 0:
        return f"{val:.2g}"
    exp = int(np.floor(np.log10(val)))
    mant = val / (10.0 ** exp)
    return f"{mant:.2f}\\times 10^{{{exp}}}"


def add_4metric_box(ax: plt.Axes, mvals: dict[str, float], active_col: str) -> None:
    """Replace the 3-metric box with the 4 laser-line metric values inside the frame."""
    # Remove the default stats box added by render_mode_panel (the last text added inside axes)
    for txt in list(ax.texts):
        if "Abs" in txt.get_text() or "mean" in txt.get_text() or "\\langle" in txt.get_text():
            txt.remove()

    lines = [
        ("AbsL", f"$\\mathrm{{Abs}}^{{\\mathrm{{L}}}} = {mvals['Abs']:.1f}$%"),
        ("E4L", f"$\\mathrm{{EF}}_{{\\max}}^{{\\mathrm{{L}}}} = {fmt_sci(mvals['E4'])}$"),
        ("EEsL", f"$\\mathrm{{EE}}_S^{{\\mathrm{{L}}}} = {fmt_sci(mvals['EEs'])}$"),
        ("EEvL", f"$\\mathrm{{EE}}_V^{{\\mathrm{{L}}}} = {mvals['EEv']:,.0f}$"),
    ]
    formatted = "\n".join(
        (f"• {s}" if key == active_col else f"  {s}") for key, s in lines
    )
    ax.text(
        0.035,
        0.968,
        formatted,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=6.0,
        fontweight="normal",
        color="white",
        linespacing=1.22,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(0.0, 0.0, 0.0, 0.58), edgecolor="none"),
        zorder=5,
    )


def main() -> None:
    repo_root = THIS_DIR.parents[3]
    mat_dir = repo_root / "Database" / "Raw" / "Simulation" / "nearfield-3d"
    out_dir = THIS_DIR.parent / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmap_path = THIS_DIR.parents[1] / "_shared" / "AssteroidColormap.txt"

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
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
    })

    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    c_lim = (0.3, 75.0)
    ticks = [0.3, 1, 3, 10, 30, 75]
    cm_to_in = 1.0 / 2.54

    db_sim = scipy.io.loadmat(str(repo_root / "Database" / "database.mat"), simplify_cells=True)["db"]["Optima"]["Sim"]
    sim_p = np.asarray(db_sim["period"], dtype=float)
    sim_r = np.asarray(db_sim["radius"], dtype=float)
    sim_abs = np.asarray(db_sim["Abs_laser"], dtype=float)
    sim_e4 = np.asarray(db_sim["EF_max_laser"], dtype=float)
    sim_ees = np.asarray(db_sim["EE_S_laser"], dtype=float)
    sim_eev = np.asarray(db_sim["EE_V_laser"], dtype=float)

    grid_data: dict[tuple[str, str], tuple[dict[str, object], dict[str, float]]] = {}
    for slug, _ in ROWS:
        for col_key, _ in COLS:
            mat_path = mat_dir / f"nearfield-3d-{col_key}-{slug}.mat"
            sl = slice_tet_mesh_x0(mat_path, z_max_keep=None)
            idx = int(np.argmin(np.hypot(sim_p - sl["P_nm"], sim_r - sl["r_nm"])))
            mvals = {
                "Abs": float(sim_abs[idx]),
                "E4": float(sim_e4[idx]),
                "EEs": float(sim_ees[idx]),
                "EEv": float(sim_eev[idx]),
            }
            sl["abs_laser"] = mvals["Abs"]
            grid_data[(slug, col_key)] = (sl, mvals)

    # Regular 3x4 layout fitting one A4 manuscript/SI page (16.2 cm x <= 22.0 cm)
    fig_w_cm = 16.2
    max_fig_h_cm = 22.0
    left_margin_cm = 0.88
    right_margin_cm = 0.20
    top_margin_cm = 1.52
    bottom_margin_cm = 1.80
    gap_x_cm = 0.24
    gap_y_cm = 1.38

    panel_w_cm = (fig_w_cm - left_margin_cm - right_margin_cm - 3 * gap_x_cm) / 4.0
    mean_p_nm = float(np.mean([v[0]["P_nm"] for v in grid_data.values()]))
    max_panel_h_cm = (max_fig_h_cm - top_margin_cm - bottom_margin_cm - 2 * gap_y_cm) / 3.0

    # Keep equal aspect at mean P so all 12 regular-grid panels have maximum one-page height
    z_max_nm = min(
        min(float(v[0]["z_max_data"]) for v in grid_data.values()),
        max_panel_h_cm * (mean_p_nm / panel_w_cm),
    )
    panel_h_cm = z_max_nm * (panel_w_cm / mean_p_nm)
    fig_h_cm = top_margin_cm + bottom_margin_cm + 3 * panel_h_cm + 2 * gap_y_cm

    fig = plt.figure(figsize=(fig_w_cm * cm_to_in, fig_h_cm * cm_to_in), dpi=300, facecolor="none")
    fig.suptitle(
        "Metric-Dependent Near-Field Divergence Across 1|1, 1|2−, and 1|3− Optima (λ$_{\\mathbf{L}}$ = 785 nm)",
        x=0.5,
        y=1.0 - 0.14 / fig_h_cm,
        va="top",
        fontsize=9.0,
        fontweight="bold",
        color="black",
    )

    panel_idx = 0
    for r_idx, (slug, basin_lbl) in enumerate(ROWS):
        y_bottom_cm = bottom_margin_cm + (2 - r_idx) * (panel_h_cm + gap_y_cm)
        for c_idx, (col_key, col_hdr) in enumerate(COLS):
            x_left_cm = left_margin_cm + c_idx * (panel_w_cm + gap_x_cm)
            rect = [
                x_left_cm / fig_w_cm,
                y_bottom_cm / fig_h_cm,
                panel_w_cm / fig_w_cm,
                panel_h_cm / fig_h_cm,
            ]
            ax = fig.add_axes(rect)
            ax.set_facecolor("none")

            sl, mvals = grid_data[(slug, col_key)]
            tag = f"({chr(ord('a') + panel_idx)})"
            is_leftmost = (c_idx == 0)

            render_mode_panel(
                ax,
                sl,
                cmap,
                basin_lbl,
                panel_tag=tag,
                c_lim=c_lim,
                show_lambda=False,
                show_ylabel=is_leftmost,
                show_yticks=is_leftmost,
                compact=True,
                z_max_nm=z_max_nm,
            )
            add_4metric_box(ax, mvals, col_key)

            # Column optimization headers above Row 1 panels
            if r_idx == 0:
                ax.text(
                    0.5,
                    1.115,
                    col_hdr,
                    transform=ax.transAxes,
                    ha="center",
                    va="bottom",
                    fontsize=8.0,
                    fontweight="bold",
                    color="black",
                )

            panel_idx += 1

    # Shared horizontal colorbar along the bottom
    cbar_w_cm = 10.5
    cbar_left_cm = left_margin_cm + 0.5 * ((fig_w_cm - left_margin_cm - right_margin_cm) - cbar_w_cm)
    cax = fig.add_axes([
        cbar_left_cm / fig_w_cm,
        0.58 / fig_h_cm,
        cbar_w_cm / fig_w_cm,
        0.28 / fig_h_cm,
    ])
    sm = ScalarMappable(norm=Normalize(vmin=np.log10(c_lim[0]), vmax=np.log10(c_lim[1])), cmap=cmap)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_ticks(np.log10(ticks))
    cbar.set_ticklabels([f"{t:g}" for t in ticks])
    cbar.ax.tick_params(labelsize=7.0, direction="in", length=3.0, width=0.50, colors="black")
    cbar.outline.set_linewidth(0.50)
    cbar.outline.set_edgecolor("black")
    cbar.set_label("$|\\widetilde{\\mathbf{E}}| / |E_0|$", fontsize=8.0, fontweight="normal", labelpad=3.0)

    save_with_retry(fig, out_dir, "nearfield-2d-4metric-comparison")
    plt.close(fig)
    print(f"[nearfield-2d] Exported nearfield-2d-4metric-comparison.{{pdf,png}} (H_common={z_max_nm:.1f} nm, fig_h={fig_h_cm:.2f} cm)")


if __name__ == "__main__":
    main()
