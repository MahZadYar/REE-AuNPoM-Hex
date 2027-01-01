"""
Generate the 3-panel Unit Cell + Split Near-Field + Two-Frequency EF figure:
  (a) 3D Au NPoM Unit Cell (vector PDF from UnitCell_Hex-Sphere_V2.svg, tight-cropped)
  (b) Split-symmetry 2|3 normalized near-field amplitude |E_hat| in yz cut plane (x = 0):
        left half (y <= 0): Excitation Field E_hat_L (lambda_L = 785 nm, white streamlines)
        right half (y >= 0): Reciprocal Field E_hat_R^rec (lambda_R = 1100 nm, black streamlines)
  (c) Two-frequency local EF = |E_hat_L . E_hat_R^rec|^2 overlaid with both streamline sets.

Exports pure-vector PDF and 300 DPI PNG to
Deliverables/Visualizations/nearfield-2d/out/unitcell-nearfield-ef.{pdf,png}.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
import numpy as np
import pymupdf

from scipy.interpolate import griddata

from plot_nearfield_2d_all import compute_magnitude_streamlines, smooth_air_vector_field
from plot_nearfield_2d_reciprocity import (
    add_dim_arrows,
    draw_streamlines,
    find_workspace_root,
    load_assteroid_cmap,
    register_fira_fonts,
)
from plot_nearfield_2d_twowl import slice_twowl_mesh_x0
from surface_charge_overlay import (
    DIV_DARK_CMAP,
    charge_cbar_ticks,
    draw_charge_and_ef_overlay,
    ef_to_u,
    extract_air_surface_bands,
    sig_to_u,
)


def compute_minmax_2d_streamlines(
    sl: dict[str, object],
    ey: np.ndarray,
    ez: np.ndarray,
    norm_e: np.ndarray,
    c_lim: tuple[float, float],
    z_hi: float,
    d_min_lam: float = 0.006,
    d_max_lam: float = 0.044,
    ds_lam: float = 0.0032,
    max_steps: int = 800,
) -> list[np.ndarray]:
    """Grid the slice and compute dimensionless (y/lambda_L, z/lambda_L) Jobard-Lefer streamlines."""
    y, z, is_air = sl["y"], sl["z"], sl["is_air"]
    y_min, y_max = -0.5 * float(sl["P_nm"]), 0.5 * float(sl["P_nm"])
    r_np = float(sl["r_nm"])
    z_center = float(sl["z_center"])

    yg_1d = np.linspace(y_min, y_max, 280)
    zg_1d = np.linspace(0.0, z_hi, 360)
    Yg, Zg = np.meshgrid(yg_1d, zg_1d)
    pts_air = np.column_stack([y[is_air], z[is_air]])
    ey_i = griddata(pts_air, ey[is_air], (Yg, Zg), method="linear")
    ez_i = griddata(pts_air, ez[is_air], (Yg, Zg), method="linear")
    n_i = griddata(pts_air, norm_e[is_air], (Yg, Zg), method="linear")
    Uy, Vz = smooth_air_vector_field(Yg, Zg, ey_i, ez_i, r_mask=r_np, z_center=z_center)
    log_e = np.log10(np.clip(np.nan_to_num(n_i, nan=c_lim[0]), c_lim[0], c_lim[1]))
    t_grid = np.clip((log_e - np.log10(c_lim[0])) / (np.log10(c_lim[1]) - np.log10(c_lim[0])), 0.0, 1.0)
    return compute_magnitude_streamlines(
        yg_1d, zg_1d, Uy, Vz, t_grid, r_np, z_center,
        d_min_lam=d_min_lam, d_max_lam=d_max_lam, ds_lam=ds_lam, max_steps=max_steps, lam_ref_nm=float(sl["wl_L"]),
    )


def ensure_unitcell_vector_pdf(svg_path: Path, pdf_path: Path) -> Path:
    """Convert SVG to pure-vector transparent PDF via Edge headless (with white page fill stripped)."""
    if pdf_path.is_file() and pdf_path.stat().st_mtime >= svg_path.stat().st_mtime:
        doc_chk = pymupdf.open(str(pdf_path))
        pg_chk = doc_chk[0]
        pa = pg_chk.rect.width * pg_chk.rect.height
        has_bg = any(
            x.get("fill") and all(c > 0.98 for c in x["fill"]) and (x["rect"].width * x["rect"].height / max(pa, 1)) > 0.90
            for x in pg_chk.get_drawings()[:4]
        )
        doc_chk.close()
        if not has_bg:
            return pdf_path

    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.is_file():
        doc = pymupdf.open(str(svg_path))
        pdf_path.write_bytes(doc.convert_to_pdf())
        return pdf_path

    svg_text = svg_path.read_text(encoding="utf-8")
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
@page {{ size: 70mm 100mm; margin: 0; }}
html, body {{ margin: 0; padding: 0; width: 70mm; height: 100mm; overflow: hidden; background: transparent; }}
svg {{ width: 70mm; height: 100mm; display: block; }}
</style></head><body>{svg_text}</body></html>"""

    import shutil
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html)
        html_path = Path(tf.name)
    user_data_dir = Path(tempfile.mkdtemp(prefix="edge_svg2pdf_"))

    try:
        res = subprocess.run([
            str(edge), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            f"--user-data-dir={user_data_dir}",
            f"--print-to-pdf={pdf_path.resolve()}", html_path.as_uri(),
        ], check=False, capture_output=True, text=True)
    finally:
        html_path.unlink(missing_ok=True)
        shutil.rmtree(user_data_dir, ignore_errors=True)

    if not pdf_path.is_file():
        print(f"[nearfield-2d] WARNING: Edge headless failed to generate {pdf_path.name} (rc={res.returncode}): {res.stderr.strip()[:300]}")
        # Clean pure-vector transparent fallback via PyMuPDF
        doc_svg = pymupdf.open(str(svg_path))
        pdf_path.write_bytes(doc_svg.convert_to_pdf())
        doc_svg.close()
        return pdf_path

    # Strip Edge headless's opaque full-page white background fill rects so Panel (a) stays transparent
    import re
    doc = pymupdf.open(str(pdf_path))
    page = doc[0]
    for xr in page.get_contents():
        s = doc.xref_stream(xr).decode("latin-1")
        s_new = re.sub(
            r"q\s+[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+cm\s+1\s+1\s+1\s+RG\s+1\s+1\s+1\s+rg\s+/G\d+\s+gs\s+0\s+0\s+265\s+378\s+re\s+f\*?\s*Q",
            "",
            s,
        )
        if s_new == s:
            # Generic fallback for any full-page 1 1 1 RG 1 1 1 rg rectangle at 0 0
            s_new = re.sub(
                r"q\s+[\d.\-\s]+cm\s+1\s+1\s+1\s+RG\s+1\s+1\s+1\s+rg\s+/G\d+\s+gs\s+0\s+0\s+\d+(?:\.\d+)?\s+\d+(?:\.\d+)?\s+re\s+f\*?\s*Q",
                "",
                s,
                count=2,
            )
        if s_new != s:
            doc.update_stream(xr, s_new.encode("latin-1"))
    tmp_out = pdf_path.with_suffix(".tmp.pdf")
    doc.save(str(tmp_out), deflate=True)
    doc.close()
    tmp_out.replace(pdf_path)
    return pdf_path


