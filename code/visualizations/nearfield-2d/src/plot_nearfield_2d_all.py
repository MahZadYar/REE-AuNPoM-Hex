"""
Generate individual pure-vector Gouraud 2D near-field plots for all 11 EE_V^L-optimized
basins from Database/Raw/Simulation/nearfield-3d/nearfield-3d-EEvL-*.mat (sliced at x = 0),
plus the proportional 3-row combined figure.

Outputs in Deliverables/Visualizations/nearfield-2d/out/:
  - nearfield-2d-<slug>.{pdf,png}  (11 individual panels)
  - nearfield-2d-combined.{pdf,png} (proportional 3-row atlas with shared colorbar)
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import h5py
import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.cm import ScalarMappable
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
import numpy as np
from scipy.interpolate import RegularGridInterpolator, griddata
from scipy.ndimage import gaussian_filter


MODES: list[tuple[str, str]] = [
    ("01",  "0|1"),
    ("10",  "1|0"),
    ("11",  "1|1"),
    ("12m", "1|2−"),
    ("12p", "1|2+"),
    ("13m", "1|3−"),
    ("13p", "1|3+"),
    ("22",  "2|2"),
    ("23",  "2|3"),
    ("24",  "2|4"),
    ("25",  "2|5"),
]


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


def slice_tet_mesh_x0(mat_path: Path, z_max_keep: float | None = None) -> dict[str, object]:
    """Slice a 3D tetrahedral mesh at x = 0 (yz plane), preserving material boundaries."""
    with h5py.File(mat_path, "r") as f:
        p = np.array(f["p_nm"], dtype=float)           # (Npts, 3)
        t = np.array(f["t"], dtype=np.int64) - 1        # (Nelem, 4) 0-based
        dom = np.array(f["dom"]).ravel().astype(int)
        sers_doms = np.array(f["domIds"]["SERS_Volume"]).ravel().astype(int)
        part_doms = np.array(f["domIds"]["Particle"]).ravel().astype(int)
        ey = np.array(f["Ey"])["real"].ravel()
        ez = np.array(f["Ez"])["real"].ravel()
        norm_e = np.array(f["normE"]).ravel()
        p_nm = float(np.array(f["P_nm"])[0, 0])
        r_nm = float(np.array(f["r_nm"])[0, 0])

    keep_doms = np.union1d(sers_doms, part_doms)
    # Keep only SERS_Volume + Particle tetrahedra (exclude APML/substrate)
    tet_dom = dom[t[:, 0]]
    tet_sers = np.isin(tet_dom, sers_doms)
    t_sers = t[tet_sers]
    pts_sers = p[t_sers]  # (Nsers, 4, 3)
    v1 = pts_sers[:, 1] - pts_sers[:, 0]
    v2 = pts_sers[:, 2] - pts_sers[:, 0]
    v3 = pts_sers[:, 3] - pts_sers[:, 0]
    tet_vol = np.abs(np.einsum("ij,ij->i", v1, np.cross(v2, v3))) / 6.0
    tet_norm_mean = norm_e[t_sers].mean(axis=1)
    mean_e_vol = float(np.sum(tet_vol * tet_norm_mean) / np.sum(tet_vol))
    max_e_vol = float(np.max(norm_e[t_sers]))

    z_sers_max = float(np.max(p[t_sers, 2] + (r_nm + 5.0)))
    if z_max_keep is None:
        tet_keep = np.isin(tet_dom, keep_doms)
    else:
        tet_keep = np.isin(tet_dom, keep_doms) & (p[t, 2].min(axis=1) <= -(r_nm + 5.0) + z_max_keep)
    t_sub = t[tet_keep]

    x = p[:, 0].copy()
    # Simulation-of-Simplicity tie-breaker: nudge vertices on x=0 to +1e-5 nm so every
    # straddling tetrahedron yields strictly 3 (triangle) or 4 (quad) edge crossings.
    x[np.abs(x) < 1e-5] = 1e-5
    tx = x[t_sub]
    pos = tx > 0.0
    neg = tx < 0.0
    straddle = pos.any(axis=1) & neg.any(axis=1)
    t_cut = t_sub[straddle]

    # Collect intersection triangles in vectorized/clean loop
    pts_y: list[float] = []
    pts_z: list[float] = []
    pts_norm: list[float] = []
    pts_ey: list[float] = []
    pts_ez: list[float] = []
    pts_is_air: list[bool] = []
    tris: list[tuple[int, int, int]] = []

    edges = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    sers_set = set(sers_doms.tolist())

    for tet in t_cut:
        is_air = int(dom[tet[0]]) in sers_set
        x_v = x[tet]
        inter_idx: list[int] = []
        inter_yz: list[tuple[float, float]] = []
        for a, b in edges:
            va, vb = tet[a], tet[b]
            xa, xb = x_v[a], x_v[b]
            if (xa > 0.0 and xb < 0.0) or (xa < 0.0 and xb > 0.0):
                alpha = -xa / (xb - xa)
                yy = p[va, 1] + alpha * (p[vb, 1] - p[va, 1])
                zz = p[va, 2] + alpha * (p[vb, 2] - p[va, 2])
                idx = len(pts_y)
                pts_y.append(yy)
                pts_z.append(zz)
                pts_norm.append(norm_e[va] + alpha * (norm_e[vb] - norm_e[va]))
                pts_ey.append(ey[va] + alpha * (ey[vb] - ey[va]))
                pts_ez.append(ez[va] + alpha * (ez[vb] - ez[va]))
                pts_is_air.append(is_air)
                inter_idx.append(idx)
                inter_yz.append((yy, zz))

        if len(inter_idx) == 3:
            tris.append((inter_idx[0], inter_idx[1], inter_idx[2]))
        elif len(inter_idx) == 4:
            # Order quad vertices around their centroid so diagonals don't cross
            cy = 0.25 * sum(qy for qy, _ in inter_yz)
            cz = 0.25 * sum(qz for _, qz in inter_yz)
            ang = [np.arctan2(qz - cz, qy - cy) for qy, qz in inter_yz]
            ord4 = [inter_idx[i] for i in np.argsort(ang)]
            tris.append((ord4[0], ord4[1], ord4[2]))
            tris.append((ord4[0], ord4[2], ord4[3]))

    y_arr = np.asarray(pts_y, dtype=float)
    z_raw = np.asarray(pts_z, dtype=float)
    z_mirror = -(r_nm + 5.0)
    z_arr = z_raw - z_mirror

    return {
        "y": y_arr,
        "z": z_arr,
        "tris": np.asarray(tris, dtype=np.int64),
        "normE": np.asarray(pts_norm, dtype=float),
        "Ey": np.asarray(pts_ey, dtype=float),
        "Ez": np.asarray(pts_ez, dtype=float),
        "is_air": np.asarray(pts_is_air, dtype=bool),
        "P_nm": p_nm,
        "r_nm": r_nm,
        "D_nm": 2.0 * r_nm,
        "z_center": r_nm + 5.0,
        "mean_E_vol": mean_e_vol,
        "max_E_vol": max_e_vol,
        "z_max_data": z_sers_max,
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
    den = gaussian_filter(air, sigma=1.8, mode="nearest")
    far_air = (air > 0) & (r > r_mask + 25.0) & (den > 1e-6)
    ey_num = gaussian_filter(np.where(air > 0, ey_out, 0.0), sigma=1.8, mode="nearest")
    ez_num = gaussian_filter(np.where(air > 0, ez_out, 0.0), sigma=1.8, mode="nearest")
    ey_out[far_air] = ey_num[far_air] / den[far_air]
    ez_out[far_air] = ez_num[far_air] / den[far_air]

    emag = np.hypot(ey_out, ez_out)
    with np.errstate(divide="ignore", invalid="ignore"):
        uy = ey_out / np.maximum(emag, 1e-12)
        vz = ez_out / np.maximum(emag, 1e-12)
    uy[inside] = np.nan
    vz[inside] = np.nan
    return uy, vz


def compute_magnitude_streamlines(
    yg_1d: np.ndarray,
    zg_1d: np.ndarray,
    Uy: np.ndarray,
    Vz: np.ndarray,
    t_grid: np.ndarray,
    r_np: float,
    z_center: float,
    d_min_lam: float = 0.006,
    d_max_lam: float = 0.055,
    ds_lam: float = 0.0035,
    max_steps: int = 800,
    lam_ref_nm: float = 785.0,
) -> list[np.ndarray]:
    """Two-pass Jobard-Lefer 2D streamlines in dimensionless (y/lambda_L, z/lambda_L) coordinates."""
    from scipy.stats import qmc

    yg_lam = yg_1d / lam_ref_nm
    zg_lam = zg_1d / lam_ref_nm
    r_lam = r_np / lam_ref_nm
    zc_lam = z_center / lam_ref_nm

    y_min, y_max = float(yg_lam[0]), float(yg_lam[-1])
    z_min, z_max = float(zg_lam[0]), float(zg_lam[-1])
    dy_g = float(yg_lam[1] - yg_lam[0])
    dz_g = float(zg_lam[1] - zg_lam[0])
    ny, nz = len(yg_lam), len(zg_lam)
    Uy_c = np.nan_to_num(Uy, nan=0.0)
    Vz_c = np.nan_to_num(Vz, nan=0.0)
    t_c = np.nan_to_num(t_grid, nan=0.0)

    def _sample(py: float, pz: float) -> tuple[float, float, float]:
        fy = np.clip((py - y_min) / dy_g, 0.0, ny - 1.000001)
        fz = np.clip((pz - z_min) / dz_g, 0.0, nz - 1.000001)
        iy = int(fy)
        iz = int(fz)
        ty = fy - iy
        tz = fz - iz
        w00 = (1.0 - ty) * (1.0 - tz)
        w10 = ty * (1.0 - tz)
        w01 = (1.0 - ty) * tz
        w11 = ty * tz
        u = w00 * Uy_c[iz, iy] + w10 * Uy_c[iz, iy + 1] + w01 * Uy_c[iz + 1, iy] + w11 * Uy_c[iz + 1, iy + 1]
        v = w00 * Vz_c[iz, iy] + w10 * Vz_c[iz, iy + 1] + w01 * Vz_c[iz + 1, iy] + w11 * Vz_c[iz + 1, iy + 1]
        t = w00 * t_c[iz, iy] + w10 * t_c[iz, iy + 1] + w01 * t_c[iz + 1, iy] + w11 * t_c[iz + 1, iy + 1]
        return float(u), float(v), float(t)

    def _d_sep(t: float) -> float:
        return d_min_lam + (d_max_lam - d_min_lam) * ((1.0 - t) ** 1.4)

    cell_sz = max(d_min_lam, 0.005)
    grid_hash: dict[tuple[int, int], list[tuple[float, float]]] = {}

    def _min_dist_sq(py: float, pz: float, rad: float) -> float:
        cx, cz = int(np.floor(py / cell_sz)), int(np.floor(pz / cell_sz))
        cr = int(np.ceil(rad / cell_sz)) + 1
        best = rad * rad + 1.0
        for dx in range(-cr, cr + 1):
            for dz in range(-cr, cr + 1):
                for qy, qz in grid_hash.get((cx + dx, cz + dz), ()):
                    d2 = (py - qy) ** 2 + (pz - qz) ** 2
                    if d2 < best:
                        best = d2
        return best

    def _register(pts: list[tuple[float, float]]) -> None:
        for py, pz in pts:
            key = (int(np.floor(py / cell_sz)), int(np.floor(pz / cell_sz)))
            grid_hash.setdefault(key, []).append((py, pz))

    def _rk4_dir(
        py0: float,
        pz0: float,
        sign: float,
        step_limit: int,
        other_pts: list[tuple[float, float]] | None = None,
    ) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        py, pz = py0, pz0
        left_origin = False
        for step in range(step_limit):
            u1, v1, t1 = _sample(py, pz)
            m1 = np.hypot(u1, v1)
            if not (np.isfinite(m1) and m1 > 1e-8):
                break
            k1y, k1z = sign * u1 / m1, sign * v1 / m1
            u2, v2, _ = _sample(py + 0.5 * ds_lam * k1y, pz + 0.5 * ds_lam * k1z)
            m2 = np.hypot(u2, v2)
            if not (np.isfinite(m2) and m2 > 1e-8):
                break
            k2y, k2z = sign * u2 / m2, sign * v2 / m2
            u3, v3, _ = _sample(py + 0.5 * ds_lam * k2y, pz + 0.5 * ds_lam * k2z)
            m3 = np.hypot(u3, v3)
            if not (np.isfinite(m3) and m3 > 1e-8):
                break
            k3y, k3z = sign * u3 / m3, sign * v3 / m3
            u4, v4, _ = _sample(py + ds_lam * k3y, pz + ds_lam * k3z)
            m4 = np.hypot(u4, v4)
            if not (np.isfinite(m4) and m4 > 1e-8):
                break
            k4y, k4z = sign * u4 / m4, sign * v4 / m4
            ny_p = py + (ds_lam / 6.0) * (k1y + 2 * k2y + 2 * k3y + k4y)
            nz_p = pz + (ds_lam / 6.0) * (k1z + 2 * k2z + 2 * k3z + k4z)
            if not (y_min <= ny_p <= y_max and z_min + 0.0015 <= nz_p <= z_max):
                break
            if ny_p ** 2 + (nz_p - zc_lam) ** 2 <= (r_lam + 0.002) ** 2:
                break
            d_req = 0.85 * _d_sep(t1)
            if step > 2 and _min_dist_sq(ny_p, nz_p, d_req) < d_req * d_req:
                break
            d0_sq = (ny_p - py0) ** 2 + (nz_p - pz0) ** 2
            if not left_origin:
                if d0_sq > (1.25 * d_req) ** 2:
                    left_origin = True
            elif d0_sq < d_req * d_req:
                break
            n_skip = max(8, int(np.ceil(1.35 * d_req / ds_lam)))
            if len(pts) > n_skip:
                if any((ny_p - qy) ** 2 + (nz_p - qz) ** 2 < d_req * d_req for qy, qz in pts[:-n_skip]):
                    break
            if other_pts and len(pts) > n_skip and len(other_pts) > n_skip:
                if any((ny_p - qy) ** 2 + (nz_p - qz) ** 2 < d_req * d_req for qy, qz in other_pts[n_skip:]):
                    break
            pts.append((ny_p, nz_p))
            py, pz = ny_p, nz_p
        return pts

    lines: list[np.ndarray] = []

    def _try_seed(sy: float, sz: float, mult: float) -> None:
        if sy ** 2 + (sz - zc_lam) ** 2 <= (r_lam + 0.003) ** 2:
            return
        _, _, t0 = _sample(sy, sz)
        d_req = mult * _d_sep(t0)
        if _min_dist_sq(sy, sz, d_req) < d_req * d_req:
            return
        fwd = _rk4_dir(sy, sz, 1.0, max_steps)
        bwd = _rk4_dir(sy, sz, -1.0, max_steps, other_pts=fwd)
        full = list(reversed(bwd)) + [(sy, sz)] + fwd
        if len(full) >= 4:
            _register(full)
            lines.append(np.asarray(full, dtype=float) * lam_ref_nm)

    sampler = qmc.Halton(d=2, scramble=True, seed=42)
    halton_seeds = []
    for u, v in sampler.random(1200):
        sy = y_min + u * (y_max - y_min)
        sz = z_min + 0.004 + v * (z_max - z_min - 0.008)
        _, _, t0 = _sample(sy, sz)
        halton_seeds.append((t0, sy, sz))
    halton_seeds.sort(key=lambda item: item[0], reverse=True)
    for _, sy, sz in halton_seeds:
        _try_seed(sy, sz, 0.85)

    gy = np.linspace(y_min + 0.005, y_max - 0.005, 90)
    gz = np.linspace(z_min + 0.005, z_max - 0.005, 110)
    grid_seeds = []
    for sy in gy:
        for sz in gz:
            sy_f, sz_f = float(sy), float(sz)
            _, _, t0 = _sample(sy_f, sz_f)
            grid_seeds.append((t0, sy_f, sz_f))
    grid_seeds.sort(key=lambda item: item[0], reverse=True)
    for _, sy, sz in grid_seeds:
        _try_seed(sy, sz, 1.05)

    return lines


def render_mode_panel(
    ax: plt.Axes,
    sl: dict[str, object],
    cmap: LinearSegmentedColormap,
    title_text: str,
    panel_tag: str = "",
    c_lim: tuple[float, float] = (0.3, 75.0),
    show_lambda: bool = True,
    show_ylabel: bool = True,
    show_yticks: bool = True,
    compact: bool = False,
    z_max_nm: float = 1400.0,
):
    y = sl["y"]
    z = sl["z"]
    tris = sl["tris"]
    norm785 = sl["normE"]
    ey785 = sl["Ey"]
    ez785 = sl["Ez"]
    is_air = sl["is_air"]
    r_np = sl["r_nm"]
    z_center = sl["z_center"]
    p_nm = round(sl["P_nm"])
    d_nm = round(sl["D_nm"])

    y_min, y_max = -0.5 * sl["P_nm"], 0.5 * sl["P_nm"]
    z_lo, z_hi = 0.0, z_max_nm

    log_norm = np.log10(np.clip(norm785, c_lim[0], c_lim[1]))
    triang = mtri.Triangulation(y, z, tris)

    tpc = ax.tripcolor(
        triang,
        log_norm,
        shading="gouraud",
        cmap=cmap,
        vmin=np.log10(c_lim[0]),
        vmax=np.log10(c_lim[1]),
        rasterized=False,
    )

    # Magnitude-controlled white streamlines in air domain
    n_y = 260 if compact else 360
    n_z = 420 if compact else 640
    yg_1d = np.linspace(y_min, y_max, n_y)
    zg_1d = np.linspace(z_lo, z_hi, n_z)
    Yg, Zg = np.meshgrid(yg_1d, zg_1d)
    pts_air = np.column_stack([y[is_air], z[is_air]])
    ey_interp = griddata(pts_air, ey785[is_air], (Yg, Zg), method="linear")
    ez_interp = griddata(pts_air, ez785[is_air], (Yg, Zg), method="linear")
    norm_interp = griddata(pts_air, norm785[is_air], (Yg, Zg), method="linear")
    Uy, Vz = smooth_air_vector_field(Yg, Zg, ey_interp, ez_interp, r_mask=r_np, z_center=z_center)

    log_e_g = np.log10(np.clip(np.nan_to_num(norm_interp, nan=c_lim[0]), c_lim[0], c_lim[1]))
    t_grid = np.clip((log_e_g - np.log10(c_lim[0])) / (np.log10(c_lim[1]) - np.log10(c_lim[0])), 0.0, 1.0)
    d_min = 6.0 if compact else 3.0
    d_max = 65.0 if compact else 50.0
    lines = compute_magnitude_streamlines(yg_1d, zg_1d, Uy, Vz, t_grid, r_np, z_center, d_min_lam=d_min / 785.0, d_max_lam=d_max / 785.0)
    if lines:
        lc = LineCollection(lines, colors=[(1.0, 1.0, 1.0, 0.50)], linewidths=0.35 if compact else 0.45, capstyle="round", joinstyle="round", zorder=3)
        ax.add_collection(lc)

    ax.add_patch(plt.Circle((0.0, z_center), r_np, fill=False, edgecolor="black", linewidth=0.7 if compact else 0.8, zorder=4))

    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(y_min, y_max)
    ax.set_ylim(z_lo, z_hi)
    lam_l = 785.0
    z_tick_vals = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    z_ticks_nm = [v * lam_l for v in z_tick_vals if v * lam_l <= z_hi + 1e-6]
    z_tick_labels = [f"{v:.1f}" for v in z_tick_vals if v * lam_l <= z_hi + 1e-6]
    ax.set_yticks(z_ticks_nm)
    ax.set_yticklabels(z_tick_labels)
    ax.tick_params(
        axis="y",
        which="both",
        length=2.8 if compact else 3.2,
        width=0.50,
        colors="black",
        labelsize=7.0,
        labelleft=show_yticks,
    )
    ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)

    if show_ylabel:
        ax.set_ylabel("$\\tilde{z}_{\\mathrm{L}}$", fontsize=8.0, fontweight="normal", color="black")
    title_fs = 8.0
    title_pad = 4.0 if compact else 6.0
    if panel_tag:
        ax.set_title(panel_tag, loc="left", fontsize=title_fs, fontweight="bold", color="black", pad=title_pad)
    ax.set_title(title_text, loc="center", fontsize=title_fs, fontweight="bold", color="black", pad=title_pad)

    abs_str = f"$\\mathrm{{Abs}}^{{\\mathrm{{L}}}} = {sl['abs_laser']:.1f}$%" if "abs_laser" in sl else "$\\mathrm{Abs}^{\\mathrm{L}} = \\text{—}$"
    stats_text = (
        f"$\\langle|\\widetilde{{\\mathbf{{E}}}}|/E_0\\rangle_V = {sl['mean_E_vol']:.2f}$\n"
        f"$|\\widetilde{{\\mathbf{{E}}}}|_\\mathrm{{max}}/E_0 = {sl['max_E_vol']:.1f}$\n"
        f"{abs_str}"
    )
    ax.text(
        0.04,
        0.965,
        stats_text,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=6.0 if compact else 7.0,
        fontweight="normal",
        color="white",
        linespacing=1.22,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(0.0, 0.0, 0.0, 0.55), edgecolor="none"),
        zorder=5,
    )

    x_trans = ax.get_xaxis_transform()
    fs_dim = 6.5 if compact else 7.0
    if compact and z_hi > 2000.0:
        y_d_arr, y_d_txt = -0.018, -0.026
        y_p_arr, y_p_txt = -0.062, -0.070
    elif compact:
        y_d_arr, y_d_txt = -0.026, -0.038
        y_p_arr, y_p_txt = -0.105, -0.117
    else:
        y_d_arr, y_d_txt = -0.020, -0.028
        y_p_arr, y_p_txt = -0.080, -0.088

    for x_pos in (-r_np, r_np):
        ax.plot([x_pos, x_pos], [-0.006, y_d_arr - 0.010], transform=x_trans, color="black", lw=0.50, clip_on=False)
    ax.annotate("", xy=(r_np, y_d_arr), xytext=(-r_np, y_d_arr), xycoords=x_trans, textcoords=x_trans,
                arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6 if compact else 7),
                annotation_clip=False)
    d_over_p = sl["D_nm"] / sl["P_nm"]
    p_over_lam = sl["P_nm"] / lam_l
    ax.text(0.0, y_d_txt, f"$\\phi = {d_over_p:.2f}$", transform=x_trans, ha="center", va="top",
            fontsize=fs_dim, fontweight="normal", color="black", clip_on=False)

    for x_pos in (y_min, y_max):
        ax.plot([x_pos, x_pos], [-0.006, y_p_arr - 0.010], transform=x_trans, color="black", lw=0.50, clip_on=False)
    ax.annotate("", xy=(y_max, y_p_arr), xytext=(y_min, y_p_arr), xycoords=x_trans, textcoords=x_trans,
                arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6 if compact else 7),
                annotation_clip=False)
    ax.text(0.0, y_p_txt, f"$\\tilde{{P}}_\\mathrm{{L}} = {p_over_lam:.2f}$", transform=x_trans, ha="center", va="top",
            fontsize=fs_dim, fontweight="normal", color="black", clip_on=False)

    return tpc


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
            except PermissionError:
                if attempt == 5:
                    fallback = path.with_stem(f"{path.stem}-updated")
                    fig.savefig(fallback, format=fmt, facecolor="none", edgecolor="none", bbox_inches="tight", **extra)
                    print(f"[nearfield-2d] {path.name} locked; wrote {fallback.name} instead.")
                    break
                time.sleep(0.5 * (attempt + 1))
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

    mat_dir = root_dir / "Database" / "Raw" / "Simulation" / "nearfield-3d"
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

    import scipy.io
    from surface_charge_overlay import (
        DIV_DARK_CMAP,
        charge_cbar_ticks,
        draw_charge_and_ef_overlay,
        extract_air_surface_bands,
        sig_to_u,
    )
    db_path = mat_dir.parents[2] / "database.mat"
    db = scipy.io.loadmat(str(db_path), simplify_cells=True)["db"]
    db_sim = db["Optima"]["Sim"]
    db_pred = db["Pred"]
    sim_p = np.asarray(db_sim["period"], dtype=float)
    sim_r = np.asarray(db_sim["radius"], dtype=float)
    sim_abs = np.asarray(db_sim["Abs_laser"], dtype=float)

    slices: list[tuple[str, str, dict[str, object], dict[str, object]]] = []
    q_global = 0.0
    for slug, mode_label in MODES:
        mat_path = mat_dir / f"nearfield-3d-EEvL-{slug}.mat"
        sl = slice_tet_mesh_x0(mat_path, z_max_keep=None)
        dist = np.hypot(sim_p - sl["P_nm"], sim_r - sl["r_nm"])
        sl["abs_laser"] = float(sim_abs[int(np.argmin(dist))])
        bands = extract_air_surface_bands(mat_path, two_wl=False, az_half_deg=15.0)
        q_global = max(q_global, float(np.max(np.abs(bands["sgL"]))), float(np.max(np.abs(bands["smL"]))))
        slices.append((slug, mode_label, sl, bands))
        print(f"[slice] {slug} ({mode_label}): P={sl['P_nm']:.1f} D={sl['D_nm']:.1f} zMax={sl['z_max_data']:.1f} meanE={sl['mean_E_vol']:.2f} maxE={sl['max_E_vol']:.1f} Abs={sl['abs_laser']:.1f}% tris={len(sl['tris'])} n_sph={bands['n_sph']} az={bands['az_half_deg']:.0f}")

    q_global = max(q_global, 50.0)
    q_ticks, q_labels = charge_cbar_ticks(q_global)
    u_q = lambda v: sig_to_u(v, max_sig=q_global)

    # 1. Individual figures (11 modes)
    import sys
    if "--combined-only" not in sys.argv:
        for slug, mode_label, sl, bands in slices:
            h_indiv = sl["z_max_data"]
            fig, ax = plt.subplots(figsize=(8.4 * cm_to_in, 16.5 * cm_to_in), dpi=300, facecolor="none")
            ax.set_facecolor("#000000")

            tpc = render_mode_panel(
                ax, sl, cmap, mode_label, c_lim=c_lim,
                show_lambda=True, show_ylabel=True, show_yticks=True, compact=False, z_max_nm=h_indiv
            )
            z_mp = draw_charge_and_ef_overlay(
                ax, sl["r_nm"], sl["z_center"], sl["P_nm"], bands, "sgL", "smL", u_q, DIV_DARK_CMAP,
                gap_frac=0.055, band_frac=0.095, min_gap_nm=18.0, min_band_nm=32.0,
            )
            ax.add_patch(plt.Circle((0.0, sl["z_center"]), sl["r_nm"], fill=False, edgecolor="black", linewidth=0.80, zorder=5))
            ax.axhline(0.0, color="black", linewidth=0.80, zorder=5)
            ax.set_ylim(-z_mp, h_indiv)

            cbar = fig.colorbar(tpc, ax=ax, fraction=0.06, pad=0.04)
            cbar.set_ticks(np.log10(ticks))
            cbar.set_ticklabels([f"{t:g}" for t in ticks])
            cbar.ax.tick_params(labelsize=7.0, direction="in", length=3.0, width=0.50, colors="black")
            cbar.outline.set_linewidth(0.50)
            cbar.outline.set_edgecolor("black")
            cbar.set_label("$|\\widetilde{\\mathbf{E}}| / |E_0|$", fontsize=8.0, fontweight="normal", color="black", labelpad=5.0)

            fig.tight_layout(pad=0.6)
            base_name = f"nearfield-2d-{slug}"
            save_with_retry(fig, out_dir, base_name)
            plt.close(fig)
            print(f"[nearfield-2d] Exported {base_name}.{{pdf,png}}")

    # 2. Combined proportional 3-row atlas (EE_V^L optima)
    # Document page budget from main.tex: A4 (210x297 mm), margins 24/25 mm -> textwidth=16.2 cm, textheight=24.8 cm.
    # Reserve ~2.8 cm for 5-6 lines of 9pt caption -> max_fig_h_cm = 22.0 cm.
    rows = [slices[0:5], slices[5:9], slices[9:11]]

    fig_w_cm = 16.2
    max_fig_h_cm = 22.0
    left_margin_cm = 0.85
    right_margin_cm = 0.20
    top_margin_cm = 1.05
    bottom_margin_cm = 2.05
    gap_x_cm = 0.20
    gap_y_cm = 1.65

    scale_cm_per_nm = min(
        (fig_w_cm - left_margin_cm - right_margin_cm - (len(r) - 1) * gap_x_cm)
        / sum(item[2]["P_nm"] for item in r)
        for r in rows
    )

    h_data_max_nm = min(float(sl["z_max_data"]) for _, _, sl, _ in slices)
    max_panel_h_cm = (max_fig_h_cm - top_margin_cm - bottom_margin_cm - 2 * gap_y_cm) / 3.0
    h_common_nm = min(h_data_max_nm, max_panel_h_cm / scale_cm_per_nm)
    # Snap cleanly to 2.0 * lambda_L (1570 nm) if just under/near it
    if 1550.0 <= h_common_nm <= 1620.0:
        h_common_nm = 2.0 * 785.0

    z_mir_pad = 95.0
    panel_h_cm = (h_common_nm + z_mir_pad) * scale_cm_per_nm
    fig_h_cm = top_margin_cm + bottom_margin_cm + 3 * panel_h_cm + 2 * gap_y_cm

    fig = plt.figure(figsize=(fig_w_cm * cm_to_in, fig_h_cm * cm_to_in), dpi=300, facecolor="none")
    fig.suptitle(
        "Near-Field Distributions of 11 EE$_{\\mathbf{V}}^{\\mathbf{L}}$-Optimized Modes (λ$_{\\mathbf{L}}$ = 785 nm)",
        x=0.5,
        y=1.0 - 0.12 / fig_h_cm,
        va="top",
        fontsize=9.0,
        fontweight="bold",
        color="black",
    )

    panel_idx = 0
    for row_idx, row_items in enumerate(rows):
        y_bottom_cm = bottom_margin_cm + (2 - row_idx) * (panel_h_cm + gap_y_cm)
        x_cursor_cm = left_margin_cm

        for col_idx, (slug, mode_label, sl, bands) in enumerate(row_items):
            panel_w_cm = sl["P_nm"] * scale_cm_per_nm
            rect = [
                x_cursor_cm / fig_w_cm,
                y_bottom_cm / fig_h_cm,
                panel_w_cm / fig_w_cm,
                panel_h_cm / fig_h_cm,
            ]
            ax = fig.add_axes(rect)
            ax.set_facecolor("#000000")

            panel_tag = f"({chr(ord('a') + panel_idx)})"
            is_leftmost = (col_idx == 0)
            render_mode_panel(
                ax, sl, cmap, mode_label, panel_tag=panel_tag, c_lim=c_lim,
                show_lambda=(panel_idx == 0), show_ylabel=is_leftmost, show_yticks=is_leftmost,
                compact=True, z_max_nm=h_common_nm
            )
            draw_charge_and_ef_overlay(
                ax, sl["r_nm"], sl["z_center"], sl["P_nm"], bands, "sgL", "smL", u_q, DIV_DARK_CMAP,
                gap_frac=0.055, band_frac=0.095, min_gap_nm=18.0, min_band_nm=32.0,
                z_mir_pad_override=z_mir_pad,
            )
            ax.add_patch(plt.Circle((0.0, sl["z_center"]), sl["r_nm"], fill=False, edgecolor="black", linewidth=0.70, zorder=5))
            ax.axhline(0.0, color="black", linewidth=0.70, zorder=5)
            ax.set_ylim(-z_mir_pad, h_common_nm)

            x_cursor_cm += panel_w_cm + gap_x_cm
            panel_idx += 1

        if row_idx == 2:
            row3_plots_right_cm = x_cursor_cm - gap_x_cm
            row3_plots_w_cm = row3_plots_right_cm - left_margin_cm
            cbar_h_cm = 0.27
            cbar_y_cm = 0.68
            w_half_cm = 0.47 * row3_plots_w_cm

            # Split horizontal colorbars: |E|/|E0| (left) and Surface Charge sigma_s (right)
            cax = fig.add_axes([
                left_margin_cm / fig_w_cm,
                cbar_y_cm / fig_h_cm,
                w_half_cm / fig_w_cm,
                cbar_h_cm / fig_h_cm,
            ])
            sm = ScalarMappable(norm=Normalize(vmin=np.log10(c_lim[0]), vmax=np.log10(c_lim[1])), cmap=cmap)
            sm.set_array([])
            cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
            cbar.set_ticks(np.log10(ticks))
            cbar.set_ticklabels([f"{t:g}" for t in ticks])
            cbar.ax.tick_params(labelsize=6.6, direction="in", length=2.6, width=0.50, colors="black")
            cbar.outline.set_linewidth(0.50)
            cbar.outline.set_edgecolor("black")
            cbar.set_label("$|\\widetilde{\\mathbf{E}}| / |E_0|$", fontsize=7.6, fontweight="normal", labelpad=2.5)

            cax_q = fig.add_axes([
                (left_margin_cm + row3_plots_w_cm - w_half_cm) / fig_w_cm,
                cbar_y_cm / fig_h_cm,
                w_half_cm / fig_w_cm,
                cbar_h_cm / fig_h_cm,
            ])
            sm_q = ScalarMappable(norm=Normalize(vmin=-1.0, vmax=1.0), cmap=DIV_DARK_CMAP)
            sm_q.set_array([])
            cbar_q = fig.colorbar(sm_q, cax=cax_q, orientation="horizontal")
            cbar_q.set_ticks(q_ticks)
            cbar_q.set_ticklabels(q_labels)
            cbar_q.ax.tick_params(labelsize=6.2, direction="in", length=2.6, width=0.50, colors="black")
            cbar_q.outline.set_linewidth(0.50)
            cbar_q.outline.set_edgecolor("black")
            cbar_q.set_label("Surface Charge $\\sigma_s$ (a.u.)", fontsize=7.6, fontweight="normal", labelpad=2.5)

            # (l) EE_V^L 2D atlas matching the exact height of Row 3 plots
            atlas_left_cm = row3_plots_right_cm + 1.05
            atlas_w_cm = (fig_w_cm - right_margin_cm) - atlas_left_cm
            ax_atlas = fig.add_axes([
                atlas_left_cm / fig_w_cm,
                y_bottom_cm / fig_h_cm,
                atlas_w_cm / fig_w_cm,
                panel_h_cm / fig_h_cm,
            ])
            ax_atlas.set_facecolor("none")

            lam_l = 785.0
            p_grid = np.asarray(db_pred["period"], dtype=float) / lam_l
            dp_grid = 2.0 * np.asarray(db_pred["radius"], dtype=float) / np.asarray(db_pred["period"], dtype=float)
            eev_grid = np.asarray(db_pred["EE_V_laser"], dtype=float)
            valid = np.isfinite(p_grid) & np.isfinite(dp_grid) & np.isfinite(eev_grid) & (eev_grid > 0)
            log_eev = np.log10(eev_grid[valid])
            levels = np.linspace(np.log10(5.0), float(np.nanmax(log_eev)), 26)
            tcf = ax_atlas.tricontourf(p_grid[valid], dp_grid[valid], log_eev, levels=levels, cmap=cmap, extend="neither")
            tcf.set_edgecolor("face")
            tcf.set_linewidth(0.2)

            # Overlay the 11 EE_V^L optima positions
            label_offsets = {
                "0|1": (-4, -8),
                "1|0": (4, -6),
                "1|1": (5, 2),
                "1|2−": (-16, -7),
                "1|2+": (5, 3),
                "1|3−": (-18, -3),
                "1|3+": (5, 4),
                "2|2": (5, -2),
                "2|3": (5, 0),
                "2|4": (5, -2),
                "2|5": (-12, -10),
            }
            for idx_m, (_, mode_label, sl, _) in enumerate(slices):
                px = sl["P_nm"] / lam_l
                py = sl["D_nm"] / sl["P_nm"]
                is_global = (mode_label == "1|3−")
                ax_atlas.scatter(
                    px, py,
                    s=28 if is_global else 18,
                    marker="^" if is_global else "o",
                    facecolor="white",
                    edgecolor="black",
                    linewidth=0.75,
                    zorder=5,
                )
                dx_pt, dy_pt = label_offsets.get(mode_label, (4, 3))
                ax_atlas.annotate(
                    mode_label,
                    xy=(px, py),
                    xytext=(dx_pt, dy_pt),
                    textcoords="offset points",
                    fontsize=6.0,
                    fontweight="normal",
                    color="white",
                    bbox=dict(boxstyle="round,pad=0.12", facecolor=(0.0, 0.0, 0.0, 0.50), edgecolor="none"),
                    zorder=6,
                )

            u_ra = 2.0 / np.sqrt(3.0)
            ax_atlas.axvline(u_ra, color=(201/255, 148/255, 44/255, 0.75), linestyle="--", linewidth=0.50, zorder=4)
            ax_atlas.text(u_ra + 0.015, 0.125, "RA$_\\mathrm{L}$", fontsize=6.5, fontweight="normal", color="#c9942c", ha="left", va="bottom", zorder=6)
            u_hyp = np.linspace(0.70, 1.80, 200)
            for d_lam in [0.25, 0.50, 0.75, 1.00, 1.25, 1.50]:
                phi_hyp = d_lam / u_hyp
                ok_h = (phi_hyp >= 0.10) & (phi_hyp <= 0.98)
                if np.any(ok_h):
                    ax_atlas.plot(u_hyp[ok_h], phi_hyp[ok_h], "-", color=(1.0, 1.0, 1.0, 0.25), linewidth=0.50, zorder=4)
                    lbl_h = "$\\tilde{D}_\\mathrm{L}$ = 0.25" if abs(d_lam - 0.25) < 1e-6 else f"{d_lam:g}"
                    ax_atlas.text(
                        u_hyp[ok_h][-1] - 0.015, phi_hyp[ok_h][-1] + 0.010, lbl_h,
                        fontsize=6.2, fontweight="normal", color=(1.0, 1.0, 1.0, 0.50), ha="right", va="bottom", zorder=4,
                    )
            ax_atlas.set_xlim(0.70, 1.80)
            ax_atlas.set_ylim(0.10, 0.98)
            ax_atlas.set_xticks([0.8, 1.0, 1.2, 1.4, 1.6])
            ax_atlas.set_yticks([0.2, 0.4, 0.6, 0.8])
            ax_atlas.grid(True, linestyle="-", color="black", alpha=0.10, linewidth=0.50)
            ax_atlas.set_xlabel("$\\tilde{P}_\\mathrm{L}$", fontsize=8.0, fontweight="normal", labelpad=2.5)
            ax_atlas.set_ylabel("φ", fontsize=8.0, fontweight="normal", labelpad=2.5)
            ax_atlas.tick_params(labelsize=7.0, direction="in", length=2.8, width=0.50, colors="black", top=True, right=True)
            ax_atlas.set_title("(l)", loc="left", fontsize=8.0, fontweight="bold", color="black", pad=4.0)
            ax_atlas.set_title("EE$_{\\mathbf{V}}^{\\mathbf{L}}$ Atlas", loc="center", fontsize=8.0, fontweight="bold", color="black", pad=4.0)

            cax_atlas = fig.add_axes([
                atlas_left_cm / fig_w_cm,
                cbar_y_cm / fig_h_cm,
                atlas_w_cm / fig_w_cm,
                cbar_h_cm / fig_h_cm,
            ])
            cbar_a = fig.colorbar(tcf, cax=cax_atlas, orientation="horizontal")
            eev_ticks_in = [10, 100, 1000]
            eev_lbls_in = ["10$^{1}$", "10$^{2}$", "10$^{3}$"]
            cbar_a.set_ticks(np.log10(eev_ticks_in))
            cbar_a.set_ticklabels(eev_lbls_in)
            cbar_a.ax.tick_params(labelsize=7.0, direction="in", length=2.5, width=0.50, colors="black")
            cbar_a.outline.set_linewidth(0.50)
            cbar_a.outline.set_edgecolor("black")
            cbar_a.set_label("$\\mathrm{EE}_V^{\\mathrm{L}}$", fontsize=8.0, fontweight="normal", labelpad=2.5)

    save_with_retry(fig, out_dir, "nearfield-2d-combined")
    plt.close(fig)
    print(f"[nearfield-2d] Exported proportional nearfield-2d-combined.{{pdf,png}} (H_common={h_common_nm:.0f} nm, q_global={q_global:.1f})")


if __name__ == "__main__":
    main()
