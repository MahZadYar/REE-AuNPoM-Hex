"""
Generate the 3-panel two-frequency reciprocity near-field figure for mode 2|3:
  (a) Pump field |E_L| / |E_0| at lambda_L = 785 nm (white E_L streamlines)
  (b) Reciprocal Stokes field |E_R^rec| / |E_0| at lambda_R = 1100 nm (black E_R streamlines)
  (c) Two-frequency local EF(r; 785 nm, 1100 nm) = |E_L . E_R^rec|^2 / |E_0|^4
      overlaid with both E_L (white) and E_R^rec (black) streamlines.

Exports pure-vector Gouraud PDF (/ShadingType 4) and 300 DPI PNG to
Deliverables/Visualizations/nearfield-2d/out/nearfield-2d-23-reciprocity.{pdf,png}.
"""

from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.cm import ScalarMappable
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D
import numpy as np
from scipy.interpolate import RegularGridInterpolator, griddata
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree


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


def read_two_wl_vtu(vtu_path: Path, wl_l: int = 785, wl_r: int = 1100) -> dict[str, np.ndarray]:
    tree = ET.parse(vtu_path)
    piece = tree.getroot().find(".//Piece")
    if piece is None:
        raise ValueError(f"No <Piece> found in {vtu_path}")

    pts = np.fromstring(piece.find("./Points/DataArray").text, sep=" ").reshape(-1, 3)
    conn = np.fromstring(piece.find('./Cells/DataArray[@Name="connectivity"]').text, sep=" ", dtype=int)
    tris = conn.reshape(-1, 3)

    f = {da.attrib["Name"]: np.fromstring(da.text, sep=" ") for da in piece.findall("./PointData/DataArray")}

    def vec_complex(wl: int) -> np.ndarray:
        return np.column_stack([
            f[f"Electric_field,_x-component_@_lambda0={wl}_real"] + 1j * f[f"Electric_field,_x-component_@_lambda0={wl}_imag"],
            f[f"Electric_field,_y-component_@_lambda0={wl}_real"] + 1j * f[f"Electric_field,_y-component_@_lambda0={wl}_imag"],
            f[f"Electric_field,_z-component_@_lambda0={wl}_real"] + 1j * f[f"Electric_field,_z-component_@_lambda0={wl}_imag"],
        ])

    return {
        "y": pts[:, 1],
        "z_raw": pts[:, 2],
        "tris": tris,
        "norm_L": f[f"Electric_field_norm_@_lambda0={wl_l}_real"],
        "norm_R": f[f"Electric_field_norm_@_lambda0={wl_r}_real"],
        "E_L": vec_complex(wl_l),
        "E_R": vec_complex(wl_r),
    }


def smooth_air_vector_field(
    yg: np.ndarray,
    zg: np.ndarray,
    ey: np.ndarray,
    ez: np.ndarray,
    r_mask: float,
    z_center: float,
) -> tuple[np.ndarray, np.ndarray]:
    r = np.hypot(yg, zg - z_center)
    inside = r <= r_mask
    ey_out = ey.copy()
    ez_out = ez.copy()
    ey_out[inside] = np.nan
    ez_out[inside] = np.nan

    air = (~inside & np.isfinite(ey_out) & np.isfinite(ez_out)).astype(float)
    den = gaussian_filter(air, sigma=2.0, mode="nearest")
    far_air = (air > 0) & (r > r_mask + 25.0) & (den > 1e-6)
    ey_num = gaussian_filter(np.where(air > 0, ey_out, 0.0), sigma=2.0, mode="nearest")
    ez_num = gaussian_filter(np.where(air > 0, ez_out, 0.0), sigma=2.0, mode="nearest")
    ey_out[far_air] = ey_num[far_air] / den[far_air]
    ez_out[far_air] = ez_num[far_air] / den[far_air]

    emag = np.hypot(ey_out, ez_out)
    with np.errstate(divide="ignore", invalid="ignore"):
        uy = ey_out / np.maximum(emag, 1e-12)
        vz = ez_out / np.maximum(emag, 1e-12)
    uy[inside] = np.nan
    vz[inside] = np.nan
    return uy, vz