def get_tight_pdf_clip(pdf_doc: pymupdf.Document, pad_pt: float = 1.0) -> pymupdf.Rect:
    """Detect tight artwork bounding box on page 0 (alpha-aware so white dark-theme text is preserved)."""
    page = pdf_doc[0]
    pix = page.get_pixmap(dpi=150, alpha=True)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4)
    if arr[:, :, 3].min() <= 250:
        ink = arr[:, :, 3] > 3
    else:
        ink = np.any(arr[:, :, :3] < 252, axis=2)
    ys, xs = np.where(ink)
    if len(xs) == 0:
        return page.rect
    sx = page.rect.width / pix.width
    sy = page.rect.height / pix.height
    return pymupdf.Rect(
        max(0.0, xs.min() * sx - pad_pt),
        max(0.0, ys.min() * sy - pad_pt),
        min(page.rect.width, (xs.max() + 1) * sx + pad_pt),
        min(page.rect.height, (ys.max() + 1) * sy + pad_pt),
    )


def main() -> None:
    this_dir = Path(__file__).resolve().parent
    vis_dir = this_dir.parent
    shared_dir = vis_dir.parent / "_shared"
    root_dir = find_workspace_root(this_dir)

    mat_path = root_dir / "Database" / "Raw" / "Simulation" / "nearfield-3d" / "nearfield-3d-EEvBroad-11.mat"
    cmap_path = shared_dir / "AssteroidColormap.txt"
    unitcell_svg = root_dir / "Deliverables" / "Visualizations" / "npom-unit-cell" / "src" / "UnitCell_Hex-Sphere_V2.svg"
    unitcell_pdf = root_dir / "Deliverables" / "Visualizations" / "npom-unit-cell" / "out" / "npom-unit-cell-v2.pdf"
    out_dir = vis_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    ensure_unitcell_vector_pdf(unitcell_svg, unitcell_pdf)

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

    sl = slice_twowl_mesh_x0(mat_path, z_max_keep=2100.0)
    bands = extract_air_surface_bands(mat_path, two_wl=True, az_half_deg=15.0)
    y = sl["y"]
    z = sl["z"]
    tris = sl["tris"]
    r_np = float(sl["r_nm"])
    z_center = float(sl["z_center"])
    p_nm = round(float(sl["P_nm"]))
    d_nm = round(float(sl["D_nm"]))
    wl_l_nm = round(float(sl["wl_L"]))
    wl_r_nm = round(float(sl["wl_R"]))
    gap_nm, t_band_nm = 0.055 * r_np, 0.095 * r_np
    z_mir_pad = gap_nm + t_band_nm + 10.0
    z_lo, z_hi = -z_mir_pad, 1120.0

    norm_L = sl["normL"]
    norm_R = sl["normR"]
    ef_two_wl = sl["ef"]

    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    triang = mtri.Triangulation(y, z, tris)

    e_lim = (0.3, 30.0)
    e_ticks = [0.3, 1, 3, 10, 30]
    ef_lim = (1e-2, 1e4)
    ef_ticks = [1e-2, 1e0, 1e2, 1e4]
    ef_tick_labels = ["10$^{-2}$", "1", "10$^{2}$", "10$^{4}$"]

    lines_L = compute_minmax_2d_streamlines(sl, sl["eyL"], sl["ezL"], norm_L, e_lim, z_hi)
    lines_R = compute_minmax_2d_streamlines(sl, sl["eyR"], sl["ezR"], norm_R, e_lim, z_hi)

    white_rgb = (1.0, 1.0, 1.0)
    white_rgba = (*white_rgb, 0.50)
    black_rgb = (0.0, 0.0, 0.0)
    black_rgba = (*black_rgb, 0.50)

    cm_to_in = 1.0 / 2.54
    fig_w_cm = 16.2
    fig_h_cm = 8.9
    fig = plt.figure(figsize=(fig_w_cm * cm_to_in, fig_h_cm * cm_to_in), dpi=300, facecolor="none")

    panel_h = 0.68
    y0 = 0.255
    panel_w = 0.295

    # Panel (a) title host
    ax_a = fig.add_axes([0.008, y0, 0.355, panel_h])
    ax_a.set_facecolor("none")
    ax_a.set_xticks([])
    ax_a.set_yticks([])
    for sp in ax_a.spines.values():
        sp.set_visible(False)
    ax_a.set_title("(a) Simulation Unit Cell", loc="center", fontsize=8.0, fontweight="bold", pad=5.0)

    ax_b = fig.add_axes([0.380, y0, panel_w, panel_h])
    ax_c = fig.add_axes([0.692, y0, panel_w, panel_h])

    # Panel (b): Left half (y <= 0) = E_hat_L (785 nm), Right half (y >= 0) = E_hat_R^rec
    tpc_L = ax_b.tripcolor(
        triang,
        np.log10(np.clip(norm_L, e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
        zorder=1,
    )
    clip_left = Rectangle((float(y.min()), 0.0), -float(y.min()), z_hi, transform=ax_b.transData)
    tpc_L.set_clip_path(clip_left)

    tpc_R = ax_b.tripcolor(
        triang,
        np.log10(np.clip(norm_R, e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
        zorder=1,
    )
    clip_right = Rectangle((0.0, 0.0), float(y.max()), z_hi, transform=ax_b.transData)
    tpc_R.set_clip_path(clip_right)

    draw_streamlines(ax_b, lines_L, color=white_rgba, lw=0.45)
    for coll in ax_b.collections[-1:]:
        coll.set_clip_path(clip_left)
    draw_streamlines(ax_b, lines_R, color=black_rgba, lw=0.45)
    for coll in ax_b.collections[-1:]:
        coll.set_clip_path(clip_right)

    # Split 30-deg E-plane azimuthal surface-charge stripes (sigma_L left, sigma_R right)
    ax_b.add_patch(Circle((0.0, z_center), r_np, facecolor="#000000", edgecolor="none", zorder=3))
    ax_b.add_patch(Rectangle((float(y.min()), -z_mir_pad), float(y.max() - y.min()), z_mir_pad, facecolor="#000000", edgecolor="none", zorder=2))
    q_max = max(
        float(np.max(np.abs(bands["sgL"]))),
        float(np.max(np.abs(bands["sgR"]))),
        float(np.max(np.abs(bands["smL"]))),
        float(np.max(np.abs(bands["smR"]))),
        10.0,
    )
    u_q = lambda v: sig_to_u(v, max_sig=q_max)
    draw_charge_and_ef_overlay(
        ax_b, r_np, z_center, float(sl["P_nm"]), bands, "sgL", "smL", u_q, DIV_DARK_CMAP,
        gap_frac=0.055, band_frac=0.095, half="left", z_mir_pad_override=z_mir_pad,
    )
    draw_charge_and_ef_overlay(
        ax_b, r_np, z_center, float(sl["P_nm"]), bands, "sgR", "smR", u_q, DIV_DARK_CMAP,
        gap_frac=0.055, band_frac=0.095, half="right", z_mir_pad_override=z_mir_pad,
    )

    ax_b.axvline(0.0, color="white", linestyle="--", linewidth=0.50, zorder=6)
    ax_b.axhline(0.0, color="black", linewidth=0.65, zorder=5)
    ax_b.add_patch(Circle((0.0, z_center), r_np, fill=False, edgecolor="black", linewidth=0.75, zorder=5))
    ax_b.set_title("(b) Near-Field Amplitude", loc="center", fontsize=8.0, fontweight="bold", pad=5.0)
    for bx0 in (0.055, 0.565):
        ax_b.add_patch(FancyBboxPatch(
            (bx0, 0.822), 0.380, 0.156,
            boxstyle="round,pad=0.012,rounding_size=0.022",
            transform=ax_b.transAxes,
            facecolor=(0.0, 0.0, 0.0, 0.50),
            edgecolor="none",
            linewidth=0.0,
            zorder=6.5,
        ))
    ax_b.text(0.245, 0.968, "Excitation\nField ($\\widetilde{\\mathbf{E}}_\\mathrm{L}$)", transform=ax_b.transAxes, ha="center", va="top", fontsize=6.4, fontweight="bold", color="white", zorder=7)
    ax_b.text(0.245, 0.870, f"λ$_\\mathrm{{L}}$ = {wl_l_nm} nm", transform=ax_b.transAxes, ha="center", va="top", fontsize=6.4, fontweight="normal", color="white", zorder=7)
    ax_b.text(0.755, 0.968, "Reciprocal\nField ($\\widetilde{\\mathbf{E}}_\\mathrm{R}^{\\mathrm{rec}}$)", transform=ax_b.transAxes, ha="center", va="top", fontsize=6.4, fontweight="bold", color="white", zorder=7)
    ax_b.text(0.755, 0.870, f"λ$_\\mathrm{{R}}$ = {wl_r_nm} nm", transform=ax_b.transAxes, ha="center", va="top", fontsize=6.4, fontweight="normal", color="white", zorder=7)

    # Panel (c): Two-frequency EF = |E_tilde_L . E_tilde_R^rec|^2 / |E_0|^4 + air-side surface EF stripes
    ax_c.tripcolor(
        triang,
        np.log10(np.clip(ef_two_wl, ef_lim[0], ef_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(ef_lim[0]),
        vmax=np.log10(ef_lim[1]),
        rasterized=False,
        zorder=1,
    )
    draw_streamlines(ax_c, lines_L, color=white_rgba, lw=0.42)
    draw_streamlines(ax_c, lines_R, color=black_rgba, lw=0.42)
    draw_charge_and_ef_overlay(
        ax_c, r_np, z_center, float(sl["P_nm"]), bands, "ef_gS", "ef_gM",
        lambda v: ef_to_u(v, ef_lim), cmap,
        gap_frac=0.055, band_frac=0.095, half="full", z_mir_pad_override=z_mir_pad,
    )
    ax_c.axhline(0.0, color="black", linewidth=0.65, zorder=5)
    ax_c.add_patch(Circle((0.0, z_center), r_np, fill=False, edgecolor="black", linewidth=0.75, zorder=5))
    ax_c.set_title("(c) Enhancement Factor", loc="center", fontsize=8.0, fontweight="bold", pad=5.0)
    ax_c.text(
        0.5,
        0.968,
        "EF = $|\\widetilde{\\mathbf{E}}_\\mathrm{L} \\cdot \\widetilde{\\mathbf{E}}_\\mathrm{R}^{\\mathrm{rec}}|^2 / |E_0|^4$",
        transform=ax_c.transAxes,
        ha="center",
        va="top",
        fontsize=6.5,
        fontweight="normal",
        color="white",
        bbox=dict(boxstyle="round,pad=0.20", facecolor=(0.0, 0.0, 0.0, 0.50), edgecolor="none"),
        zorder=7,
    )

    for ax in [ax_b, ax_c]:
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(y.min(), y.max())
        ax.set_ylim(z_lo, z_hi)
        ax.tick_params(axis="y", which="both", length=3.0, width=0.50, colors="black", labelleft=False)
        ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)
        add_dim_arrows(ax, float(y.min()), float(y.max()), r_np, d_nm, p_nm)

    # Resolve exact rendered edges of (b) and (c) after aspect="equal"
    fig.canvas.draw()
    pos_b = ax_b.get_position()
    pos_c = ax_c.get_position()
    cbar_h = 0.023
    cbar_y = pos_b.y0 - 0.140
    tot_w = pos_c.x1 - pos_b.x0
    w_bar = tot_w * 0.30
    gap_bar = (tot_w - 3 * w_bar) / 2.0

    cax_e = fig.add_axes([pos_b.x0, cbar_y, w_bar, cbar_h])
    cax_q = fig.add_axes([pos_b.x0 + w_bar + gap_bar, cbar_y, w_bar, cbar_h])
    cax_ef = fig.add_axes([pos_b.x0 + 2 * (w_bar + gap_bar), cbar_y, w_bar, cbar_h])

    # Colorbar 1: |E_hat|
    sm_e = ScalarMappable(norm=Normalize(vmin=np.log10(e_lim[0]), vmax=np.log10(e_lim[1])), cmap=cmap)
    sm_e.set_array([])
    cb_e = fig.colorbar(sm_e, cax=cax_e, orientation="horizontal")
    cb_e.set_ticks(np.log10(e_ticks))
    cb_e.set_ticklabels([f"{t:g}" for t in e_ticks])
    cb_e.ax.tick_params(labelsize=6.6, direction="in", length=2.6, width=0.50, colors="black", pad=2.0)
    cb_e.outline.set_linewidth(0.50)
    cb_e.set_label("$|\\widetilde{\\mathbf{E}}| / |E_0|$", fontsize=7.6, fontweight="normal", labelpad=2.0)

    # Colorbar 2: Surface Charge sigma_s (a.u.)
    q_ticks, q_labels = charge_cbar_ticks(q_max)
    sm_q = ScalarMappable(norm=Normalize(vmin=-1.0, vmax=1.0), cmap=DIV_DARK_CMAP)
    sm_q.set_array([])
    cb_q = fig.colorbar(sm_q, cax=cax_q, orientation="horizontal")
    cb_q.set_ticks(q_ticks)
    cb_q.set_ticklabels(q_labels)
    cb_q.ax.tick_params(labelsize=6.6, direction="in", length=2.6, width=0.50, colors="black", pad=2.0)
    cb_q.outline.set_linewidth(0.50)
    cb_q.set_label("Surface Charge $\\sigma_s$ (a.u.)", fontsize=7.4, fontweight="normal", labelpad=2.0)

    # Colorbar 3: EF for (c)
    sm_ef = ScalarMappable(norm=Normalize(vmin=np.log10(ef_lim[0]), vmax=np.log10(ef_lim[1])), cmap=cmap)
    sm_ef.set_array([])
    cb_ef = fig.colorbar(sm_ef, cax=cax_ef, orientation="horizontal")
    cb_ef.set_ticks(np.log10(ef_ticks))
    cb_ef.set_ticklabels(ef_tick_labels)
    cb_ef.ax.tick_params(labelsize=6.6, direction="in", length=2.6, width=0.50, colors="black", pad=2.0)
    cb_ef.outline.set_linewidth(0.50)
    cb_ef.set_label("EF($\\mathbf{r}$; ω$_\\mathrm{L}$, ω$_\\mathrm{R}$)", fontsize=7.6, fontweight="normal", labelpad=2.0)

    # Legend placed in empty space at bottom-right below panel (a)
    leg_handles = [
        Line2D([0], [0], color=white_rgb, lw=1.0, label="$\\widetilde{\\mathbf{E}}_\\mathrm{L}$"),
        Line2D([0], [0], color=black_rgb, lw=1.0, label="$\\widetilde{\\mathbf{E}}_\\mathrm{R}^{\\mathrm{rec}}$"),
    ]
    leg = fig.legend(
        handles=leg_handles,
        title="Streamlines",
        title_fontsize=6.4,
        loc="lower right",
        bbox_to_anchor=(0.358, 0.028),
        frameon=True,
        facecolor="black",
        framealpha=0.50,
        edgecolor="none",
        fontsize=6.4,
        handlelength=1.0,
        borderpad=0.30,
        labelspacing=0.20,
    )
    leg.get_frame().set_linewidth(0.0)
    leg.get_title().set_color("white")
    leg.get_title().set_fontweight("bold")
    leg_texts = leg.get_texts()
    leg_texts[0].set_color("white")
    leg_texts[0].set_fontweight("bold")
    leg_texts[1].set_color("black")
    leg_texts[1].set_fontweight("bold")

    # Export Matplotlib canvas to in-memory vector PDF, then stamp tight-cropped vector UnitCell PDF
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", facecolor="none", edgecolor="none")

    base_doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    uc_doc = pymupdf.open(str(unitcell_pdf))
    tight_clip = get_tight_pdf_clip(uc_doc, pad_pt=1.0)
    page = base_doc[0]
    pw, ph = page.rect.width, page.rect.height

    # Exact top of plots (pos_b.y1) down to exact bottom of P=### callouts (~0.972*ph)
    y_top_pdf = (1.0 - pos_b.y1) * ph
    y_bot_pdf = 0.968 * ph
    target_h = y_bot_pdf - y_top_pdf
    target_w = target_h * (tight_clip.width / tight_clip.height)
    # Center horizontally inside slot (a) [0.008*pw .. pos_b.x0 - 0.025*pw]
    slot_x0 = 0.008 * pw
    slot_x1 = (pos_b.x0 - 0.025) * pw
    x_left = slot_x0 + max(0.0, 0.5 * ((slot_x1 - slot_x0) - target_w))
    target_rect = pymupdf.Rect(x_left, y_top_pdf, min(slot_x1, x_left + target_w), y_bot_pdf)
    page.show_pdf_page(target_rect, uc_doc, 0, clip=tight_clip, keep_proportion=True, overlay=False)

    pdf_path = out_dir / "unitcell-nearfield-ef.pdf"
    png_path = out_dir / "unitcell-nearfield-ef.png"
    for attempt in range(6):
        try:
            base_doc.save(str(pdf_path), deflate=True)
            pix = page.get_pixmap(dpi=300, alpha=True)
            pix.save(str(png_path))
            break
        except OSError:
            if attempt == 5:
                raise
            time.sleep(0.5 * (attempt + 1))

    base_doc.close()
    uc_doc.close()
    print(f"[nearfield-2d] Exported: {pdf_path} & {png_path}")

    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(shared_dir))
        from dark_theme import apply_dark_theme_to_figure

        dark_svg = unitcell_svg.with_name("UnitCell_Hex-Sphere_V2-Dark.svg")
        dark_uc_pdf = unitcell_pdf.with_name("npom-unit-cell-v2-dark.pdf")
        if dark_uc_pdf.is_file():
            dark_uc_pdf.unlink()
        ensure_unitcell_vector_pdf(dark_svg, dark_uc_pdf)

        apply_dark_theme_to_figure(fig)
        leg.get_frame().set_facecolor((1.0, 1.0, 1.0, 0.50))
        leg.get_frame().set_edgecolor("none")
        leg.get_frame().set_linewidth(0.0)
        leg.get_title().set_color("white")
        leg_texts[0].set_color("white")
        leg_texts[1].set_color("black")
        leg.legend_handles[0].set_color(white_rgb)
        leg.legend_handles[1].set_color(black_rgb)
        buf_d = io.BytesIO()
        fig.savefig(buf_d, format="pdf", facecolor="none", edgecolor="none")
        d_doc = pymupdf.open(stream=buf_d.getvalue(), filetype="pdf")
        d_uc = pymupdf.open(str(dark_uc_pdf))
        d_page = d_doc[0]
        d_page.show_pdf_page(target_rect, d_uc, 0, clip=tight_clip, keep_proportion=True, overlay=False)

        dark_dir = out_dir / "dark"
        dark_dir.mkdir(parents=True, exist_ok=True)
        d_pdf_out = dark_dir / "unitcell-nearfield-ef.pdf"
        d_png_out = dark_dir / "unitcell-nearfield-ef.png"
        d_doc.save(str(d_pdf_out), deflate=True)
        d_page.get_pixmap(dpi=300, alpha=True).save(str(d_png_out))
        d_doc.close()
        d_uc.close()
        print(f"[nearfield-2d] Exported dark: {d_pdf_out} & {d_png_out}")

    plt.close(fig)


if __name__ == "__main__":
    main()
