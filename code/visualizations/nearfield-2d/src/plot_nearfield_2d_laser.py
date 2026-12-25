"""
Generate vector Gouraud-shaded 2D near-field plot (|E|/|E0| + electric-field streamlines)
at lambda_L = 785 nm from Database/Raw/Simulation/nearfield-2d-test.vtu.

Exports pure-vector PDF (PDF ShadingType 4 Gouraud triangle mesh) and 300 DPI PNG
to Deliverables/Visualizations/nearfield-2d/out/nearfield-2d-laser.{pdf,png}.
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


def find_workspace_root(start: Path) -> Path:
    cur = start.resolve()
    for _ in range(8):
        if (cur / "Database").is_dir() and (cur / "Deliverables").is_dir():
            return cur
        cur = cur.parent
    raise FileNotFoundError("Could not locate WP01 Design workspace root.")


def register_fira_fonts() -> None:
    local_fonts = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
    for fname in [
        "FiraSans-Regular.ttf",
        "FiraSans-Bold.ttf",
        "FiraSans-Italic.ttf",
        "FiraMath-Regular.otf",
        "FiraMath-Bold.otf",
    ]:
        fpath = local_fonts / fname
        if fpath.is_file():
            fm.fontManager.addfont(str(fpath))


def load_assteroid_cmap(cmap_path: Path, n_colors: int = 256) -> LinearSegmentedColormap:
    nodes = np.loadtxt(cmap_path, comments="%")[:, :3]
    return LinearSegmentedColormap.from_list("assteroid", nodes, N=n_colors)


def read_comsol_vtu_2d(vtu_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    tree = ET.parse(vtu_path)
    piece = tree.getroot().find(".//Piece")
    if piece is None:
        raise ValueError(f"No <Piece> found in {vtu_path}")

    pts = np.fromstring(piece.find("./Points/DataArray").text, sep=" ").reshape(-1, 3)
    conn = np.fromstring(piece.find('./Cells/DataArray[@Name="connectivity"]').text, sep=" ", dtype=int)
    tris = conn.reshape(-1, 3)

    fields: dict[str, np.ndarray] = {}
    for da in piece.findall("./PointData/DataArray"):
        name = da.attrib["Name"]
        fields[name] = np.fromstring(da.text, sep=" ")

    return pts[:, 1], pts[:, 2], tris, fields


def smooth_air_vector_field(
    yg: np.ndarray,
    zg: np.ndarray,
    ey: np.ndarray,
    ez: np.ndarray,
    r_mask: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Mask nanoparticle interior and lightly smooth far-field air vector components."""
    r = np.hypot(yg, zg)
    inside = r <= r_mask
    ey_out = ey.copy()
    ez_out = ez.copy()
    ey_out[inside] = np.nan
    ez_out[inside] = np.nan

    try:
        from scipy.ndimage import gaussian_filter
        air = (~inside & np.isfinite(ey_out) & np.isfinite(ez_out)).astype(float)
        den = gaussian_filter(air, sigma=2.0, mode="nearest")
        # Keep near-gap region (r <= r_mask + 25 nm) unblurred so 5 nm gap field stays sharp
        far_air = (air > 0) & (r > r_mask + 25.0) & (den > 1e-6)
        ey_num = gaussian_filter(np.where(air > 0, ey_out, 0.0), sigma=2.0, mode="nearest")
        ez_num = gaussian_filter(np.where(air > 0, ez_out, 0.0), sigma=2.0, mode="nearest")
        ey_out[far_air] = ey_num[far_air] / den[far_air]
        ez_out[far_air] = ez_num[far_air] / den[far_air]
    except ImportError:
        pass

    emag = np.hypot(ey_out, ez_out)
    with np.errstate(divide="ignore", invalid="ignore"):
        uy = ey_out / np.maximum(emag, 1e-12)
        vz = ez_out / np.maximum(emag, 1e-12)
    uy[inside] = np.nan
    vz[inside] = np.nan
    return uy, vz