def build_air_streamlines(
    y: np.ndarray,
    z: np.ndarray,
    ey: np.ndarray,
    ez: np.ndarray,
    norm_e: np.ndarray,
    r_np: float,
    z_center: float,
    yg_1d: np.ndarray,
    zg_1d: np.ndarray,
    e_lim: tuple[float, float] = (0.3, 75.0),
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    Yg, Zg = np.meshgrid(yg_1d, zg_1d)
    air_pts = np.hypot(y, z - z_center) >= r_np - 0.1
    pts_air = np.column_stack([y[air_pts], z[air_pts]])
    ey_interp = griddata(pts_air, ey[air_pts], (Yg, Zg), method="linear")
    ez_interp = griddata(pts_air, ez[air_pts], (Yg, Zg), method="linear")
    norm_interp = griddata(pts_air, norm_e[air_pts], (Yg, Zg), method="linear")
    uy, vz = smooth_air_vector_field(Yg, Zg, ey_interp, ez_interp, r_mask=r_np, z_center=z_center)

    log_e = np.log10(np.clip(np.nan_to_num(norm_interp, nan=e_lim[0]), e_lim[0], e_lim[1]))
    t_grid = np.clip((log_e - np.log10(e_lim[0])) / (np.log10(e_lim[1]) - np.log10(e_lim[0])), 0.0, 1.0)
    return uy, vz, t_grid


def compute_magnitude_streamlines(
    yg_1d: np.ndarray,
    zg_1d: np.ndarray,
    Uy: np.ndarray,
    Vz: np.ndarray,
    t_grid: np.ndarray,
    r_np: float,
    z_center: float,
    d_min: float = 22.0,
    d_max: float = 155.0,
    ds: float = 8.0,
    max_steps: int = 350,
    gamma: float = 0.85,
) -> list[np.ndarray]:
    """COMSOL-style magnitude-controlled streamline placement (variable separation d_sep(log|E|))."""
    y_min, y_max = float(yg_1d[0]), float(yg_1d[-1])
    z_min, z_max = float(zg_1d[0]), float(zg_1d[-1])

    # Interpolators expect (z, y) indexing matching meshgrid(yg_1d, zg_1d)
    uy_fn = RegularGridInterpolator((zg_1d, yg_1d), np.nan_to_num(Uy, nan=0.0), bounds_error=False, fill_value=0.0)
    vz_fn = RegularGridInterpolator((zg_1d, yg_1d), np.nan_to_num(Vz, nan=0.0), bounds_error=False, fill_value=0.0)
    t_fn = RegularGridInterpolator((zg_1d, yg_1d), t_grid, bounds_error=False, fill_value=0.0)

    def d_sep_at(yy: float, zz: float) -> float:
        t = float(t_fn([[zz, yy]])[0])
        return d_max - (d_max - d_min) * (t ** gamma)

    # Candidate seeds: dense air grid + mirror surface + nanoparticle perimeter, sorted by highest log|E|
    sy = np.linspace(y_min + 6.0, y_max - 6.0, 140)
    sz = np.linspace(z_min + 6.0, z_max - 6.0, 260)
    SY, SZ = np.meshgrid(sy, sz)
    cand_y = SY.ravel()
    cand_z = SZ.ravel()

    mirror_y = np.linspace(y_min + 5.0, y_max - 5.0, 120)
    mirror_z = np.full_like(mirror_y, z_min + 2.0)
    theta_np = np.linspace(0.0, 2.0 * np.pi, 120, endpoint=False)
    np_y = (r_np + 2.5) * np.cos(theta_np)
    np_z = z_center + (r_np + 2.5) * np.sin(theta_np)

    all_y = np.concatenate([mirror_y, np_y, cand_y])
    all_z = np.concatenate([mirror_z, np_z, cand_z])
    valid = (
        (all_y >= y_min + 2.0) & (all_y <= y_max - 2.0)
        & (all_z >= z_min + 1.5) & (all_z <= z_max - 2.0)
        & (np.hypot(all_y, all_z - z_center) > r_np + 1.5)
    )
    all_y, all_z = all_y[valid], all_z[valid]
    t_vals = t_fn(np.column_stack([all_z, all_y]))
    order = np.argsort(t_vals)[::-1]  # Seed highest-|E| regions first

    # Spatial hash grid for O(1) proximity checks (cell size = d_max)
    cell_sz = d_max
    grid_buckets: dict[tuple[int, int], list[tuple[float, float]]] = {}

    def too_close(yy: float, zz: float, thresh: float, self_pts: list[tuple[float, float]] | None = None) -> bool:
        t2 = thresh * thresh
        cx = int(np.floor(yy / cell_sz))
        cz = int(np.floor(zz / cell_sz))
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for px, pz in grid_buckets.get((cx + dx, cz + dz), ()):
                    if (yy - px) ** 2 + (zz - pz) ** 2 < t2:
                        return True
        if self_pts is not None and len(self_pts) > 8:
            # Stop closed vortices after one clean loop
            for px, pz in self_pts[:-8]:
                if (yy - px) ** 2 + (zz - pz) ** 2 < (0.65 * thresh) ** 2:
                    return True
        return False

    def integrate_dir(y0: float, z0: float, sign: float) -> list[tuple[float, float]]:
        pts_line: list[tuple[float, float]] = [(y0, z0)]
        yy, zz = y0, z0
        for _ in range(max_steps):
            u1 = float(uy_fn([[zz, yy]])[0]) * sign
            v1 = float(vz_fn([[zz, yy]])[0]) * sign
            m1 = np.hypot(u1, v1)
            if m1 < 1e-3:
                break
            u1 /= m1
            v1 /= m1
            ym = yy + 0.5 * ds * u1
            zm = zz + 0.5 * ds * v1
            if not (y_min <= ym <= y_max and z_min <= zm <= z_max) or np.hypot(ym, zm - z_center) <= r_np:
                break
            u2 = float(uy_fn([[zm, ym]])[0]) * sign
            v2 = float(vz_fn([[zm, ym]])[0]) * sign
            m2 = np.hypot(u2, v2)
            if m2 < 1e-3:
                break
            yn = yy + ds * (u2 / m2)
            zn = zz + ds * (v2 / m2)
            if not (y_min <= yn <= y_max and z_min <= zn <= z_max) or np.hypot(yn, zn - z_center) <= r_np:
                break
            d_loc = d_sep_at(yn, zn)
            if too_close(yn, zn, 0.55 * d_loc, pts_line):
                break
            pts_line.append((yn, zn))
            yy, zz = yn, zn
        return pts_line

    lines: list[np.ndarray] = []
    for idx in order:
        y0, z0 = float(all_y[idx]), float(all_z[idx])
        d0 = d_sep_at(y0, z0)
        if too_close(y0, z0, d0):
            continue
        fwd = integrate_dir(y0, z0, +1.0)
        bwd = integrate_dir(y0, z0, -1.0)
        full = bwd[::-1][:-1] + fwd
        if len(full) < 4:
            continue
        arr = np.asarray(full, dtype=float)
        lines.append(arr)
        # Register every 2nd sample point into spatial hash
        for px, pz in full[::2]:
            cx = int(np.floor(px / cell_sz))
            cz = int(np.floor(pz / cell_sz))
            grid_buckets.setdefault((cx, cz), []).append((px, pz))

    return lines


def draw_streamlines(
    ax: plt.Axes,
    lines: list[np.ndarray],
    color: tuple[float, float, float, float],
    lw: float = 0.45,
) -> None:
    if lines:
        lc = LineCollection(lines, colors=[color], linewidths=lw, capstyle="round", joinstyle="round", zorder=3)
        ax.add_collection(lc)


def add_dim_arrows(ax: plt.Axes, y_min: float, y_max: float, r_np: float, d_nm: int, p_nm: int) -> None:
    x_trans = ax.get_xaxis_transform()
    y_d = -0.045
    y_p = -0.095
    for x_pos in (-r_np, r_np):
        ax.plot([x_pos, x_pos], [-0.008, y_d - 0.014], transform=x_trans, color="black", lw=0.50, clip_on=False)
    ax.annotate(
        "",
        xy=(r_np, y_d),
        xytext=(-r_np, y_d),
        xycoords=x_trans,
        textcoords=x_trans,
        arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6.5),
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
        fontweight="normal",
        color="black",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.0),
        clip_on=False,
    )

    for x_pos in (y_min, y_max):
        ax.plot([x_pos, x_pos], [-0.008, y_p - 0.012], transform=x_trans, color="black", lw=0.50, clip_on=False)
    ax.annotate(
        "",
        xy=(y_max, y_p),
        xytext=(y_min, y_p),
        xycoords=x_trans,
        textcoords=x_trans,
        arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6.5),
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
        fontweight="normal",
        color="black",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.2),
        clip_on=False,
    )


