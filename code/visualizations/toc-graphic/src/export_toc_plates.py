#!/usr/bin/env python3
"""
Export exact-dimension pure-vector PDF data plates for the ACS TOC Graphic (v4):
  1. plates/plate_split_nearfield.pdf  (2.30 cm x 3.42 cm)
       Split 2|3 near-field amplitude |E|/|E0| with Jobard-Lefer streamlines:
         left  (y <= 0): pump E_L (785 nm, white streamlines)
         right (y >= 0): reciprocal Stokes E_R (1100 nm, black streamlines)
  2. plates/plate_ef_clean.pdf         (2.30 cm x 3.42 cm)
       Clean two-frequency local EF(r; omega_L, omega_R) heatmap (ZERO streamlines).
  3. plates/plate_analyte_spectrum.pdf (2.50 cm x 1.06 cm)
       Real FEM-verified EE_V(dnu) curve overlaid with subtle multi-gas Raman
       bands from the built-in analyte library (generic "Analyte", no single gas named).

Also writes plates/plate_geometry.json and plates/toc_coords.tex so TikZ overlays
align deterministically with the underlying data plates.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.patches import Circle, Rectangle
import numpy as np
from scipy.interpolate import PchipInterpolator
import scipy.io as sio

# Physical plate sizes (cm) — full height canvas (4.45 cm minus 0.10 cm top/bottom margin)
FIELD_W_CM = 2.38
FIELD_H_CM = 4.25
SPEC_W_CM = 2.50
SPEC_H_CM = 0.78

CM_TO_IN = 1.0 / 2.54

# Spectrum axes box (fractional coords inside plate_analyte_spectrum.pdf)
SPEC_AX_RECT = [0.03, 0.06, 0.94, 0.88]


def find_workspace_root(start: Path) -> Path:
    cur = start.resolve()
    for _ in range(8):
        if (cur / "Database").is_dir() and (cur / "Deliverables").is_dir():
            return cur
        cur = cur.parent
    raise FileNotFoundError("Could not locate WP01 Design workspace root.")


def add_gold_npom(
    ax: plt.Axes,
    y_min: float,
    y_max: float,
    z_lo: float,
    r_np: float,
    z_center: float,
) -> None:
    """Draw clean metallic-gold-rimmed Au NPoM sphere and mirror slab (no charge overlay)."""
    # Gold mirror slab (D50 fill with D60 top outline)
    ax.add_patch(
        Rectangle(
            (y_min, z_lo),
            y_max - y_min,
            -z_lo,
            facecolor="#825b00",  # OKHSL D50
            edgecolor="none",
            zorder=5,
        )
    )
    ax.plot([y_min, y_max], [0.0, 0.0], color="#a77600", linewidth=0.80, zorder=6)

    # D50 gold sphere with bottom D40 crescent shadow and D60 outline
    sphere_base = Circle((0.0, z_center), r_np, facecolor="#825b00", edgecolor="none", zorder=6)
    ax.add_patch(sphere_base)
    shadow_full = Circle((0.0, z_center), r_np, facecolor="#5f4100", edgecolor="none", zorder=6.1)  # OKHSL D40
    ax.add_patch(shadow_full)
    shadow_cut = Circle((0.0, z_center + 0.20 * r_np), 0.96 * r_np, facecolor="#825b00", edgecolor="none", zorder=6.2)
    ax.add_patch(shadow_cut)
    shadow_cut.set_clip_path(sphere_base)
    ax.add_patch(
        Circle(
            (0.0, z_center),
            r_np,
            fill=False,
            edgecolor="#a77600",  # OKHSL D60 outline
            linewidth=0.85,
            zorder=6.3,
        )
    )


def add_outer_border(ax: plt.Axes, y_min: float, y_max: float, z_lo: float, z_hi: float) -> None:
    ax.add_patch(
        Rectangle(
            (y_min, z_lo),
            y_max - y_min,
            z_hi - z_lo,
            fill=False,
            edgecolor="#030303",
            linewidth=0.55,
            clip_on=False,
            zorder=10,
        )
    )


def export_field_plates(
    root: Path,
    plates_dir: Path,
    cmap_path: Path,
) -> dict[str, float]:
    nf_src = root / "Deliverables" / "Visualizations" / "nearfield-2d" / "src"
    if str(nf_src) not in sys.path:
        sys.path.insert(0, str(nf_src))

    from plot_nearfield_2d_reciprocity import (
        draw_streamlines,
        load_assteroid_cmap,
        register_fira_fonts,
    )
    from plot_nearfield_2d_twowl import slice_twowl_mesh_x0
    from plot_unitcell_and_reciprocity import compute_minmax_2d_streamlines

    register_fira_fonts()
    mat_path = root / "Database" / "Raw" / "Simulation" / "nearfield-3d" / "nearfield-3d-EEvBroad-23.mat"
    if not mat_path.is_file():
        raise FileNotFoundError(f"Missing 2|3 near-field file: {mat_path}")

    sl = slice_twowl_mesh_x0(mat_path, z_max_keep=2400.0)
    y = sl["y"]
    z = sl["z"]
    tris = sl["tris"]
    p_nm = float(sl["P_nm"])
    r_nm = float(sl["r_nm"])
    d_nm = float(sl["D_nm"])
    z_center = float(sl["z_center"])
    wl_l_nm = float(sl["wl_L"])
    wl_r_nm = float(sl["wl_R"])
    norm_l = sl["normL"]
    norm_r = sl["normR"]
    ef_two_wl = sl["ef"]

    aspect = FIELD_H_CM / FIELD_W_CM
    y_min = -0.5 * p_nm
    y_max = 0.5 * p_nm
    z_lo = -0.04 * p_nm
    z_hi = z_lo + aspect * p_nm

    print(
        f"[TOC plates] 2|3 slice: P={p_nm:.1f} nm, D={d_nm:.1f} nm, r={r_nm:.1f} nm, "
        f"z_center={z_center:.1f} nm, wl_L={wl_l_nm:.1f} nm, wl_R={wl_r_nm:.1f} nm, "
        f"z_range=[{z_lo:.1f}, {z_hi:.1f}] nm"
    )

    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    triang = mtri.Triangulation(y, z, tris)

    e_lim = (0.3, 30.0)
    ef_lim = (1e-2, 1e4)

    lines_l = compute_minmax_2d_streamlines(
        sl, sl["eyL"], sl["ezL"], norm_l, e_lim, z_hi,
        d_min_lam=0.0085, d_max_lam=0.056, ds_lam=0.0038, max_steps=700,
    )
    lines_r = compute_minmax_2d_streamlines(
        sl, sl["eyR"], sl["ezR"], norm_r, e_lim, z_hi,
        d_min_lam=0.0085, d_max_lam=0.056, ds_lam=0.0038, max_steps=700,
    )

    # ---- Plate 1: Split Two-Wavelength Near-Field with streamlines ----
    fig1 = plt.figure(figsize=(FIELD_W_CM * CM_TO_IN, FIELD_H_CM * CM_TO_IN), dpi=300, facecolor="#000117")
    ax1 = fig1.add_axes([0.0, 0.0, 1.0, 1.0])
    ax1.set_facecolor("#000117")

    tpc_l = ax1.tripcolor(
        triang,
        np.log10(np.clip(norm_l, e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
        zorder=1,
    )
    clip_left = Rectangle((y_min, 0.0), -y_min, z_hi, transform=ax1.transData)
    tpc_l.set_clip_path(clip_left)

    tpc_r = ax1.tripcolor(
        triang,
        np.log10(np.clip(norm_r, e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
        zorder=1,
    )
    clip_right = Rectangle((0.0, 0.0), y_max, z_hi, transform=ax1.transData)
    tpc_r.set_clip_path(clip_right)

    draw_streamlines(ax1, lines_l, color=(1.0, 1.0, 1.0, 0.45), lw=0.34)
    ax1.collections[-1].set_clip_path(clip_left)
    draw_streamlines(ax1, lines_r, color=(0.0, 0.0, 0.0, 0.48), lw=0.34)
    ax1.collections[-1].set_clip_path(clip_right)

    ax1.plot([0.0, 0.0], [0.0, z_hi], color="#ffffff", linestyle=(0, (3, 2)), linewidth=0.55, zorder=4)
    add_gold_npom(ax1, y_min, y_max, z_lo, r_nm, z_center)

    ax1.set_xlim(y_min, y_max)
    ax1.set_ylim(z_lo, z_hi)
    ax1.set_aspect("equal", adjustable="box")
    ax1.set_axis_off()
    add_outer_border(ax1, y_min, y_max, z_lo, z_hi)

    p1 = plates_dir / "plate_split_nearfield.pdf"
    fig1.savefig(p1, format="pdf", facecolor="#000117")
    plt.close(fig1)

    # ---- Plate 2: Clean Two-Frequency EF (ZERO streamlines) ----
    fig2 = plt.figure(figsize=(FIELD_W_CM * CM_TO_IN, FIELD_H_CM * CM_TO_IN), dpi=300, facecolor="#000117")
    ax2 = fig2.add_axes([0.0, 0.0, 1.0, 1.0])
    ax2.set_facecolor("#000117")

    ax2.tripcolor(
        triang,
        np.log10(np.clip(ef_two_wl, ef_lim[0], ef_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(ef_lim[0]),
        vmax=np.log10(ef_lim[1]),
        rasterized=False,
        zorder=1,
    )
    add_gold_npom(ax2, y_min, y_max, z_lo, r_nm, z_center)

    ax2.set_xlim(y_min, y_max)
    ax2.set_ylim(z_lo, z_hi)
    ax2.set_aspect("equal", adjustable="box")
    ax2.set_axis_off()
    add_outer_border(ax2, y_min, y_max, z_lo, z_hi)

    p2 = plates_dir / "plate_ef_clean.pdf"
    fig2.savefig(p2, format="pdf", facecolor="#000117")
    plt.close(fig2)

    print(f"[TOC plates] Saved {p1.name} & {p2.name} ({FIELD_W_CM:.2f} x {FIELD_H_CM:.2f} cm)")

    scale_cm_per_nm = FIELD_W_CM / p_nm
    return {
        "p_nm": p_nm,
        "r_nm": r_nm,
        "d_nm": d_nm,
        "wl_l_nm": wl_l_nm,
        "wl_r_nm": wl_r_nm,
        "z_lo_nm": z_lo,
        "z_hi_nm": z_hi,
        "np_radius_cm": r_nm * scale_cm_per_nm,
        "np_center_y_cm": (z_center - z_lo) * scale_cm_per_nm,
        "mirror_top_y_cm": (0.0 - z_lo) * scale_cm_per_nm,
        "gap_y_cm": (2.5 - z_lo) * scale_cm_per_nm,
    }


def _interp_log_curve(shifts: np.ndarray, vals: np.ndarray, sh_grid: np.ndarray) -> np.ndarray:
    ok = np.isfinite(shifts) & np.isfinite(vals) & (vals > 0.0)
    sh = shifts[ok]
    lv = np.log10(vals[ok])
    order = np.argsort(sh)
    sh = sh[order]
    lv = lv[order]
    uniq_sh, uniq_idx = np.unique(sh, return_index=True)
    uniq_lv = lv[uniq_idx]
    f = PchipInterpolator(uniq_sh, uniq_lv, extrapolate=True)
    return 10.0 ** f(sh_grid)


def _load_analyte_csv(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    rows: list[tuple[float, float]] = []
    for line in csv_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split(",")
        try:
            x, y = float(parts[0]), float(parts[1])
            rows.append((x, y))
        except (ValueError, IndexError):
            continue
    arr = np.asarray(rows, dtype=float)
    return arr[:, 0], arr[:, 1]


def export_spectrum_plate(root: Path, plates_dir: Path) -> dict[str, float]:
    db_path = root / "Database" / "database.mat"
    d = sio.loadmat(str(db_path), squeeze_me=True, struct_as_record=False)
    sim = d["db"].Optima.Sim

    # Use flagship #1 EE_V_C2H2 (basin 2|3) curve as a canonical double-resonant EE_V(dnu) profile
    i_opt = int(np.nanargmax(sim.EE_V_C2H2))
    sh_raw = np.asarray(sim.RamanShift[i_opt], dtype=float)
    eev_raw = np.asarray(sim.EE_V[i_opt], dtype=float)

    sh_grid = np.linspace(0.0, 4200.0, 841)
    eev_curve = _interp_log_curve(sh_raw, eev_raw, sh_grid)

    # Load ALL 9 built-in gas library spectra (harmonious OKHSL mix, generic "Analyte")
    params_dir = root / "Database" / "Params"
    gas_specs = [
        ("Analyte_32SF6_SHeCaSDa_785nm_100_4200.csv",  "#5d78da", 0.34, 0.50),  # SF6   (A60)
        ("Analyte_SO2_NIST_785nm_100_4200.csv",        "#48b2ac", 0.30, 0.45),  # SO2   (C70)
        ("Analyte_CO2_NIST_785nm_100_4200.csv",        "#994ef3", 0.32, 0.48),  # CO2   (B60)
        ("Analyte_C2H2_NIST_785nm_100_4200.csv",       "#241ec3", 0.46, 0.60),  # C2H2  (A40)
        ("Analyte_H2S_NIST_785nm_100_4200.csv",        "#a77600", 0.28, 0.44),  # H2S   (D60)
        ("Analyte_12CH4_MeCaSDa_785nm_100_4200.csv",   "#c9942c", 0.36, 0.54),  # CH4   (D70)
        ("Analyte_12C2H4_ECaSDa_785nm_100_4200.csv",   "#7f00e0", 0.30, 0.47),  # C2H4  (B50)
        ("Analyte_NH3_NIST_785nm_100_4200.csv",        "#384ae0", 0.32, 0.52),  # NH3   (A50)
        ("Analyte_H2O_NIST_785nm_100_4200.csv",        "#27928d", 0.48, 0.62),  # H2O   (C60)
    ]

    fig = plt.figure(figsize=(SPEC_W_CM * CM_TO_IN, SPEC_H_CM * CM_TO_IN), dpi=300, facecolor="#f9f6ff")
    ax = fig.add_axes(SPEC_AX_RECT)
    ax.set_facecolor("#f9f6ff")

    x_lo, x_hi = 0.0, 4200.0
    y_lo, y_hi = 10.0, 8000.0
    log_lo, log_hi = np.log10(y_lo), np.log10(y_hi)

    # Soft faint laser-line marker at 0 cm^-1
    ax.axvline(0.0, color="#c9942c", linewidth=0.55, linestyle=":", zorder=1)

    for fname, hex_col, alpha_val, h_frac in gas_specs:
        fpath = params_dir / fname
        if not fpath.is_file():
            continue
        sh_g, int_g = _load_analyte_csv(fpath)
        if np.max(int_g) <= 0:
            continue
        int_norm = int_g / float(np.max(int_g))
        y_g = 10.0 ** (log_lo + int_norm * h_frac * (log_hi - log_lo))
        ax.fill_between(sh_g, y_lo, y_g, color=hex_col, alpha=alpha_val * 0.60, edgecolor="none", zorder=2)
        ax.plot(sh_g, y_g, color=hex_col, linewidth=0.55, alpha=min(0.95, alpha_val + 0.30), zorder=3)

    # Soft purple area under EE_V(dnu) + bold curve (clean: no peak marker)
    ax.fill_between(sh_grid, y_lo, np.clip(eev_curve, y_lo, y_hi), color="#c8aef9", alpha=0.25, zorder=2.5)
    ax.plot(sh_grid, np.clip(eev_curve, y_lo, y_hi), color="#5d00a6", linewidth=1.15, zorder=5)

    val_at_3374 = float(_interp_log_curve(sh_raw, eev_raw, np.array([3374.0]))[0])

    ax.set_yscale("log")
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_lo, y_hi)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.minorticks_off()
    ax.tick_params(axis="both", which="both", length=0, width=0, labelbottom=False, labelleft=False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("bottom", "left"):
        ax.spines[sp].set_color("#484848")
        ax.spines[sp].set_linewidth(0.55)

    p3 = plates_dir / "plate_analyte_spectrum.pdf"
    fig.savefig(p3, format="pdf", facecolor="#f9f6ff")

    # Dark-mode spectrum plate (transparent bg, lifted curve/axes)
    import sys
    shared_dir = root / "Deliverables" / "Visualizations" / "_shared"
    if str(shared_dir) not in sys.path:
        sys.path.insert(0, str(shared_dir))
    from dark_theme import apply_dark_theme_to_figure
    apply_dark_theme_to_figure(fig)
    p3_dark = plates_dir / "plate_analyte_spectrum_dark.pdf"
    fig.savefig(p3_dark, format="pdf", facecolor="none", edgecolor="none")
    plt.close(fig)
    print(f"[TOC plates] Saved {p3.name} & {p3_dark.name} ({SPEC_W_CM:.2f} x {SPEC_H_CM:.2f} cm)")

    ax_x0, ax_y0, ax_w, ax_h = SPEC_AX_RECT
    return {
        "spec_ax_x0_cm": ax_x0 * SPEC_W_CM,
        "spec_ax_x1_cm": (ax_x0 + ax_w) * SPEC_W_CM,
        "spec_ax_y0_cm": ax_y0 * SPEC_H_CM,
        "spec_ax_y1_cm": (ax_y0 + ax_h) * SPEC_H_CM,
        "eev_peak_x_cm": (ax_x0 + 3374.0 / x_hi * ax_w) * SPEC_W_CM,
        "eev_peak_y_cm": (ax_y0 + ((np.log10(np.clip(val_at_3374, y_lo, y_hi)) - log_lo) / (log_hi - log_lo)) * ax_h) * SPEC_H_CM,
    }


def write_outputs(plates_dir: Path, field_info: dict[str, float], spec_info: dict[str, float]) -> None:
    meta = {
        "field_w_cm": FIELD_W_CM,
        "field_h_cm": FIELD_H_CM,
        "spec_w_cm": SPEC_W_CM,
        "spec_h_cm": SPEC_H_CM,
        "field": field_info,
        "spectrum": spec_info,
    }
    json_path = plates_dir / "plate_geometry.json"
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    tex_lines = [
        "% Auto-generated by export_toc_plates.py — do not edit manually.",
        f"\\def\\plateFieldW{{{FIELD_W_CM:.4f}}}",
        f"\\def\\plateFieldH{{{FIELD_H_CM:.4f}}}",
        f"\\def\\npRadiusCm{{{field_info['np_radius_cm']:.4f}}}",
        f"\\def\\npCenterYCm{{{field_info['np_center_y_cm']:.4f}}}",
        f"\\def\\mirrorTopYCm{{{field_info['mirror_top_y_cm']:.4f}}}",
        f"\\def\\gapYCm{{{field_info['gap_y_cm']:.4f}}}",
        f"\\def\\specW{{{SPEC_W_CM:.4f}}}",
        f"\\def\\specH{{{SPEC_H_CM:.4f}}}",
        f"\\def\\specAxXZero{{{spec_info['spec_ax_x0_cm']:.4f}}}",
        f"\\def\\specAxXOne{{{spec_info['spec_ax_x1_cm']:.4f}}}",
        f"\\def\\specAxYZero{{{spec_info['spec_ax_y0_cm']:.4f}}}",
        f"\\def\\specAxYOne{{{spec_info['spec_ax_y1_cm']:.4f}}}",
        f"\\def\\eevPeakX{{{spec_info['eev_peak_x_cm']:.4f}}}",
        f"\\def\\eevPeakY{{{spec_info['eev_peak_y_cm']:.4f}}}",
        "",
    ]
    tex_path = plates_dir / "toc_coords.tex"
    tex_path.write_text("\n".join(tex_lines), encoding="utf-8")
    print(f"[TOC plates] Wrote {json_path.name} & {tex_path.name}")


def main() -> None:
    src_dir = Path(__file__).resolve().parent
    root = find_workspace_root(src_dir)
    plates_dir = src_dir / "plates"
    plates_dir.mkdir(parents=True, exist_ok=True)
    cmap_path = root / "Deliverables" / "Visualizations" / "_shared" / "AssteroidColormap.txt"

    field_info = export_field_plates(root, plates_dir, cmap_path)
    spec_info = export_spectrum_plate(root, plates_dir)
    write_outputs(plates_dir, field_info, spec_info)


if __name__ == "__main__":
    main()