def main() -> None:
    import argparse

    this_dir = Path(__file__).resolve().parent
    vis_dir = this_dir.parent
    shared_dir = vis_dir.parent / "_shared"
    root_dir = find_workspace_root(this_dir)

    parser = argparse.ArgumentParser(description="Export pure-vector Gouraud 2D near-field figure.")
    parser.add_argument("--vtu", type=Path, default=root_dir / "Database" / "Raw" / "Simulation" / "nearfield-2d-test.vtu")
    parser.add_argument("--out-dir", type=Path, default=vis_dir / "out")
    parser.add_argument("--cmin", type=float, default=0.3)
    parser.add_argument("--cmax", type=float, default=75.0)
    parser.add_argument("--density", type=float, default=2.0)
    parser.add_argument("--wl", type=int, default=785)
    parser.add_argument("--mode", type=str, default="1|1")
    args = parser.parse_args()

    vtu_path = args.vtu
    cmap_path = shared_dir / "AssteroidColormap.txt"
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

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
        "axes.linewidth": 0.65,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
    })

    y, z, tris, fields = read_comsol_vtu_2d(vtu_path)
    norm_wl = fields[f"Electric_field_norm_@_lambda0={args.wl}_real"]
    ey_wl = fields[f"Electric_field,_y-component_@_lambda0={args.wl}_real"]
    ez_wl = fields[f"Electric_field,_z-component_@_lambda0={args.wl}_real"]

    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    c_lim = (args.cmin, args.cmax)
    ticks = [0.3, 1, 3, 10, 30, 75]
    ticks = [t for t in ticks if c_lim[0] <= t <= c_lim[1]]
    if not ticks:
        ticks = [c_lim[0], c_lim[1]]
    log_norm = np.log10(np.clip(norm_wl, c_lim[0], c_lim[1]))

    triang = mtri.Triangulation(y, z, tris)
    r_np = abs(float(z.min())) - 5.0

    # Regular grid for evenly-spaced air-domain streamlines (use air-domain vertices to avoid
    # duplicate metal-air boundary vertices in COMSOL VTU)
    from scipy.interpolate import griddata
    air_pts = np.hypot(y, z) >= r_np - 0.1
    pts_air = np.column_stack([y[air_pts], z[air_pts]])
    yg_1d = np.linspace(y.min(), y.max(), 480)
    zg_1d = np.linspace(z.min(), z.max(), 960)
    Yg, Zg = np.meshgrid(yg_1d, zg_1d)
    ey_interp = griddata(pts_air, ey_wl[air_pts], (Yg, Zg), method="linear")
    ez_interp = griddata(pts_air, ez_wl[air_pts], (Yg, Zg), method="linear")
    Uy, Vz = smooth_air_vector_field(Yg, Zg, ey_interp, ez_interp, r_mask=r_np)

    # ACS single-column width: 8.4 cm x 13.8 cm
    cm_to_in = 1.0 / 2.54
    fig, ax = plt.subplots(figsize=(8.4 * cm_to_in, 13.8 * cm_to_in), dpi=300, facecolor="white")
    ax.set_facecolor("white")

    tpc = ax.tripcolor(
        triang,
        log_norm,
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(c_lim[0]),
        vmax=np.log10(c_lim[1]),
        rasterized=False,
    )

    ax.streamplot(
        yg_1d,
        zg_1d,
        Uy,
        Vz,
        density=args.density,
        color=(1.0, 1.0, 1.0, 0.5),
        linewidth=0.45,
        arrowstyle="-",
        broken_streamlines=True,
        zorder=3,
    )

    # Dedicated gap/hotspot streamlines seeded along the mirror surface
    gap_y = np.linspace(-160.0, 160.0, 17)
    gap_z = np.full_like(gap_y, float(z.min()) + 1.5)
    ax.streamplot(
        yg_1d,
        zg_1d,
        Uy,
        Vz,
        start_points=np.column_stack([gap_y, gap_z]),
        density=5.0,
        minlength=0.005,
        color=(1.0, 1.0, 1.0, 0.5),
        linewidth=0.45,
        arrowstyle="-",
        broken_streamlines=False,
        zorder=3,
    )

    np_circle = plt.Circle((0.0, 0.0), r_np, fill=False, edgecolor="black", linewidth=0.8, zorder=4)
    ax.add_patch(np_circle)

    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(y.min(), y.max())
    ax.set_ylim(z.min(), z.max())
    ax.tick_params(axis="y", which="both", length=3.2, width=0.65, colors="black")
    ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)

    ax.set_ylabel("z (nm)", fontsize=8.0, fontweight="bold", color="black")
    ax.set_title(args.mode, fontsize=9.0, fontweight="bold", color="black", pad=6.0)

    # Wavelength label inside plot in white (centered)
    ax.text(
        0.5,
        0.965,
        f"λ$_\\mathrm{{L}}$ = {args.wl} nm",
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=8.0,
        fontweight="bold",
        color="white",
        zorder=5,
    )

    # Dimension indicators under the horizontal axis: <- D = ## nm -> and <--- P = ## nm --->
    p_nm = round(float(y.max() - y.min()))
    d_nm = round(2.0 * r_np)
    x_trans = ax.get_xaxis_transform()

    # Witness ticks and double-headed arrow for D
    y_d = -0.042
    for x_pos in (-r_np, r_np):
        ax.plot([x_pos, x_pos], [-0.008, y_d - 0.015], transform=x_trans, color="black", lw=0.6, clip_on=False)
    ax.annotate(
        "",
        xy=(r_np, y_d),
        xytext=(-r_np, y_d),
        xycoords=x_trans,
        textcoords=x_trans,
        arrowprops=dict(arrowstyle="<->", color="black", lw=0.75, shrinkA=0, shrinkB=0, mutation_scale=7),
        annotation_clip=False,
    )
    ax.text(
        0.0,
        y_d,
        f"D = {d_nm} nm",
        transform=x_trans,
        ha="center",
        va="center",
        fontsize=7.0,
        fontweight="bold",
        color="black",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.2),
        clip_on=False,
    )

    # Witness ticks and double-headed arrow for P
    y_p = -0.084
    for x_pos in (float(y.min()), float(y.max())):
        ax.plot([x_pos, x_pos], [-0.008, y_p - 0.012], transform=x_trans, color="black", lw=0.6, clip_on=False)
    ax.annotate(
        "",
        xy=(float(y.max()), y_p),
        xytext=(float(y.min()), y_p),
        xycoords=x_trans,
        textcoords=x_trans,
        arrowprops=dict(arrowstyle="<->", color="black", lw=0.75, shrinkA=0, shrinkB=0, mutation_scale=7),
        annotation_clip=False,
    )
    ax.text(
        0.0,
        y_p,
        f"P = {p_nm} nm",
        transform=x_trans,
        ha="center",
        va="center",
        fontsize=7.0,
        fontweight="bold",
        color="black",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.5),
        clip_on=False,
    )

    cbar = fig.colorbar(tpc, ax=ax, fraction=0.06, pad=0.04)
    cbar.set_ticks(np.log10(ticks))
    cbar.set_ticklabels([f"{t:g}" for t in ticks])
    cbar.ax.tick_params(labelsize=7.0, direction="in", length=3.0, width=0.65, colors="black")
    cbar.outline.set_linewidth(0.65)
    cbar.outline.set_edgecolor("black")
    cbar.set_label("|E| / |E$_0$|", fontsize=8.0, fontweight="bold", color="black", labelpad=5.0)

    fig.tight_layout(pad=0.6)

    import time

    pdf_path = out_dir / "nearfield-2d-laser.pdf"
    png_path = out_dir / "nearfield-2d-laser.png"
    for path, fmt, extra in [
        (pdf_path, "pdf", {}),
        (png_path, "png", {"dpi": 300}),
    ]:
        for attempt in range(6):
            try:
                fig.savefig(path, format=fmt, facecolor="white", bbox_inches="tight", **extra)
                break
            except OSError:
                if attempt == 5:
                    raise
                time.sleep(0.5 * (attempt + 1))
    plt.close(fig)

    print(f"[nearfield-2d] Exported pure-vector Gouraud PDF: {pdf_path}")
    print(f"[nearfield-2d] Exported 300 DPI PNG: {png_path}")


if __name__ == "__main__":
    main()