def save_with_retry(fig: plt.Figure, out_dir: Path, base_name: str) -> None:
    pdf_path = out_dir / f"{base_name}.pdf"
    png_path = out_dir / f"{base_name}.png"
    for path, fmt, extra in [
        (pdf_path, "pdf", {}),
        (png_path, "png", {"dpi": 300}),
    ]:
        for attempt in range(6):
            try:
                fig.savefig(path, format=fmt, facecolor="none", edgecolor="none", bbox_inches="tight", **extra)
                break
            except OSError:
                if attempt == 5:
                    raise
                time.sleep(0.5 * (attempt + 1))

    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        shared_dir = out_dir.parents[1] / "_shared"
        if str(shared_dir) not in sys.path:
            sys.path.insert(0, str(shared_dir))
        from dark_theme import export_dark_variant
        export_dark_variant(fig, out_dir, base_name, dpi=300, bbox_inches="tight")


def main() -> None:
    this_dir = Path(__file__).resolve().parent
    vis_dir = this_dir.parent
    shared_dir = vis_dir.parent / "_shared"
    root_dir = find_workspace_root(this_dir)

    vtu_path = root_dir / "Database" / "Raw" / "Simulation" / "nearfield-2d" / "nearfield-2d-23-l.vtu"
    cmap_path = shared_dir / "AssteroidColormap.txt"
    out_dir = vis_dir / "out"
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

    data = read_two_wl_vtu(vtu_path, wl_l=785, wl_r=1100)
    y = data["y"]
    z_raw = data["z_raw"]
    tris = data["tris"]
    r_np = abs(float(z_raw.min())) - 5.0
    z = z_raw - float(z_raw.min())
    z_center = r_np + 5.0
    p_nm = round(float(y.max() - y.min()))
    d_nm = round(2.0 * r_np)
    z_lo, z_hi = 0.0, float(z.max())

    EL = data["E_L"]
    ER = data["E_R"]
    # Pointwise two-frequency Lorentz-reciprocity Enhancement Factor (|E_0| = 1 V/m)
    ef_two_wl = np.abs(np.sum(EL * ER, axis=1)) ** 2

    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    triang = mtri.Triangulation(y, z, tris)

    e_lim = (0.3, 30.0)
    yg_1d = np.linspace(y.min(), y.max(), 400)
    zg_1d = np.linspace(z_lo, z_hi, 800)
    Uy_L, Vz_L, t_L = build_air_streamlines(y, z, EL[:, 1].real, EL[:, 2].real, data["norm_L"], r_np, z_center, yg_1d, zg_1d, e_lim=e_lim)
    Uy_R, Vz_R, t_R = build_air_streamlines(y, z, ER[:, 1].real, ER[:, 2].real, data["norm_R"], r_np, z_center, yg_1d, zg_1d, e_lim=e_lim)

    lines_L = compute_magnitude_streamlines(yg_1d, zg_1d, Uy_L, Vz_L, t_L, r_np, z_center, d_min=1.0, d_max=50.0, ds=2.0, max_steps=1000)
    lines_R = compute_magnitude_streamlines(yg_1d, zg_1d, Uy_R, Vz_R, t_R, r_np, z_center, d_min=1.0, d_max=50.0, ds=2.0, max_steps=1000)

    e_ticks = [0.3, 1, 3, 10, 30]
    ef_lim = (1e-2, 1e4)
    ef_ticks = [1e-2, 1e-1, 1e0, 1e1, 1e2, 1e3, 1e4]
    ef_tick_labels = ["10$^{-2}$", "10$^{-1}$", "10$^{0}$", "10$^{1}$", "10$^{2}$", "10$^{3}$", "10$^{4}$"]

    cm_to_in = 1.0 / 2.54
    fig_w_cm = 17.8
    fig_h_cm = 9.8
    fig = plt.figure(figsize=(fig_w_cm * cm_to_in, fig_h_cm * cm_to_in), dpi=300, facecolor="none")

    # Manual precise axes positioning: [panel a] [panel b] [cbar E]   [panel c] [cbar EF]
    panel_w = 0.215
    panel_h = 0.76
    y0 = 0.145
    ax_a = fig.add_axes([0.070, y0, panel_w, panel_h])
    ax_b = fig.add_axes([0.305, y0, panel_w, panel_h])
    cax_e = fig.add_axes([0.532, y0 + 0.06, 0.017, panel_h - 0.12])
    ax_c = fig.add_axes([0.648, y0, panel_w, panel_h])
    cax_ef = fig.add_axes([0.875, y0 + 0.08, 0.017, panel_h - 0.14])

    c70_rgb = (1.0, 1.0, 1.0)  # White (Excitation)
    c70_rgba = (*c70_rgb, 0.50)
    d70_rgb = (0.0, 0.0, 0.0)  # Black (Reciprocal)
    d70_rgba = (*d70_rgb, 0.50)

    # Panel (a): 785 nm |E_L|/|E_0| + C70 streamlines
    ax_a.tripcolor(
        triang,
        np.log10(np.clip(data["norm_L"], e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
    )
    draw_streamlines(ax_a, lines_L, color=c70_rgba, lw=0.45)
    ax_a.add_patch(plt.Circle((0.0, z_center), r_np, fill=False, edgecolor="black", linewidth=0.8, zorder=4))
    ax_a.set_title("(a)", loc="left", fontsize=9.0, fontweight="bold", pad=5.0)
    ax_a.set_title("Excitation Field (E$_\\mathrm{L}$)", loc="center", fontsize=8.5, fontweight="bold", pad=5.0)
    ax_a.text(0.5, 0.965, "λ$_\\mathrm{L}$ = 785 nm", transform=ax_a.transAxes, ha="center", va="top", fontsize=8.0, fontweight="bold", color="white", zorder=5)
    ax_a.set_ylabel("z (nm)", fontsize=8.0, fontweight="bold")

    # Panel (b): 1100 nm |E_R|/|E_0| + D70 streamlines
    ax_b.tripcolor(
        triang,
        np.log10(np.clip(data["norm_R"], e_lim[0], e_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(e_lim[0]),
        vmax=np.log10(e_lim[1]),
        rasterized=False,
    )
    draw_streamlines(ax_b, lines_R, color=d70_rgba, lw=0.45)
    ax_b.add_patch(plt.Circle((0.0, z_center), r_np, fill=False, edgecolor="black", linewidth=0.8, zorder=4))
    ax_b.set_title("(b)", loc="left", fontsize=9.0, fontweight="bold", pad=5.0)
    ax_b.set_title("Reciprocal Field (E$_\\mathrm{R}$)", loc="center", fontsize=8.5, fontweight="bold", pad=5.0)
    ax_b.text(0.5, 0.965, "λ$_\\mathrm{R}$ = 1100 nm", transform=ax_b.transAxes, ha="center", va="top", fontsize=8.0, fontweight="bold", color="white", zorder=5)

    # Panel (c): Two-frequency EF(r; 785, 1100) + C70 (785) & D70 (1100) streamlines
    ax_c.tripcolor(
        triang,
        np.log10(np.clip(ef_two_wl, ef_lim[0], ef_lim[1])),
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(ef_lim[0]),
        vmax=np.log10(ef_lim[1]),
        rasterized=False,
    )
    draw_streamlines(ax_c, lines_L, color=c70_rgba, lw=0.42)
    draw_streamlines(ax_c, lines_R, color=d70_rgba, lw=0.42)
    # Mask Au nanoparticle interior cleanly (EF is defined strictly in accessible dielectric domain)
    ax_c.add_patch(plt.Circle((0.0, z_center), r_np, facecolor="#000117", edgecolor="black", linewidth=0.8, zorder=4))
    ax_c.set_title("(c)", loc="left", fontsize=9.0, fontweight="bold", pad=5.0)
    ax_c.set_title("Two-Frequency EF", loc="center", fontsize=8.5, fontweight="bold", pad=5.0)

    leg_handles = [
        Line2D([0], [0], color=c70_rgb, lw=1.0, label="E$_\\mathrm{L}$"),
        Line2D([0], [0], color=d70_rgb, lw=1.0, label="E$_\\mathrm{R}^{\\mathrm{rec}}$"),
    ]
    leg = fig.legend(
        handles=leg_handles,
        loc="upper center",
        bbox_to_anchor=(0.895, y0 + 0.045),
        frameon=True,
        facecolor="#725ec1",
        framealpha=0.75,
        edgecolor="black",
        fontsize=6.8,
        handlelength=1.2,
        borderpad=0.35,
        labelspacing=0.25,
    )
    leg.get_frame().set_linewidth(0.55)
    for txt in leg.get_texts():
        txt.set_color("white")
        txt.set_fontweight("bold")

    for idx, ax in enumerate([ax_a, ax_b, ax_c]):
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(y.min(), y.max())
        ax.set_ylim(z_lo, z_hi)
        ax.tick_params(axis="y", which="both", length=3.0, width=0.65, colors="black", labelsize=7.0, labelleft=(idx == 0))
        ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)
        add_dim_arrows(ax, float(y.min()), float(y.max()), r_np, d_nm, p_nm)

    # Colorbar 1: |E|/|E_0| shared for (a) and (b)
    sm_e = ScalarMappable(norm=Normalize(vmin=np.log10(e_lim[0]), vmax=np.log10(e_lim[1])), cmap=cmap)
    sm_e.set_array([])
    cb_e = fig.colorbar(sm_e, cax=cax_e)
    cb_e.set_ticks(np.log10(e_ticks))
    cb_e.set_ticklabels([f"{t:g}" for t in e_ticks])
    cb_e.ax.tick_params(labelsize=7.0, direction="in", length=2.8, width=0.65, colors="black")
    cb_e.outline.set_linewidth(0.65)
    cb_e.set_label("|E| / |E$_0$|", fontsize=8.0, fontweight="bold", labelpad=4.0)

    # Colorbar 2: EF(r; 785, 1100 nm) for (c)
    sm_ef = ScalarMappable(norm=Normalize(vmin=np.log10(ef_lim[0]), vmax=np.log10(ef_lim[1])), cmap=cmap)
    sm_ef.set_array([])
    cb_ef = fig.colorbar(sm_ef, cax=cax_ef)
    cb_ef.set_ticks(np.log10(ef_ticks))
    cb_ef.set_ticklabels(ef_tick_labels)
    cb_ef.ax.tick_params(labelsize=7.0, direction="in", length=2.8, width=0.65, colors="black")
    cb_ef.outline.set_linewidth(0.65)
    cb_ef.set_label("EF(r; λ$_\\mathrm{L}$, λ$_\\mathrm{R}$)", fontsize=8.0, fontweight="bold", labelpad=4.0)

    save_with_retry(fig, out_dir, "nearfield-2d-23-reciprocity")
    plt.close(fig)
    print("[nearfield-2d] Exported nearfield-2d-23-reciprocity.{pdf,png}")


if __name__ == "__main__":
    main()
