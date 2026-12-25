#!/usr/bin/env python3
"""
Build Native glTF 2.0 (.glb) 3D Near-Field Visualizations from Extracted COMSOL Meshes
=====================================================================================
Reads Database/Raw/Simulation/nearfield-3d/nearfield-3d-EEvL-<slug>.mat and
builds a self-contained glTF 2.0 binary (.glb) featuring:
  1. Mirror + Nanoparticle surfaces (sel2 triangles) colormapped by log10(|E|/E0)
     in [0.3, 30] using AssteroidColormap.txt with log-scaled node emission.
  2. 3D Electric-field streamlines integrated via RK4 inside SERS_Volume and
     stored as glTF LINES (mode = 1) with colormap emission & transparency ramp.

Usage:
  python build_nearfield_3d_glb.py 23
"""

from __future__ import annotations

import argparse
import io
import json
import struct
from pathlib import Path

import h5py
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
from scipy.spatial import cKDTree
from scipy.stats import qmc


LAM_L_NM = 785.0

BASIN_LABELS = {
    "01": "0|1", "10": "1|0", "11": "1|1",
    "12m": "1|2−", "12p": "1|2+", "13m": "1|3−", "13p": "1|3+",
    "22": "2|2", "23": "2|3", "24": "2|4", "25": "2|5",
}


def render_label_png(text: str, fontsize: float = 18.0) -> tuple[bytes, float, int]:
    """Render crisp white Fira Sans mathtext label onto a transparent RGBA PNG with 50% alpha."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Fira Sans", "DejaVu Sans"],
        "mathtext.fontset": "stixsans",
    })
    n_lines = text.count("\n") + 1
    fig = plt.figure(figsize=(4.0, 0.8 * n_lines), dpi=300)
    fig.patch.set_alpha(0.0)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.axis("off")
    txt = ax.text(
        0.5, 0.5, text,
        ha="center", va="center",
        fontsize=fontsize, fontweight="bold", color="white",
        linespacing=1.25,
    )
    fig.canvas.draw()
    bbox = txt.get_window_extent(renderer=fig.canvas.get_renderer())
    pad = 8
    w_px = int(np.ceil(bbox.width)) + 2 * pad
    h_px = int(np.ceil(bbox.height)) + 2 * pad
    fig.set_size_inches(max(w_px, 16) / 300.0, max(h_px, 16) / 300.0)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    im = Image.open(io.BytesIO(buf.getvalue())).convert("RGBA")
    arr = np.array(im)
    arr[:, :, 3] = np.round(arr[:, :, 3] * 0.50).astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(arr, mode="RGBA").save(out, format="PNG", optimize=True)
    return out.getvalue(), float(im.width) / max(float(im.height), 1.0), int(im.width)


def render_colorbar_png(
    rgb: np.ndarray,
    e_max: float,
    e_vol_avg: float,
    ee_v_l: float,
    c_lim: tuple[float, float] = (0.3, 30.0),
    fontsize: float = 8.5,
) -> tuple[bytes, float, int]:
    """Render horizontal AssteroidColormap colorbar with max/mean/EE_V^L stats line underneath in 50%-alpha white Fira Sans."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Fira Sans", "DejaVu Sans"],
        "mathtext.fontset": "stixsans",
    })
    fig = plt.figure(figsize=(4.2, 1.05), dpi=300)
    fig.patch.set_alpha(0.0)
    ax = fig.add_axes([0.10, 0.48, 0.80, 0.20])
    grad = np.repeat(rgb[None, :, :], 16, axis=0)
    ax.imshow(grad, extent=[0.0, 1.0, 0.0, 1.0], aspect="auto", interpolation="bilinear")
    for spine in ax.spines.values():
        spine.set_edgecolor("white")
        spine.set_linewidth(0.8)

    lo, hi = np.log10(c_lim[0]), np.log10(c_lim[1])
    ticks_val = [0.3, 1.0, 3.0, 10.0, 30.0]
    ticks_u = [(np.log10(v) - lo) / (hi - lo) for v in ticks_val]
    ax.set_xticks(ticks_u)
    ax.set_xticklabels(["0.3", "1", "3", "10", "30"], fontsize=fontsize, fontweight="bold", color="white")
    ax.set_yticks([])
    ax.tick_params(axis="x", colors="white", length=3.0, width=0.8, pad=2.5)
    ax.set_title(r"$|\widetilde{\mathbf{E}}| / E_0$", fontsize=fontsize, fontweight="bold", color="white", pad=4.0)

    ee_str = f"{ee_v_l:.2e}" if ee_v_l >= 1e4 else f"{ee_v_l:.1f}"
    stats_str = (
        f"$\\max(|\\widetilde{{\\mathbf{{E}}}}|/E_0) = {e_max:.1f}$"
        f"    $\\langle |\\widetilde{{\\mathbf{{E}}}}|/E_0 \\rangle_V = {e_vol_avg:.2f}$"
        f"    $\\mathrm{{EE}}_V^L = {ee_str}$"
    )
    fig.text(0.5, 0.14, stats_str, ha="center", va="center", fontsize=fontsize, fontweight="bold", color="white")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, transparent=True, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    im = Image.open(io.BytesIO(buf.getvalue())).convert("RGBA")
    arr = np.array(im)
    arr[:, :, 3] = np.round(arr[:, :, 3] * 0.50).astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(arr, mode="RGBA").save(out, format="PNG", optimize=True)
    return out.getvalue(), float(im.width) / max(float(im.height), 1.0), int(im.width)


def make_label_quad(
    center: tuple[float, float, float],
    width: float,
    aspect: float,
    rot_y_deg: float = 0.0,
    tilt_x_deg: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Create a double-sided quad (4 verts, 2 tris) in glTF Y-up space."""
    hw = 0.5 * width
    hh = 0.5 * (width / max(aspect, 1e-3))
    pts = np.array([
        [-hw, -hh, 0.0],
        [ hw, -hh, 0.0],
        [ hw,  hh, 0.0],
        [-hw,  hh, 0.0],
    ], dtype=np.float32)
    if abs(tilt_x_deg) > 1e-3:
        th = np.deg2rad(tilt_x_deg)
        c, s = np.cos(th), np.sin(th)
        pts = pts @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32).T
    if abs(rot_y_deg) > 1e-3:
        th = np.deg2rad(rot_y_deg)
        c, s = np.cos(th), np.sin(th)
        pts = pts @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32).T
    pts += np.asarray(center, dtype=np.float32)[None, :]
    nrm = np.tile(np.array([0.0, 0.0, 1.0], dtype=np.float32), (4, 1))
    uv = np.array([[0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 0.0]], dtype=np.float32)
    tris = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
    return pts, nrm, uv, tris


def load_colormap_rgb(cmap_path: Path) -> np.ndarray:
    """Load N x 3 float RGB colormap [0, 1] and resample to 256 entries."""
    raw = np.loadtxt(cmap_path, comments="%", dtype=float)
    x_old = np.linspace(0.0, 1.0, len(raw))
    x_new = np.linspace(0.0, 1.0, 256)
    rgb = np.column_stack([np.interp(x_new, x_old, raw[:, c]) for c in range(3)])
    return np.clip(rgb, 0.0, 1.0)


def make_2d_lut_png(
    rgb: np.ndarray,
    alpha_u: np.ndarray | None = None,
    fade_v: bool = False,
    zero_rgb: bool = False,
    emissive_pow: float = 0.0,
    height: int = 64,
) -> bytes:
    """Encode a 256 x height RGBA PNG LUT (U=colormap, V=0..1 -> opaque..transparent)."""
    w = rgb.shape[0]
    u_ramp = np.linspace(0.0, 1.0, w)[None, :]
    if alpha_u is None:
        alpha_u = np.ones(w, dtype=float)
    fade = (np.linspace(1.0, 0.0, height) ** 1.6)[:, None] if fade_v else np.ones((height, 1), dtype=float)
    rgb_grid = np.zeros((height, w, 3), dtype=float) if zero_rgb else np.repeat(rgb[None, :, :], height, axis=0)
    if not zero_rgb and emissive_pow > 0.0:
        rgb_grid = rgb_grid * (u_ramp[:, :, None] ** emissive_pow)
    if not zero_rgb and fade_v:
        rgb_grid = rgb_grid * fade[:, :, None]
    alpha_grid = alpha_u[None, :] * fade
    rgba = np.zeros((height, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(np.round(rgb_grid * 255.0), 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(np.round(alpha_grid * 255.0), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


KEPT_NEIGHBOR_DIRS: tuple[tuple[float, float], ...] = (
    (0.0, 1.0),
    (0.0, -1.0),
    (0.8660254037844386, 0.5),
    (0.8660254037844386, -0.5),
)

FRONT_NEIGHBOR_DIRS: tuple[tuple[float, float], ...] = (
    (-0.8660254037844386, 0.5),
    (-0.8660254037844386, -0.5),
)

HEX_7_SHIFTS: tuple[tuple[float, float], ...] = (
    (0.0, 0.0),
    (0.0, 1.0),
    (0.0, -1.0),
    (0.8660254037844386, 0.5),
    (0.8660254037844386, -0.5),
    (-0.8660254037844386, 0.5),
    (-0.8660254037844386, -0.5),
)


def clip_surface_to_kept_neighbors(
    sp_dense: np.ndarray,
    st_dense: np.ndarray,
    snorm_blur: np.ndarray,
    p_lam: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Replicate & clip surface mesh to the inner half of the 4 non-front hexagonal neighbors."""
    all_v: list[np.ndarray] = []
    all_t: list[np.ndarray] = []
    all_n: list[np.ndarray] = []
    all_f: list[np.ndarray] = []
    v_offset = 0

    for nx_k, ny_k in KEPT_NEIGHBOR_DIRS:
        cx_k, cy_k = nx_k * p_lam, ny_k * p_lam
        verts_k = sp_dense + np.array([cx_k, cy_k, 0.0], dtype=np.float64)
        s = (verts_k[:, 0] - cx_k) * nx_k + (verts_k[:, 1] - cy_k) * ny_k

        out_verts = list(verts_k)
        out_norms = list(snorm_blur)
        out_s = list(s)
        edge_cache: dict[tuple[int, int], int] = {}

        def _interp_edge(ia: int, ib: int) -> int:
            key = (ia, ib) if ia < ib else (ib, ia)
            idx = edge_cache.get(key)
            if idx is not None:
                return idx
            sa, sb = out_s[ia], out_s[ib]
            alpha = -sa / (sb - sa)
            p_new = out_verts[ia] + alpha * (out_verts[ib] - out_verts[ia])
            n_new = out_norms[ia] + alpha * (out_norms[ib] - out_norms[ia])
            idx = len(out_verts)
            out_verts.append(p_new)
            out_norms.append(n_new)
            out_s.append(0.0)
            edge_cache[key] = idx
            return idx

        kept_tris: list[tuple[int, int, int]] = []
        for a, b, c in st_dense:
            ia, ib, ic = int(a), int(b), int(c)
            inside = [s[ia] <= 0.0, s[ib] <= 0.0, s[ic] <= 0.0]
            nin = sum(inside)
            if nin == 0:
                continue
            if nin == 3:
                kept_tris.append((ia, ib, ic))
            elif nin == 1:
                idx_list = [ia, ib, ic]
                pos = inside.index(True)
                v0 = idx_list[pos]
                v1 = idx_list[(pos + 1) % 3]
                v2 = idx_list[(pos + 2) % 3]
                kept_tris.append((v0, _interp_edge(v0, v1), _interp_edge(v0, v2)))
            else:
                idx_list = [ia, ib, ic]
                pos = inside.index(False)
                v_out = idx_list[pos]
                v1 = idx_list[(pos + 1) % 3]
                v2 = idx_list[(pos + 2) % 3]
                m1 = _interp_edge(v1, v_out)
                m2 = _interp_edge(v2, v_out)
                kept_tris.append((v1, v2, m2))
                kept_tris.append((v1, m2, m1))

        if not kept_tris:
            continue
        v_arr = np.asarray(out_verts, dtype=np.float64)
        t_arr = np.asarray(kept_tris, dtype=np.uint32)
        n_arr = np.asarray(out_norms, dtype=np.float64)
        s_arr = np.asarray(out_s, dtype=np.float64)
        used, inv = np.unique(t_arr.ravel(), return_inverse=True)
        v_arr = v_arr[used]
        n_arr = n_arr[used]
        s_arr = s_arr[used]
        t_arr = inv.reshape(-1, 3).astype(np.uint32) + v_offset
        v_offset += len(v_arr)
        f_arr = np.clip((s_arr + 0.5 * p_lam) / (0.5 * p_lam), 0.0, 1.0)
        all_v.append(v_arr)
        all_t.append(t_arr)
        all_n.append(n_arr)
        all_f.append(f_arr)

    return np.vstack(all_v), np.vstack(all_t), np.concatenate(all_n), np.concatenate(all_f)


def unify_5cell_surfaces(
    sp_dense: np.ndarray,
    st_dense: np.ndarray,
    snorm_blur: np.ndarray,
    p_lam: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Combine main cell (v_fade=0) and 4 half-clipped neighbor cells into one welded surface mesh."""
    nbr_v, nbr_t, nbr_n, nbr_f = clip_surface_to_kept_neighbors(sp_dense, st_dense, snorm_blur, p_lam)
    all_v = np.vstack([sp_dense, nbr_v])
    all_t = np.vstack([st_dense, nbr_t + len(sp_dense)])
    all_n = np.concatenate([snorm_blur, nbr_n])
    all_f = np.concatenate([np.zeros(len(sp_dense), dtype=np.float64), nbr_f])

    keys = np.round(all_v, 5)
    _, uniq_idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    welded_v = all_v[uniq_idx]
    welded_n = all_n[uniq_idx]
    welded_f = all_f[uniq_idx]
    welded_t = inv[all_t].astype(np.uint32)
    return welded_v, welded_t, welded_n, welded_f


def compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Compute area-weighted smooth vertex normals for triangle meshes."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vnorm = np.zeros_like(verts, dtype=np.float64)
    np.add.at(vnorm, tris[:, 0], fn)
    np.add.at(vnorm, tris[:, 1], fn)
    np.add.at(vnorm, tris[:, 2], fn)
    lens = np.linalg.norm(vnorm, axis=1, keepdims=True)
    vnorm = np.divide(vnorm, np.maximum(lens, 1e-12))
    bad = (lens[:, 0] < 1e-12)
    if np.any(bad):
        vnorm[bad] = np.array([0.0, 1.0, 0.0])
    return vnorm.astype(np.float32)


def inside_hex_unit_cell(x: np.ndarray, y: np.ndarray, p_nm: float, margin: float = 1.0) -> np.ndarray:
    """Check whether (x, y) lies inside the COMSOL hexagonal unit cell (flat edges at y=+-P/2)."""
    ax = np.abs(x)
    ay = np.abs(y)
    half_p = 0.5 * p_nm - margin
    return (ay <= half_p) & (0.8660254037844386 * ax + 0.5 * ay <= half_p)


def trace_3d_streamlines(
    p_vol: np.ndarray,
    ex: np.ndarray,
    ey: np.ndarray,
    ez: np.ndarray,
    norm_e: np.ndarray,
    p_lam: float,
    r_lam: float,
    z_max_lam: float = 2200.0 / LAM_L_NM,
    d_min: float = 2.5 / LAM_L_NM,
    d_max: float = 42.0 / LAM_L_NM,
    gamma: float = 0.70,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Integrate 3D streamlines in SERS_Volume via RK4 in scale-free lambda_L units.
    Density, lower/upper spacing bounds, and arc length are all governed by log10(|E|/E0).
    Returns (verts_xyz, line_indices, normE_at_verts).
    """
    z_center = r_lam + (5.0 / LAM_L_NM)

    keep = p_vol[:, 2] <= (z_max_lam + 300.0 / LAM_L_NM)
    pts_sub = p_vol[keep]
    vec_sub = np.column_stack([ex[keep], ey[keep], ez[keep], norm_e[keep]])

    # De-duplicate near-coincident boundary nodes
    _, uniq_idx = np.unique(np.round(pts_sub, 5), axis=0, return_index=True)
    pts_sub = pts_sub[uniq_idx]
    vec_sub = vec_sub[uniq_idx]

    # Build deduplicated 7-cell periodic point cloud with averaged boundary vectors
    pts_pad = np.vstack([
        pts_sub + np.array([sx * p_lam, sy * p_lam, 0.0], dtype=np.float64)
        for sx, sy in HEX_7_SHIFTS
    ])
    vec_pad = np.vstack([vec_sub for _ in HEX_7_SHIFTS])
    keys_pad = np.round(pts_pad, 5)
    _, u_idx_pad, inv_pad = np.unique(keys_pad, axis=0, return_index=True, return_inverse=True)
    pts_pad_u = pts_pad[u_idx_pad]
    cnt_pad = np.bincount(inv_pad).astype(np.float64)
    vec_pad_u = np.zeros((len(u_idx_pad), 4), dtype=np.float64)
    for c_idx in range(4):
        np.add.at(vec_pad_u[:, c_idx], inv_pad, vec_pad[:, c_idx])
        vec_pad_u[:, c_idx] /= cnt_pad

    print(f"[stream3d] Building periodic (f1, f2, z) lookup grid from {len(pts_pad_u)} 7-cell nodes...", flush=True)
    pt_tree = cKDTree(pts_pad_u)
    rad_hex = p_lam / np.sqrt(3.0)
    a1y = p_lam
    a2x = 0.8660254037844386 * p_lam
    a2y = 0.5 * p_lam
    n1, n2, nz = 72, 72, 96
    f1_grid = np.arange(n1, dtype=np.float64) / n1
    f2_grid = np.arange(n2, dtype=np.float64) / n2
    gz = np.linspace(0.0, z_max_lam + 40.0 / LAM_L_NM, nz)
    F1, F2, GZ = np.meshgrid(f1_grid, f2_grid, gz, indexing="ij")
    gx_raw = F2.ravel() * a2x
    gy_raw = F1.ravel() * a1y + F2.ravel() * a2y
    # Wrap every lattice node into the central hexagon before IDW lookup so all neighbors are inside the 7-cell cloud
    f2_w = gx_raw / a2x
    f1_w = (gy_raw - f2_w * a2y) / a1y
    f1_w -= np.round(f1_w)
    f2_w -= np.round(f2_w)
    xw_g = f2_w * a2x
    yw_g = f1_w * a1y + f2_w * a2y
    best_r2 = xw_g * xw_g + yw_g * yw_g
    bx_g = xw_g.copy()
    by_g = yw_g.copy()
    for sx in (-1, 0, 1):
        for sy in (-1, 0, 1):
            if sx == 0 and sy == 0:
                continue
            tx = xw_g + sy * a2x
            ty = yw_g + sx * a1y + sy * a2y
            r2 = tx * tx + ty * ty
            better = r2 < best_r2
            best_r2 = np.where(better, r2, best_r2)
            bx_g = np.where(better, tx, bx_g)
            by_g = np.where(better, ty, by_g)
    gpts = np.column_stack([bx_g, by_g, GZ.ravel()])
    dists, idxs = pt_tree.query(gpts, k=6, workers=-1)
    w = 1.0 / np.maximum(dists, 1e-5) ** 2
    w /= np.sum(w, axis=1, keepdims=True)
    grid_vals = np.sum(vec_pad_u[idxs] * w[:, :, None], axis=1).reshape(n1, n2, nz, 4)

    dz_g = float(gz[1] - gz[0])
    z0_g = float(gz[0])
    print("[stream3d] Periodic grid ready.", flush=True)

    def _wrap_to_hex(x: float, y: float) -> tuple[float, float]:
        """Wrap (x, y) into the COMSOL central hexagonal cell (flat edges y=+-P/2, corners x=+-P/sqrt(3))."""
        a1 = np.array([0.0, p_lam])
        a2 = np.array([0.8660254037844386 * p_lam, 0.5 * p_lam])
        f2 = x / a2[0]
        f1 = (y - f2 * a2[1]) / a1[1]
        f1 -= np.round(f1)
        f2 -= np.round(f2)
        xw = f1 * a1[0] + f2 * a2[0]
        yw = f1 * a1[1] + f2 * a2[1]
        best_r2 = xw * xw + yw * yw
        bx, by = xw, yw
        for sx in (-1, 0, 1):
            for sy in (-1, 0, 1):
                if sx == 0 and sy == 0:
                    continue
                tx = xw + sx * a1[0] + sy * a2[0]
                ty = yw + sx * a1[1] + sy * a2[1]
                r2 = tx * tx + ty * ty
                if r2 < best_r2:
                    best_r2 = r2
                    bx, by = tx, ty
        return float(bx), float(by)

    def _sample_grid(pt: np.ndarray) -> np.ndarray:
        f2 = float(pt[0]) / a2x
        f1 = (float(pt[1]) - f2 * a2y) / a1y
        u1 = f1 - np.floor(f1)
        u2 = f2 - np.floor(f2)
        if u1 < 0.0 or u1 >= 1.0:
            u1 = 0.0
        if u2 < 0.0 or u2 >= 1.0:
            u2 = 0.0
        s1 = u1 * n1
        s2 = u2 * n2
        i1 = int(s1) % n1
        i2 = int(s2) % n2
        i1p = (i1 + 1) % n1
        i2p = (i2 + 1) % n2
        t1 = s1 - np.floor(s1)
        t2 = s2 - np.floor(s2)
        fz = (float(pt[2]) - z0_g) / dz_g
        if fz < 0.0 or fz >= nz - 1:
            return np.array([np.nan, np.nan, np.nan, np.nan])
        iz = int(fz)
        tz = fz - iz
        c00 = grid_vals[i1, i2, iz] * (1.0 - t1) + grid_vals[i1p, i2, iz] * t1
        c01 = grid_vals[i1, i2, iz + 1] * (1.0 - t1) + grid_vals[i1p, i2, iz + 1] * t1
        c10 = grid_vals[i1, i2p, iz] * (1.0 - t1) + grid_vals[i1p, i2p, iz] * t1
        c11 = grid_vals[i1, i2p, iz + 1] * (1.0 - t1) + grid_vals[i1p, i2p, iz + 1] * t1
        c0 = c00 * (1.0 - t2) + c10 * t2
        c1 = c01 * (1.0 - t2) + c11 * t2
        return c0 * (1.0 - tz) + c1 * tz

    # Log-magnitude normalization matching [0.3, 30.0] colorbar
    log_lo, log_hi = np.log10(0.3), np.log10(30.0)

    def _t_norm(val: float) -> float:
        return float(np.clip((np.log10(max(val, 1e-6)) - log_lo) / (log_hi - log_lo), 0.0, 1.0))

    def _sep_dist(val: float, v_fade: float = 0.0) -> float:
        t = _t_norm(val)
        base = d_max - (d_max - d_min) * (t ** gamma)
        return base * (1.0 + 2.5 * (v_fade ** 1.2))

    def _in_single_hex(x: float, y: float, margin: float = 0.0) -> bool:
        ax = abs(x)
        ay = abs(y)
        hp = 0.5 * p_lam - margin
        return (ay <= hp) and (0.8660254037844386 * ax + 0.5 * ay <= hp)

    def _cell_vfade(x: float, y: float) -> tuple[bool, float]:
        """Return (is_in_valid_domain, v_fade in [0,1] where 0=opaque, 1=transparent at p/2)."""
        if _in_single_hex(x, y):
            return True, 0.0
        for nx_k, ny_k in KEPT_NEIGHBOR_DIRS:
            cx_k, cy_k = nx_k * p_lam, ny_k * p_lam
            lx, ly = x - cx_k, y - cy_k
            if _in_single_hex(lx, ly):
                s = lx * nx_k + ly * ny_k
                if s <= 0.0:
                    v_fade = float(np.clip((s + 0.5 * p_lam) / (0.5 * p_lam), 0.0, 1.0))
                    return True, v_fade
                return False, 1.0
        for nx_k, ny_k in FRONT_NEIGHBOR_DIRS:
            cx_k, cy_k = nx_k * p_lam, ny_k * p_lam
            lx, ly = x - cx_k, y - cy_k
            if _in_single_hex(lx, ly):
                s = lx * nx_k + ly * ny_k
                if s <= 0.0:
                    v_lin = float(np.clip((s + 0.5 * p_lam) / (0.5 * p_lam), 0.0, 1.0))
                    # Higher fade power (3.5 vs 1.6) in the 2 front cells
                    v_lut = 1.0 - ((1.0 - v_lin) ** (3.5 / 1.6))
                    return True, v_lut
                return False, 1.0
        return False, 1.0

    # 1. Generate organic 3D quasi-random Halton candidate seeds (in lambda_L units)
    sampler = qmc.Halton(d=3, scramble=True, seed=42)
    halton_u = sampler.random(n=3500)
    seeds_halton = np.column_stack([
        (halton_u[:, 0] * 2.0 - 1.0) * rad_hex,
        (halton_u[:, 1] * 2.0 - 1.0) * rad_hex,
        (3.0 / LAM_L_NM) + halton_u[:, 2] * (z_max_lam - 12.0 / LAM_L_NM),
    ])

    # 2. Pull jittered high-field air mesh nodes (lowered density)
    rng = np.random.default_rng(7)
    hi_mask = (vec_sub[:, 3] > 0.5) & (pts_sub[:, 2] <= z_max_lam - 12.0 / LAM_L_NM)
    hi_pts = pts_sub[hi_mask]
    if len(hi_pts) > 2500:
        hi_idx = rng.choice(len(hi_pts), size=2500, replace=False)
        hi_pts = hi_pts[hi_idx]
    hi_pts = hi_pts + rng.normal(0.0, 2.0 / LAM_L_NM, size=hi_pts.shape)

    base_seeds = np.vstack([hi_pts, seeds_halton])
    dist_sph = np.sqrt(base_seeds[:, 0] ** 2 + base_seeds[:, 1] ** 2 + (base_seeds[:, 2] - z_center) ** 2)
    valid_base = (
        (dist_sph > r_lam + 4.0 / LAM_L_NM)
        & (base_seeds[:, 2] > 3.0 / LAM_L_NM)
        & (base_seeds[:, 2] < z_max_lam - 8.0 / LAM_L_NM)
        & inside_hex_unit_cell(base_seeds[:, 0], base_seeds[:, 1], p_lam, margin=5.0 / LAM_L_NM)
    )
    base_seeds = base_seeds[valid_base]

    # Evaluate field at main-cell seeds and sort highest -> lowest
    sd, si = pt_tree.query(base_seeds, k=6, workers=-1)
    sw = 1.0 / np.maximum(sd, 1e-5) ** 2
    sw /= np.sum(sw, axis=1, keepdims=True)
    s_vals = np.sum(vec_pad_u[si] * sw[:, :, None], axis=1)
    s_ok = np.all(np.isfinite(s_vals), axis=1) & (s_vals[:, 3] > 0.15)
    main_seeds = base_seeds[s_ok]
    main_norm = s_vals[s_ok, 3]
    main_order = np.argsort(-main_norm)
    main_seeds = main_seeds[main_order]
    main_norm = main_norm[main_order]

    # Build neighbor-cell seeds strictly inside the kept inner half (s <= 0), sorted highest -> lowest
    nbr_seeds_list = []
    nbr_norms_list = []
    for nx_k, ny_k in KEPT_NEIGHBOR_DIRS:
        cx_k, cy_k = nx_k * p_lam, ny_k * p_lam
        s_dot = main_seeds[:, 0] * nx_k + main_seeds[:, 1] * ny_k
        keep_half = s_dot <= -4.0 / LAM_L_NM
        if np.any(keep_half):
            shifted = main_seeds[keep_half].copy()
            shifted[:, 0] += cx_k
            shifted[:, 1] += cy_k
            nbr_seeds_list.append(shifted)
            nbr_norms_list.append(main_norm[keep_half])
    if nbr_seeds_list:
        nbr_seeds = np.vstack(nbr_seeds_list)
        nbr_norm = np.concatenate(nbr_norms_list)
        nbr_order = np.argsort(-nbr_norm)
        nbr_seeds = nbr_seeds[nbr_order]
        nbr_norm = nbr_norm[nbr_order]
    else:
        nbr_seeds = np.zeros((0, 3), dtype=np.float64)
        nbr_norm = np.zeros(0, dtype=np.float64)

    # Priority order: ALL main-cell seeds (high->low) FIRST, then ALL kept-neighbor seeds (high->low)
    seeds_arr = np.vstack([main_seeds, nbr_seeds])
    s_norm = np.concatenate([main_norm, nbr_norm])

    # O(1) 3D spatial hash grid (~0.020 lambda_L cells)
    cell_sz = 16.0 / LAM_L_NM
    inv_cell = 1.0 / cell_sz
    spatial_bins: dict[tuple[int, int, int], list[np.ndarray]] = {}

    def _too_close(pt: np.ndarray, target_d: float) -> bool:
        t2 = target_d * target_d
        bx, by, bz = int(pt[0] * inv_cell), int(pt[1] * inv_cell), int(pt[2] * inv_cell)
        rng_c = int(np.ceil(target_d * inv_cell))
        px, py, pz = float(pt[0]), float(pt[1]), float(pt[2])
        for ix in range(bx - rng_c, bx + rng_c + 1):
            for iy in range(by - rng_c, by + rng_c + 1):
                for iz in range(bz - rng_c, bz + rng_c + 1):
                    bucket = spatial_bins.get((ix, iy, iz))
                    if bucket:
                        for q in bucket:
                            dx = px - q[0]
                            dy = py - q[1]
                            dz = pz - q[2]
                            if dx * dx + dy * dy + dz * dz < t2:
                                return True
        return False

    def _insert_pts(pts_list: list[np.ndarray]) -> None:
        for q in pts_list:
            key = (int(q[0] * inv_cell), int(q[1] * inv_cell), int(q[2] * inv_cell))
            spatial_bins.setdefault(key, []).append(q)

    def _dir(pt: np.ndarray) -> tuple[np.ndarray | None, float]:
        val = _sample_grid(pt)
        if not np.all(np.isfinite(val)):
            return None, 0.0
        v = val[:3]
        mag = float(np.linalg.norm(v))
        if mag < 1e-10:
            return None, float(val[3])
        return v / mag, float(val[3])

    def _valid_pt(pt: np.ndarray) -> bool:
        if pt[2] < 1.5 / LAM_L_NM or pt[2] > z_max_lam:
            return False
        in_5, _ = _cell_vfade(float(pt[0]), float(pt[1]))
        if not in_5:
            return False
        xw, yw = _wrap_to_hex(float(pt[0]), float(pt[1]))
        dsph = float(np.sqrt(xw ** 2 + yw ** 2 + (pt[2] - z_center) ** 2))
        return dsph > r_lam + 2.0 / LAM_L_NM

    def _integrate(
        start: np.ndarray,
        sign: float,
        max_arc_lam: float = 4.0,
        other_arr: np.ndarray | None = None,
    ):
        pts_buf = np.empty((400, 3), dtype=np.float64)
        vals_out: list[float] = []
        n_out = 0
        cur = start.copy()
        arc = 0.0
        left_origin = False
        for step in range(400):
            k1, n1 = _dir(cur)
            if k1 is None:
                break
            step_lam = (10.0 - 5.5 * _t_norm(n1)) / LAM_L_NM
            if arc + step_lam > max_arc_lam:
                break
            k1 *= sign
            p2 = cur + 0.5 * step_lam * k1
            k2, _ = _dir(p2)
            if k2 is None:
                break
            k2 *= sign
            p3 = cur + 0.5 * step_lam * k2
            k3, _ = _dir(p3)
            if k3 is None:
                break
            k3 *= sign
            p4 = cur + step_lam * k3
            k4, _ = _dir(p4)
            if k4 is None:
                break
            k4 *= sign
            nxt = cur + (step_lam / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            if nxt[2] < 1.5 / LAM_L_NM or nxt[2] > z_max_lam:
                break
            in_5, vf_next = _cell_vfade(float(nxt[0]), float(nxt[1]))
            if not in_5:
                break
            xw, yw = _wrap_to_hex(float(nxt[0]), float(nxt[1]))
            if xw * xw + yw * yw + (nxt[2] - z_center) ** 2 <= (r_lam + 2.0 / LAM_L_NM) ** 2:
                break
            _, nn = _dir(nxt)
            val_next = nn if nn > 0 else n1
            d_req = 0.85 * _sep_dist(val_next, vf_next)
            d_req_sq = d_req * d_req
            if step > 2 and _too_close(nxt, d_req):
                break
            d0_sq = float(np.sum((nxt - start) ** 2))
            if not left_origin:
                if d0_sq > (1.25 * d_req) ** 2:
                    left_origin = True
            elif d0_sq < d_req_sq:
                break
            n_skip = max(6, int(np.ceil(1.35 * d_req / max(step_lam, 1e-6))))
            if n_out > n_skip:
                diff = pts_buf[:n_out - n_skip] - nxt
                if float(np.min(np.einsum("ij,ij->i", diff, diff))) < d_req_sq:
                    break
            if other_arr is not None and n_out > n_skip and len(other_arr) > n_skip:
                diff_o = other_arr[n_skip:] - nxt
                if float(np.min(np.einsum("ij,ij->i", diff_o, diff_o))) < d_req_sq:
                    break
            pts_buf[n_out] = nxt
            vals_out.append(val_next)
            n_out += 1
            cur = nxt
            arc += step_lam
        return [pts_buf[i].copy() for i in range(n_out)], vals_out

    try:
        import cupy as cp
        _HAS_CUPY = True
    except Exception:
        _HAS_CUPY = False

    def _integrate_batch_gpu(seeds_in: np.ndarray, sign_val: float, max_steps: int = 400) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Integrate N streamlines in parallel on RTX 4060 Ti via CuPy RawKernel."""
        kernel_src = r'''
        extern "C" __global__
        void rk4_stream_kernel(
            const float* __restrict__ grid, int n1, int n2, int nz,
            float z0_g, float dz_g,
            float p_lam, float r_lam, float z_center, float z_max_lam, float lam_l,
            float log_lo, float log_hi, float d_min, float d_max, float gamma,
            const float* __restrict__ seeds, int N, float sign_val, int max_steps,
            float* __restrict__ out_pts, float* __restrict__ out_vals, int* __restrict__ out_lens
        ) {
            int idx = blockDim.x * blockIdx.x + threadIdx.x;
            if (idx >= N) return;

            float cx = seeds[idx * 3 + 0];
            float cy = seeds[idx * 3 + 1];
            float cz = seeds[idx * 3 + 2];
            float sx0 = cx, sy0 = cy, sz0 = cz;
            int left_origin = 0;
            int n_out = 0;

            auto wrap_hex = [&](float x, float y, float& xw, float& yw) {
                float a1y = p_lam;
                float a2x = 0.8660254037844386f * p_lam;
                float a2y = 0.5f * p_lam;
                float f2 = x / a2x;
                float f1 = (y - f2 * a2y) / a1y;
                f1 -= roundf(f1);
                f2 -= roundf(f2);
                xw = f2 * a2x;
                yw = f1 * a1y + f2 * a2y;
                float best_r2 = xw * xw + yw * yw;
                float bx = xw, by = yw;
                for (int sx = -1; sx <= 1; ++sx) {
                    for (int sy = -1; sy <= 1; ++sy) {
                        if (sx == 0 && sy == 0) continue;
                        float tx = xw + sy * a2x;
                        float ty = yw + sx * a1y + sy * a2y;
                        float r2 = tx * tx + ty * ty;
                        if (r2 < best_r2) { best_r2 = r2; bx = tx; by = ty; }
                    }
                }
                xw = bx; yw = by;
            };

            auto in_5cell = [&](float x, float y, float& v_fade) -> bool {
                float hp = 0.5f * p_lam;
                float ax = fabsf(x), ay = fabsf(y);
                if (ay <= hp && 0.8660254037844386f * ax + 0.5f * ay <= hp) {
                    v_fade = 0.0f;
                    return true;
                }
                const float nx_arr[6] = {0.0f, 0.0f, 0.8660254037844386f, 0.8660254037844386f, -0.8660254037844386f, -0.8660254037844386f};
                const float ny_arr[6] = {1.0f, -1.0f, 0.5f, -0.5f, 0.5f, -0.5f};
                for (int k = 0; k < 6; ++k) {
                    float lx = x - nx_arr[k] * p_lam;
                    float ly = y - ny_arr[k] * p_lam;
                    float lax = fabsf(lx), lay = fabsf(ly);
                    if (lay <= hp && 0.8660254037844386f * lax + 0.5f * lay <= hp) {
                        float s = lx * nx_arr[k] + ly * ny_arr[k];
                        if (s <= 0.0f) {
                            float v_lin = fminf(fmaxf((s + hp) / hp, 0.0f), 1.0f);
                            v_fade = (k < 4) ? v_lin : (1.0f - powf(1.0f - v_lin, 2.1875f));
                            return true;
                        }
                        return false;
                    }
                }
                return false;
            };

            auto sample_dir = [&](float x, float y, float z, float& vx, float& vy, float& vz, float& nmag) -> bool {
                float a1y = p_lam;
                float a2x = 0.8660254037844386f * p_lam;
                float a2y = 0.5f * p_lam;
                float f2 = x / a2x;
                float f1 = (y - f2 * a2y) / a1y;
                float u1 = f1 - floorf(f1);
                float u2 = f2 - floorf(f2);
                if (u1 < 0.0f || u1 >= 1.0f) u1 = 0.0f;
                if (u2 < 0.0f || u2 >= 1.0f) u2 = 0.0f;
                float s1 = u1 * (float)n1;
                float s2 = u2 * (float)n2;
                int i1 = ((int)s1) % n1;
                int i2 = ((int)s2) % n2;
                int i1p = (i1 + 1) % n1;
                int i2p = (i2 + 1) % n2;
                float t1 = s1 - floorf(s1);
                float t2 = s2 - floorf(s2);
                float fz = (z - z0_g) / dz_g;
                if (fz < 0.0f || fz >= nz - 1) return false;
                int iz = (int)fz;
                float tz = fz - iz;
                float out4[4];
                int s00 = ((i1  * n2 + i2 ) * nz + iz) * 4;
                int s10 = ((i1p * n2 + i2 ) * nz + iz) * 4;
                int s01 = ((i1  * n2 + i2p) * nz + iz) * 4;
                int s11 = ((i1p * n2 + i2p) * nz + iz) * 4;
                for (int c = 0; c < 4; ++c) {
                    float c00 = grid[s00 + c] * (1.0f - t1) + grid[s10 + c] * t1;
                    float c01 = grid[s00 + 4 + c] * (1.0f - t1) + grid[s10 + 4 + c] * t1;
                    float c10 = grid[s01 + c] * (1.0f - t1) + grid[s11 + c] * t1;
                    float c11 = grid[s01 + 4 + c] * (1.0f - t1) + grid[s11 + 4 + c] * t1;
                    float c0 = c00 * (1.0f - t2) + c10 * t2;
                    float c1 = c01 * (1.0f - t2) + c11 * t2;
                    out4[c] = c0 * (1.0f - tz) + c1 * tz;
                }
                if (!isfinite(out4[0]) || !isfinite(out4[1]) || !isfinite(out4[2]) || !isfinite(out4[3])) return false;
                float m = sqrtf(out4[0]*out4[0] + out4[1]*out4[1] + out4[2]*out4[2]);
                nmag = out4[3];
                if (m < 1e-10f) return false;
                vx = out4[0] / m; vy = out4[1] / m; vz = out4[2] / m;
                return true;
            };

            float arc = 0.0f;
            for (int step = 0; step < max_steps; ++step) {
                float k1x, k1y, k1z, n1;
                if (!sample_dir(cx, cy, cz, k1x, k1y, k1z, n1)) break;
                float t1 = fminf(fmaxf((log10f(fmaxf(n1, 1e-6f)) - log_lo) / (log_hi - log_lo), 0.0f), 1.0f);
                float step_lam = (10.0f - 5.5f * t1) / lam_l;
                if (arc + step_lam > 4.0f) break;
                k1x *= sign_val; k1y *= sign_val; k1z *= sign_val;

                float k2x, k2y, k2z, n2;
                if (!sample_dir(cx + 0.5f*step_lam*k1x, cy + 0.5f*step_lam*k1y, cz + 0.5f*step_lam*k1z, k2x, k2y, k2z, n2)) break;
                k2x *= sign_val; k2y *= sign_val; k2z *= sign_val;

                float k3x, k3y, k3z, n3;
                if (!sample_dir(cx + 0.5f*step_lam*k2x, cy + 0.5f*step_lam*k2y, cz + 0.5f*step_lam*k2z, k3x, k3y, k3z, n3)) break;
                k3x *= sign_val; k3y *= sign_val; k3z *= sign_val;

                float k4x, k4y, k4z, n4;
                if (!sample_dir(cx + step_lam*k3x, cy + step_lam*k3y, cz + step_lam*k3z, k4x, k4y, k4z, n4)) break;
                k4x *= sign_val; k4y *= sign_val; k4z *= sign_val;

                float nx_p = cx + (step_lam / 6.0f) * (k1x + 2.0f*k2x + 2.0f*k3x + k4x);
                float ny_p = cy + (step_lam / 6.0f) * (k1y + 2.0f*k2y + 2.0f*k3y + k4y);
                float nz_p = cz + (step_lam / 6.0f) * (k1z + 2.0f*k2z + 2.0f*k3z + k4z);

                if (nz_p < 1.5f / lam_l || nz_p > z_max_lam) break;
                float vf = 0.0f;
                if (!in_5cell(nx_p, ny_p, vf)) break;
                float xw, yw;
                wrap_hex(nx_p, ny_p, xw, yw);
                float dsph2 = xw*xw + yw*yw + (nz_p - z_center)*(nz_p - z_center);
                float rmin = r_lam + 2.0f / lam_l;
                if (dsph2 <= rmin * rmin) break;

                float dkx, dky, dkz, nn = 0.0f;
                sample_dir(nx_p, ny_p, nz_p, dkx, dky, dkz, nn);
                float val_next = (nn > 0.0f) ? nn : n1;
                float tn = fminf(fmaxf((log10f(fmaxf(val_next, 1e-6f)) - log_lo) / (log_hi - log_lo), 0.0f), 1.0f);
                float d_req = 0.85f * (d_max - (d_max - d_min) * powf(tn, gamma)) * (1.0f + 2.5f * powf(vf, 1.2f));
                float d_req_sq = d_req * d_req;

                float dx0 = nx_p - sx0, dy0 = ny_p - sy0, dz0 = nz_p - sz0;
                float d0_sq = dx0*dx0 + dy0*dy0 + dz0*dz0;
                if (!left_origin) {
                    if (d0_sq > 1.5625f * d_req_sq) left_origin = 1;
                } else if (d0_sq < d_req_sq) {
                    break;
                }

                int n_skip = max(6, (int)ceilf(1.35f * d_req / fmaxf(step_lam, 1e-6f)));
                if (n_out > n_skip) {
                    bool self_hit = false;
                    int base_o = idx * max_steps;
                    for (int q = 0; q < n_out - n_skip; ++q) {
                        float qx = out_pts[(base_o + q) * 3 + 0];
                        float qy = out_pts[(base_o + q) * 3 + 1];
                        float qz = out_pts[(base_o + q) * 3 + 2];
                        float ddx = nx_p - qx, ddy = ny_p - qy, ddz = nz_p - qz;
                        if (ddx*ddx + ddy*ddy + ddz*ddz < d_req_sq) { self_hit = true; break; }
                    }
                    if (self_hit) break;
                }

                int widx = idx * max_steps + n_out;
                out_pts[widx * 3 + 0] = nx_p;
                out_pts[widx * 3 + 1] = ny_p;
                out_pts[widx * 3 + 2] = nz_p;
                out_vals[widx] = val_next;
                n_out++;
                cx = nx_p; cy = ny_p; cz = nz_p;
                arc += step_lam;
            }
            out_lens[idx] = n_out;
        }
        '''
        kern = cp.RawKernel(kernel_src, "rk4_stream_kernel", options=("--std=c++14",))
        N = len(seeds_in)
        g_gpu = cp.asarray(np.ascontiguousarray(grid_vals, dtype=np.float32))
        s_gpu = cp.asarray(np.ascontiguousarray(seeds_in, dtype=np.float32))
        out_pts = cp.empty((N, max_steps, 3), dtype=np.float32)
        out_vals = cp.empty((N, max_steps), dtype=np.float32)
        out_lens = cp.empty((N,), dtype=np.int32)
        threads = 128
        blocks = (N + threads - 1) // threads
        kern(
            (blocks,), (threads,),
            (
                g_gpu, np.int32(n1), np.int32(n2), np.int32(nz),
                np.float32(z0_g), np.float32(dz_g),
                np.float32(p_lam), np.float32(r_lam), np.float32(z_center),
                np.float32(z_max_lam), np.float32(LAM_L_NM),
                np.float32(log_lo), np.float32(log_hi),
                np.float32(d_min), np.float32(d_max), np.float32(gamma),
                s_gpu, np.int32(N), np.float32(sign_val), np.int32(max_steps),
                out_pts, out_vals, out_lens,
            ),
        )
        return out_pts.get(), out_vals.get(), out_lens.get()

    all_verts: list[np.ndarray] = []
    all_norms: list[float] = []
    all_segs: list[tuple[int, int]] = []
    streamline_queue: list[tuple[list[np.ndarray], list[float]]] = []
    n_lines = 0

    def _trim_and_register(seed: np.ndarray, n0: float, fwd_p: list[np.ndarray], fwd_n: list[float], bwd_p: list[np.ndarray], bwd_n: list[float]) -> bool:
        nonlocal n_lines
        _, vf0 = _cell_vfade(float(seed[0]), float(seed[1]))
        if _too_close(seed, _sep_dist(float(n0), vf0)):
            return False
        kept_fwd_p, kept_fwd_n = [], []
        for step, (pt, val) in enumerate(zip(fwd_p, fwd_n)):
            _, vf = _cell_vfade(float(pt[0]), float(pt[1]))
            if step > 2 and _too_close(pt, 0.85 * _sep_dist(float(val), vf)):
                break
            kept_fwd_p.append(pt)
            kept_fwd_n.append(float(val))
        kept_bwd_p, kept_bwd_n = [], []
        for step, (pt, val) in enumerate(zip(bwd_p, bwd_n)):
            _, vf = _cell_vfade(float(pt[0]), float(pt[1]))
            if step > 2 and _too_close(pt, 0.85 * _sep_dist(float(val), vf)):
                break
            kept_bwd_p.append(pt)
            kept_bwd_n.append(float(val))

        full_p = list(reversed(kept_bwd_p)) + [seed] + kept_fwd_p
        full_n = list(reversed(kept_bwd_n)) + [float(n0)] + kept_fwd_n
        if len(full_p) < 5:
            return False

        base = len(all_verts)
        all_verts.extend(full_p)
        all_norms.extend(full_n)
        for i in range(len(full_p) - 1):
            all_segs.append((base + i, base + i + 1))

        _insert_pts(full_p[::2])
        streamline_queue.append((full_p, full_n))
        n_lines += 1
        return True

    def _accept_streamline(seed: np.ndarray, n0: float) -> bool:
        _, vf0 = _cell_vfade(float(seed[0]), float(seed[1]))
        if _too_close(seed, _sep_dist(float(n0), vf0)):
            return False
        fwd_p, fwd_n = _integrate(seed, +1.0, max_arc_lam=4.0)
        fwd_arr = np.asarray(fwd_p, dtype=np.float64) if fwd_p else None
        bwd_p, bwd_n = _integrate(seed, -1.0, max_arc_lam=4.0, other_arr=fwd_arr)
        return _trim_and_register(seed, n0, fwd_p, fwd_n, bwd_p, bwd_n)

    # Pass 1: Global high-|E| + Halton seeds (GPU-batched RK4 if CuPy available)
    if _HAS_CUPY and len(seeds_arr) > 0:
        print(f"[stream3d] Running GPU RK4 batch for {len(seeds_arr)} Pass 1 seeds on RTX 4060 Ti...", flush=True)
        fp_all, fn_all, fl_all = _integrate_batch_gpu(seeds_arr, +1.0, max_steps=400)
        bp_all, bn_all, bl_all = _integrate_batch_gpu(seeds_arr, -1.0, max_steps=400)
        print("[stream3d] GPU RK4 batch complete; pruning overlaps...", flush=True)
        for i in range(len(seeds_arr)):
            lf, lb = int(fl_all[i]), int(bl_all[i])
            fwd_p = [fp_all[i, j].astype(np.float64) for j in range(lf)]
            fwd_n = [float(fn_all[i, j]) for j in range(lf)]
            bwd_p = [bp_all[i, j].astype(np.float64) for j in range(lb)]
            bwd_n = [float(bn_all[i, j]) for j in range(lb)]
            _trim_and_register(seeds_arr[i], float(s_norm[i]), fwd_p, fwd_n, bwd_p, bwd_n)
    else:
        for seed, n0 in zip(seeds_arr, s_norm):
            _accept_streamline(seed, float(n0))
    print(f"[stream3d] Pass 1 done: {n_lines} streamlines ({len(all_verts)} verts).", flush=True)

    # Pass 2: Jobard-Lefer gap-filling at exact orthogonal offset 1.05 * d_sep(p)
    q_idx = 0
    while q_idx < len(streamline_queue) and n_lines < 4500:
        pts_line, norms_line = streamline_queue[q_idx]
        q_idx += 1
        for k in range(2, len(pts_line) - 2, 6):
            pt = pts_line[k]
            tang = pts_line[k + 1] - pts_line[k - 1]
            tlen = float(np.linalg.norm(tang))
            if tlen < 1e-9:
                continue
            t_hat = tang / tlen
            ref = np.array([0.0, 0.0, 1.0]) if abs(t_hat[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            n1_hat = np.cross(t_hat, ref)
            n1_hat /= np.linalg.norm(n1_hat)
            n2_hat = np.cross(t_hat, n1_hat)
            _, vf_k = _cell_vfade(float(pt[0]), float(pt[1]))
            d_local = _sep_dist(norms_line[k], vf_k)
            d_gap = 1.05 * d_local
            for ortho in (n1_hat, -n1_hat, n2_hat, -n2_hat):
                cand = pt + d_gap * ortho
                if not _valid_pt(cand) or _too_close(cand, 0.90 * d_local):
                    continue
                _, nc = _dir(cand)
                if nc > 0.15:
                    _accept_streamline(cand, nc)

    all_vfades = [
        _cell_vfade(float(p[0]), float(p[1]))[1]
        for p in all_verts
    ]
    print(f"[stream3d] Generated {n_lines} streamlines ({len(all_segs)} segments, {len(all_verts)} vertices).")
    return (
        np.asarray(all_verts, dtype=np.float32),
        np.asarray(all_segs, dtype=np.uint32),
        np.asarray(all_norms, dtype=np.float32),
        np.asarray(all_vfades, dtype=np.float32),
    )


def extract_surface_iso_contours(
    verts: np.ndarray,
    normals: np.ndarray,
    tris: np.ndarray,
    u_vals: np.ndarray,
    n_levels: int = 25,
    normal_offset: float = 0.45,
) -> tuple[np.ndarray, np.ndarray]:
    """Extract 3D surface iso-contour polylines at n_levels - 1 interior thresholds."""
    thresholds = np.linspace(0.0, 1.0, n_levels + 1)[1:-1]
    u0 = u_vals[tris[:, 0]]
    u1 = u_vals[tris[:, 1]]
    u2 = u_vals[tris[:, 2]]
    umin = np.minimum(np.minimum(u0, u1), u2)
    umax = np.maximum(np.maximum(u0, u1), u2)

    pts_out: list[np.ndarray] = []
    segs_out: list[tuple[int, int]] = []
    edges = ((0, 1), (1, 2), (2, 0))
    v_off = verts + normal_offset * normals

    for thr in thresholds:
        cand = np.where((umin <= thr) & (umax >= thr) & (umax > umin))[0]
        for ti in cand:
            tri = tris[ti]
            cross_pts: list[np.ndarray] = []
            for a, b in edges:
                ia, ib = tri[a], tri[b]
                ua, ub = float(u_vals[ia]), float(u_vals[ib])
                if (ua < thr <= ub) or (ub < thr <= ua):
                    alpha = (thr - ua) / (ub - ua)
                    cross_pts.append(v_off[ia] + alpha * (v_off[ib] - v_off[ia]))
            if len(cross_pts) == 2:
                base = len(pts_out)
                pts_out.extend(cross_pts)
                segs_out.append((base, base + 1))

    if not pts_out:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 2), dtype=np.uint32)
    print(f"[contours] Extracted {len(segs_out)} surface iso-contour segments across {n_levels} levels.")
    return np.asarray(pts_out, dtype=np.float32), np.asarray(segs_out, dtype=np.uint32)


def pack_glb(
    out_path: Path,
    p_nm: float,
    surf_pos: np.ndarray,
    surf_norm: np.ndarray,
    surf_uv: np.ndarray,
    surf_idx: np.ndarray,
    line_pos: np.ndarray,
    line_uv: np.ndarray,
    line_idx: np.ndarray,
    cont_pos: np.ndarray,
    cont_idx: np.ndarray,
    box_pos: np.ndarray,
    box_idx: np.ndarray,
    box_uv: np.ndarray | None = None,
    box_png: bytes | None = None,
    surf_png: bytes = b"",
    surf_emissive_png: bytes = b"",
    line_png: bytes = b"",
    line_emissive_png: bytes = b"",
    label_quads: list[tuple[str, np.ndarray, np.ndarray, np.ndarray, np.ndarray, bytes]] = [],
    nbr_surf_pos: np.ndarray | None = None,
    nbr_surf_norm: np.ndarray | None = None,
    nbr_surf_uv: np.ndarray | None = None,
    nbr_surf_idx: np.ndarray | None = None,
    nbr_surf_png: bytes | None = None,
    nbr_surf_emissive_png: bytes | None = None,
) -> None:
    """Pack surface, contour lines, and streamline meshes into a binary glTF 2.0 (.glb) file."""
    bin_buf = bytearray()
    buffer_views: list[dict] = []
    accessors: list[dict] = []

    def add_bytes(raw: bytes, target: int | None = None) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        off = len(bin_buf)
        bin_buf.extend(raw)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    def add_accessor(arr: np.ndarray, comp_type: int, acc_type: str, target: int, bounds: bool = False) -> int:
        bv_idx = add_bytes(arr.tobytes(), target=target)
        acc: dict = {
            "bufferView": bv_idx,
            "componentType": comp_type,
            "count": int(arr.shape[0]),
            "type": acc_type,
        }
        if bounds:
            acc["min"] = [float(v) for v in arr.min(axis=0)]
            acc["max"] = [float(v) for v in arr.max(axis=0)]
        accessors.append(acc)
        return len(accessors) - 1

    # Textures: 0=surf base (LINEAR 256 smooth), 1=surf emissive (LINEAR 256 smooth),
    #           2=line base (LINEAR), 3=line emissive (LINEAR)
    img_bvs = [add_bytes(b) for b in (surf_png, surf_emissive_png, line_png, line_emissive_png)]
    images = [{"bufferView": bv, "mimeType": "image/png"} for bv in img_bvs]
    samplers = [
        {"magFilter": 9729, "minFilter": 9729, "wrapS": 33071, "wrapT": 33071},  # LINEAR smooth colormap
    ]
    textures = [
        {"sampler": 0, "source": 0},
        {"sampler": 0, "source": 1},
        {"sampler": 0, "source": 2},
        {"sampler": 0, "source": 3},
    ]

    # Geometry accessors
    s_pos_acc = add_accessor(surf_pos.astype(np.float32), 5126, "VEC3", 34962, bounds=True)
    s_nrm_acc = add_accessor(surf_norm.astype(np.float32), 5126, "VEC3", 34962)
    s_uv_acc  = add_accessor(surf_uv.astype(np.float32), 5126, "VEC2", 34962)
    s_idx_acc = add_accessor(surf_idx.ravel().astype(np.uint32), 5125, "SCALAR", 34963)

    l_pos_acc = add_accessor(line_pos.astype(np.float32), 5126, "VEC3", 34962, bounds=True)
    l_uv_acc  = add_accessor(line_uv.astype(np.float32), 5126, "VEC2", 34962)
    l_idx_acc = add_accessor(line_idx.ravel().astype(np.uint32), 5125, "SCALAR", 34963)

    materials = [
        {
            "name": "Surface_LogNormE_25Levels",
            "doubleSided": True,
            "pbrMetallicRoughness": {
                "baseColorFactor": [0.0, 0.0, 0.0, 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "emissiveTexture": {"index": 1, "texCoord": 0},
            "emissiveFactor": [1.0, 1.0, 1.0],
            "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 2.0}},
        },
        {
            "name": "Streamlines_LogNormE",
            "doubleSided": True,
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 2, "texCoord": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "emissiveTexture": {"index": 3, "texCoord": 0},
            "emissiveFactor": [1.0, 1.0, 1.0],
            "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 2.0}},
        },
        {
            "name": "UnitCell_White_Outline",
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                "baseColorFactor": [1.0, 1.0, 1.0, 0.50],
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "extensions": {"KHR_materials_unlit": {}},
        },
    ]

    meshes = [
        {
            "name": "Surface_Mirror_And_Particle",
            "primitives": [
                {
                    "attributes": {"POSITION": s_pos_acc, "NORMAL": s_nrm_acc, "TEXCOORD_0": s_uv_acc},
                    "indices": s_idx_acc,
                    "material": 0,
                    "mode": 4,
                }
            ],
        },
        {
            "name": "Field_Streamlines",
            "primitives": [
                {
                    "attributes": {"POSITION": l_pos_acc, "TEXCOORD_0": l_uv_acc},
                    "indices": l_idx_acc,
                    "material": 1,
                    "mode": 1,
                }
            ],
        },
    ]
    nodes = [
        {"name": "Surface_Mirror_And_Particle", "mesh": 0},
        {"name": "Field_Streamlines", "mesh": 1},
    ]

    if len(box_idx) > 0:
        b_pos_acc = add_accessor(box_pos.astype(np.float32), 5126, "VEC3", 34962, bounds=True)
        b_idx_acc = add_accessor(box_idx.ravel().astype(np.uint32), 5125, "SCALAR", 34963)
        b_attrs: dict[str, int] = {"POSITION": b_pos_acc}
        b_mat = 2
        if box_uv is not None and box_png is not None:
            b_bv = add_bytes(box_png)
            images.append({"bufferView": b_bv, "mimeType": "image/png"})
            textures.append({"sampler": 0, "source": len(images) - 1})
            b_tex = len(textures) - 1
            b_mat = len(materials)
            materials.append({
                "name": "UnitCell_White_Outline_Fade",
                "alphaMode": "BLEND",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": b_tex, "texCoord": 0},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                },
                "extensions": {"KHR_materials_unlit": {}},
            })
            b_attrs["TEXCOORD_0"] = add_accessor(box_uv.astype(np.float32), 5126, "VEC2", 34962)
        meshes.append({
            "name": "UnitCell_Outline",
            "primitives": [
                {
                    "attributes": b_attrs,
                    "indices": b_idx_acc,
                    "material": b_mat,
                    "mode": 1,
                }
            ],
        })
        nodes.append({"name": "UnitCell_Outline", "mesh": len(meshes) - 1})

    if nbr_surf_idx is not None and len(nbr_surf_idx) > 0 and nbr_surf_png is not None and nbr_surf_emissive_png is not None:
        nb_bv0 = add_bytes(nbr_surf_png)
        nb_bv1 = add_bytes(nbr_surf_emissive_png)
        images.extend([
            {"bufferView": nb_bv0, "mimeType": "image/png"},
            {"bufferView": nb_bv1, "mimeType": "image/png"},
        ])
        nb_t0 = len(textures)
        textures.extend([
            {"sampler": 0, "source": len(images) - 2},
            {"sampler": 0, "source": len(images) - 1},
        ])
        nb_mat = len(materials)
        materials.append({
            "name": "Surface_Neighbors_Fade",
            "doubleSided": True,
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": nb_t0, "texCoord": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "emissiveTexture": {"index": nb_t0 + 1, "texCoord": 0},
            "emissiveFactor": [1.0, 1.0, 1.0],
            "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 2.0}},
        })
        nb_p = add_accessor(nbr_surf_pos.astype(np.float32), 5126, "VEC3", 34962, bounds=True)
        nb_n = add_accessor(nbr_surf_norm.astype(np.float32), 5126, "VEC3", 34962)
        nb_u = add_accessor(nbr_surf_uv.astype(np.float32), 5126, "VEC2", 34962)
        nb_i = add_accessor(nbr_surf_idx.ravel().astype(np.uint32), 5125, "SCALAR", 34963)
        meshes.append({
            "name": "Surface_Neighbors",
            "primitives": [{
                "attributes": {"POSITION": nb_p, "NORMAL": nb_n, "TEXCOORD_0": nb_u},
                "indices": nb_i,
                "material": nb_mat,
                "mode": 4,
            }],
        })
        nodes.append({"name": "Surface_Neighbors", "mesh": len(meshes) - 1})

    for lbl_name, q_pos, q_nrm, q_uv, q_idx, q_png in label_quads:
        lbl_bv = add_bytes(q_png)
        images.append({"bufferView": lbl_bv, "mimeType": "image/png"})
        img_i = len(images) - 1
        textures.append({"sampler": 0, "source": img_i})
        tex_i = len(textures) - 1
        materials.append({
            "name": f"Mat_{lbl_name}",
            "doubleSided": True,
            "alphaMode": "BLEND",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": tex_i, "texCoord": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "extensions": {"KHR_materials_unlit": {}},
        })
        mat_i = len(materials) - 1
        q_pos_acc = add_accessor(q_pos, 5126, "VEC3", 34962, bounds=True)
        q_nrm_acc = add_accessor(q_nrm, 5126, "VEC3", 34962)
        q_uv_acc = add_accessor(q_uv, 5126, "VEC2", 34962)
        q_idx_acc = add_accessor(q_idx.ravel(), 5125, "SCALAR", 34963)
        meshes.append({
            "name": lbl_name,
            "primitives": [{
                "attributes": {"POSITION": q_pos_acc, "NORMAL": q_nrm_acc, "TEXCOORD_0": q_uv_acc},
                "indices": q_idx_acc,
                "material": mat_i,
                "mode": 4,
            }],
        })
        nodes.append({"name": lbl_name, "mesh": len(meshes) - 1})

    gltf = {
        "asset": {"version": "2.0", "generator": "ASSTEROID-nearfield-3d"},
        "extensionsUsed": ["KHR_materials_emissive_strength", "KHR_materials_unlit"],
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes))), "extras": {"backgroundColor": [0.0, 0.0, 0.0]}}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "textures": textures,
        "images": images,
        "samplers": samplers,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_buf)

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    c0 = struct.pack("<II", len(json_bytes), 0x4E4F534A)
    c1 = struct.pack("<II", len(bin_buf), 0x004E4942)
    out_path.write_bytes(header + c0 + json_bytes + c1 + bytes(bin_buf))
    print(f"[nearfield-3d] Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


def norm_to_uv(
    vals: np.ndarray,
    v_fade: np.ndarray | None = None,
    c_lim: tuple[float, float] = (0.3, 30.0),
) -> np.ndarray:
    lo, hi = np.log10(c_lim[0]), np.log10(c_lim[1])
    u = np.clip((np.log10(np.maximum(vals, 1e-6)) - lo) / (hi - lo), 0.0, 1.0)
    v = np.zeros_like(u) if v_fade is None else np.clip(v_fade, 0.0, 1.0)
    return np.column_stack([u, v]).astype(np.float32)


def subdivide_and_blur_surface(
    verts: np.ndarray,
    tris: np.ndarray,
    norm_e: np.ndarray,
    r_nm: float,
    z_shift: float,
    p_lam: float,
    n_subdiv: int = 2,
    blur_sigma_nm: float = 12.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Subdivide surface triangles (1->4 per pass) and apply gentle Gaussian blur to log10(|E|)."""
    v = verts.copy()
    t = tris.copy()
    log_e = np.log10(np.maximum(norm_e, 1e-6))

    for _ in range(n_subdiv):
        edge_map: dict[tuple[int, int], int] = {}
        new_verts = list(v)
        new_loge = list(log_e)
        new_tris: list[tuple[int, int, int]] = []

        def _mid(a: int, b: int) -> int:
            key = (a, b) if a < b else (b, a)
            idx = edge_map.get(key)
            if idx is not None:
                return idx
            p_mid = 0.5 * (v[a] + v[b])
            # Snap sphere midpoints onto exact sphere radius r_nm centered at (0, 0, z_shift)
            if v[a, 2] > 2.0 / LAM_L_NM and v[b, 2] > 2.0 / LAM_L_NM:
                rel = p_mid - np.array([0.0, 0.0, z_shift])
                rn = float(np.linalg.norm(rel))
                if rn > 1e-6:
                    p_mid = np.array([0.0, 0.0, z_shift]) + (r_nm / rn) * rel
            idx = len(new_verts)
            new_verts.append(p_mid)
            new_loge.append(0.5 * (log_e[a] + log_e[b]))
            edge_map[key] = idx
            return idx

        for a, b, c in t:
            mab = _mid(int(a), int(b))
            mbc = _mid(int(b), int(c))
            mca = _mid(int(c), int(a))
            new_tris.append((int(a), mab, mca))
            new_tris.append((mab, int(b), mbc))
            new_tris.append((mca, mbc, int(c)))
            new_tris.append((mab, mbc, mca))

        v = np.asarray(new_verts, dtype=np.float64)
        log_e = np.asarray(new_loge, dtype=np.float64)
        t = np.asarray(new_tris, dtype=np.uint32)

    # Gentle Gaussian blur separately on Au mirror (z <= 1.5 nm, periodic 7-cell) and Au sphere (z > 1.5 nm)
    blurred_loge = log_e.copy()
    z_split = 1.5 / LAM_L_NM
    for is_mirror, mask in ((True, v[:, 2] <= z_split), (False, v[:, 2] > z_split)):
        idxs = np.where(mask)[0]
        if len(idxs) < 4:
            continue
        pts_m = v[idxs]
        vals_m = log_e[idxs]
        if is_mirror:
            pts_pad = np.vstack([
                pts_m + np.array([sx * p_lam, sy * p_lam, 0.0], dtype=np.float64)
                for sx, sy in HEX_7_SHIFTS
            ])
            vals_pad = np.concatenate([vals_m for _ in HEX_7_SHIFTS])
            keys_m = np.round(pts_pad, 5)
            _, u_m, inv_m = np.unique(keys_m, axis=0, return_index=True, return_inverse=True)
            pts_ref = pts_pad[u_m]
            vals_ref = np.zeros(len(u_m), dtype=np.float64)
            np.add.at(vals_ref, inv_m, vals_pad)
            vals_ref /= np.bincount(inv_m).astype(np.float64)
        else:
            pts_ref = pts_m
            vals_ref = vals_m
        tree_m = cKDTree(pts_ref)
        dists, nbrs = tree_m.query(pts_m, k=min(18, len(pts_ref)), distance_upper_bound=3.0 * blur_sigma_nm)
        valid = np.isfinite(dists) & (nbrs < len(pts_ref))
        w = np.where(valid, np.exp(-0.5 * (np.where(valid, dists, 0.0) / blur_sigma_nm) ** 2), 0.0)
        w_sum = np.maximum(np.sum(w, axis=1), 1e-12)
        safe_nbrs = np.where(valid, nbrs, 0)
        blurred_loge[idxs] = np.sum(w * vals_ref[safe_nbrs], axis=1) / w_sum

    print(f"[surface] Subdivided & blurred surface -> {len(v)} verts, {len(t)} tris.", flush=True)
    return v, t, (10.0 ** blurred_loge)


def build_for_slug(slug: str, z_max_stream: float = 2200.0) -> Path:
    repo_root = Path(__file__).resolve().parents[4]
    mat_path = repo_root / "Database" / "Raw" / "Simulation" / "nearfield-3d" / f"nearfield-3d-EEvL-{slug}.mat"
    cmap_path = repo_root / "Codebase" / "ASSTEROID" / "src" / "vis" / "AssteroidColormap.txt"
    out_dir = Path(__file__).resolve().parents[1] / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"nearfield-3d-{slug}.glb"

    with h5py.File(mat_path, "r") as f:
        p_nm = float(np.array(f["P_nm"])[0, 0])
        r_nm = float(np.array(f["r_nm"])[0, 0])
        p_lam = p_nm / LAM_L_NM
        r_lam = r_nm / LAM_L_NM
        z_shift_lam = (r_nm + 5.0) / LAM_L_NM
        z_max_lam = z_max_stream / LAM_L_NM

        # Surface (sel2 = mirror + nanoparticle), rescaled to lambda_L
        sp = np.array(f["surf_p_nm"], dtype=np.float64) / LAM_L_NM
        st = (np.array(f["surf_t"], dtype=np.uint32) - 1)
        snorm = np.array(f["surf_normE"], dtype=np.float64).ravel()

        # Air volume for 3D streamlines, rescaled to lambda_L
        pts = np.array(f["p_nm"], dtype=np.float64) / LAM_L_NM
        tets = (np.array(f["t"], dtype=np.int64) - 1)
        dom = np.array(f["dom"], dtype=int).ravel()
        sers_doms = np.array(f["domIds"]["SERS_Volume"], dtype=int).ravel()
        ex = np.array(f["Ex"])["real"].ravel()
        ey = np.array(f["Ey"])["real"].ravel()
        ez = np.array(f["Ez"])["real"].ravel()
        norm_e = np.array(f["normE"], dtype=np.float64).ravel()

    # Exact tetrahedral volume-weighted average (compensating for unstructured mesh element sizes) and max in SERS_Volume
    tet_air = np.isin(dom[tets], sers_doms).all(axis=1)
    tv = tets[tet_air]
    v0, v1, v2, v3 = pts[tv[:, 0]], pts[tv[:, 1]], pts[tv[:, 2]], pts[tv[:, 3]]
    tet_vols = np.abs(np.einsum("ij,ij->i", v1 - v0, np.cross(v2 - v0, v3 - v0))) / 6.0
    tet_norm = norm_e[tv].mean(axis=1)
    e_vol_avg = float(np.sum(tet_vols * tet_norm) / np.maximum(np.sum(tet_vols), 1e-30))
    e_max = float(np.max(norm_e[np.isin(dom, sers_doms)]))
    h_sup_lam = float(np.max(pts[np.isin(dom, sers_doms), 2]) - np.min(pts[np.isin(dom, sers_doms), 2]))
    kappa_v = 1.0 - (np.pi * (2.0 * r_lam) ** 3) / (3.0 * np.sqrt(3.0) * max(h_sup_lam, 1e-6) * (p_lam ** 2))
    ee_v_l = kappa_v * float(np.sum(tet_vols * (norm_e[tv] ** 4).mean(axis=1)) / np.maximum(np.sum(tet_vols), 1e-30))

    # Shift z so Au mirror sits at z = 0, subdivide surface to denser grid & apply gentle blur,
    # then rotate 90 deg around COMSOL Z-axis -> glTF Y-up (-y, z, -x)
    sp[:, 2] += z_shift_lam
    sp_dense, st_dense, snorm_blur = subdivide_and_blur_surface(
        sp, st, snorm, r_nm=r_lam, z_shift=z_shift_lam, p_lam=p_lam, n_subdiv=2, blur_sigma_nm=12.0 / LAM_L_NM
    )
    # Main cell surface (OPAQUE, depthWrite=true -> zero transparency/depth-sorting glitches)
    surf_pos_gltf = np.column_stack([-sp_dense[:, 1], sp_dense[:, 2], -sp_dense[:, 0]]).astype(np.float32)
    surf_norm_gltf = compute_vertex_normals(surf_pos_gltf, st_dense)
    surf_uv = norm_to_uv(snorm_blur, c_lim=(0.3, 30.0))

    # 4 half-clipped neighboring cell surfaces (BLEND with nonlinear distance fade)
    nbr_sp, nbr_st, nbr_snorm, nbr_vfade = clip_surface_to_kept_neighbors(sp_dense, st_dense, snorm_blur, p_lam)
    nbr_surf_pos_gltf = np.column_stack([-nbr_sp[:, 1], nbr_sp[:, 2], -nbr_sp[:, 0]]).astype(np.float32)
    nbr_surf_norm_gltf = compute_vertex_normals(nbr_surf_pos_gltf, nbr_st)
    nbr_surf_uv = norm_to_uv(nbr_snorm, v_fade=nbr_vfade, c_lim=(0.3, 30.0))

    # Extract air nodes for streamlines
    is_air = np.isin(dom, sers_doms)
    p_vol = pts[is_air].copy()
    p_vol[:, 2] += z_shift_lam
    l_xyz, l_idx, l_norm, l_vfade = trace_3d_streamlines(
        p_vol, ex[is_air], ey[is_air], ez[is_air], norm_e[is_air],
        p_lam=p_lam, r_lam=r_lam, z_max_lam=z_max_lam,
    )
    line_pos_gltf = np.column_stack([-l_xyz[:, 1], l_xyz[:, 2], -l_xyz[:, 0]]).astype(np.float32)
    line_uv = norm_to_uv(l_norm, v_fade=l_vfade, c_lim=(0.3, 30.0))

    # Smooth 256-level 2D LUTs (U=colormap, V=0..1 -> opaque..nonlinear transparent)
    rgb = load_colormap_rgb(cmap_path)
    u_ramp = np.linspace(0.0, 1.0, 256)
    surf_png = make_2d_lut_png(rgb, fade_v=False, height=8)
    surf_emissive_png = make_2d_lut_png(rgb, fade_v=False, emissive_pow=1.3, height=8)
    nbr_surf_png = make_2d_lut_png(rgb, fade_v=True, zero_rgb=True, height=64)
    nbr_surf_emissive_png = make_2d_lut_png(rgb, fade_v=True, emissive_pow=1.3, height=64)
    cont_pos = np.zeros((0, 3), dtype=np.float32)
    cont_idx = np.zeros((0, 2), dtype=np.uint32)

    # Streamlines: black baseColor (zero external light reflection) + alpha from log10(normE) * border fade
    line_alpha = 0.04 + 0.88 * (u_ramp ** 1.35)
    line_png = make_2d_lut_png(rgb, alpha_u=line_alpha, fade_v=True, zero_rgb=True, height=64)
    line_emissive_png = make_2d_lut_png(rgb, alpha_u=line_alpha, fade_v=True, emissive_pow=1.3, height=64)

    # White 50%-transparent hexagonal unit-cell wireframe outline + P/lam_L and D/P dimension arrows
    R_hex = p_lam / np.sqrt(3.0)
    angles = np.deg2rad([0, 60, 120, 180, 240, 300])
    hx, hy = R_hex * np.cos(angles), R_hex * np.sin(angles)
    box_comsol = np.vstack([
        np.column_stack([hx, hy, np.full(6, 0.001)]),
        np.column_stack([hx, hy, np.full(6, z_max_lam)]),
    ])
    box_pos_list = list(np.column_stack([-box_comsol[:, 1], box_comsol[:, 2], -box_comsol[:, 0]]))
    box_vfade_list = [0.0] * 12
    box_segs = []
    for k in range(6):
        kn = (k + 1) % 6
        box_segs.append((k, kn))          # bottom hexagon edge
        box_segs.append((k + 6, kn + 6))  # top hexagon edge
        box_segs.append((k, k + 6))       # vertical edge

    # Small 3-plane junction tick marks at z/lam_L = 1, 2, ... on all 6 vertical cell border lines
    tick_len = 0.035
    z_int = 1
    while float(z_int) <= z_max_lam + 1e-6:
        z_t = float(z_int)
        for k in range(6):
            kp = (k - 1) % 6
            kn = (k + 1) % 6
            dirs_3 = [
                (hx[k] / R_hex, hy[k] / R_hex),
                ((hx[kp] - hx[k]) / R_hex, (hy[kp] - hy[k]) / R_hex),
                ((hx[kn] - hx[k]) / R_hex, (hy[kn] - hy[k]) / R_hex),
            ]
            for ux, uy in dirs_3:
                tx0, ty0 = hx[k], hy[k]
                tx1, ty1 = hx[k] + tick_len * ux, hy[k] + tick_len * uy
                t_idx = len(box_pos_list)
                box_pos_list.extend([
                    np.array([-ty0, z_t, -tx0], dtype=np.float32),
                    np.array([-ty1, z_t, -tx1], dtype=np.float32),
                ])
                box_vfade_list.extend([0.0, 0.0])
                box_segs.append((t_idx, t_idx + 1))
        z_int += 1

    # Add 4 non-front neighboring cells' border lines clipped at s <= 0 with matching distance fade
    for nx_k, ny_k in KEPT_NEIGHBOR_DIRS:
        cx_k, cy_k = nx_k * p_lam, ny_k * p_lam
        hx_n, hy_n = hx + cx_k, hy + cy_k
        s_n = (hx_n - cx_k) * nx_k + (hy_n - cy_k) * ny_k

        def _add_nbr_seg(p_a: np.ndarray, s_a: float, p_b: np.ndarray, s_b: float) -> None:
            if s_a > 0.0 and s_b > 0.0:
                return
            pa, sa, pb, sb = p_a.copy(), s_a, p_b.copy(), s_b
            if sa > 0.0:
                alpha = -sb / (sa - sb)
                pa = pb + alpha * (pa - pb)
                sa = 0.0
            elif sb > 0.0:
                alpha = -sa / (sb - sa)
                pb = pa + alpha * (pb - pa)
                sb = 0.0
            fa = float(np.clip((sa + 0.5 * p_lam) / (0.5 * p_lam), 0.0, 1.0))
            fb = float(np.clip((sb + 0.5 * p_lam) / (0.5 * p_lam), 0.0, 1.0))
            idx0 = len(box_pos_list)
            box_pos_list.extend([
                np.array([-pa[1], pa[2], -pa[0]], dtype=np.float32),
                np.array([-pb[1], pb[2], -pb[0]], dtype=np.float32),
            ])
            box_vfade_list.extend([fa, fb])
            box_segs.append((idx0, idx0 + 1))

        for k in range(6):
            kn = (k + 1) % 6
            for z_lvl in (0.001, z_max_lam):
                _add_nbr_seg(
                    np.array([hx_n[k], hy_n[k], z_lvl]), float(s_n[k]),
                    np.array([hx_n[kn], hy_n[kn], z_lvl]), float(s_n[kn]),
                )
            if s_n[k] <= 0.0:
                _add_nbr_seg(
                    np.array([hx_n[k], hy_n[k], 0.001]), float(s_n[k]),
                    np.array([hx_n[k], hy_n[k], z_max_lam]), float(s_n[k]),
                )

    def _add_dim_arrow(
        p0: list[float],
        p1: list[float],
        ext0: list[float] | None,
        ext1: list[float] | None,
        head: float = 0.032,
        center_gap: float = 0.0,
    ) -> None:
        a0 = np.asarray(p0, dtype=float)
        a1 = np.asarray(p1, dtype=float)
        v = a1 - a0
        length = float(np.linalg.norm(v))
        vn = v / max(length, 1e-9)
        up = np.array([0.0, 1.0, 0.0])
        side = np.cross(vn, up)
        if np.linalg.norm(side) < 1e-6:
            side = np.array([1.0, 0.0, 0.0])
        side /= np.linalg.norm(side)

        b = len(box_pos_list)
        box_pos_list.extend([
            a0, a1,
            a0 + head * (vn + 0.45 * side), a0 + head * (vn - 0.45 * side),
            a1 - head * (vn - 0.45 * side), a1 - head * (vn + 0.45 * side),
        ])
        box_segs.extend([(b, b + 2), (b, b + 3), (b + 1, b + 4), (b + 1, b + 5)])

        if center_gap > 0.0 and center_gap < 0.85 * length:
            mid = 0.5 * (a0 + a1)
            g0 = mid - 0.5 * center_gap * vn
            g1 = mid + 0.5 * center_gap * vn
            g_idx = len(box_pos_list)
            box_pos_list.extend([g0, g1])
            box_segs.extend([(b, g_idx), (g_idx + 1, b + 1)])
        else:
            box_segs.append((b, b + 1))

        if ext0 is not None:
            e0 = len(box_pos_list)
            box_pos_list.extend([np.asarray(ext0, dtype=float), a0])
            box_segs.append((e0, e0 + 1))
        if ext1 is not None:
            e1 = len(box_pos_list)
            box_pos_list.extend([np.asarray(ext1, dtype=float), a1])
            box_segs.append((e1, e1 + 1))
        while len(box_vfade_list) < len(box_pos_list):
            box_vfade_list.append(0.0)

    # Render white 50%-transparent labels with identical 3D world-per-pixel scale so all body labels & colorbar match
    WORLD_PER_PX = 0.00105
    mode_lbl = BASIN_LABELS.get(slug, slug)
    png_title, asp_title, px_title = render_label_png(f"Mode {mode_lbl}", fontsize=22.0)
    png_dp, asp_dp, px_dp = render_label_png(f"$D/P = {2.0 * r_lam / p_lam:.2f}$", fontsize=8.5)
    png_pl, asp_pl, px_pl = render_label_png(f"$P/\\lambda_\\mathrm{{L}} = {p_lam:.2f}$", fontsize=8.5)
    png_cb, asp_cb, px_cb = render_colorbar_png(rgb, e_max=e_max, e_vol_avg=e_vol_avg, ee_v_l=ee_v_l, c_lim=(0.3, 30.0), fontsize=8.5)

    w_title = px_title * WORLD_PER_PX
    w_dp = px_dp * WORLD_PER_PX
    w_pl = px_pl * WORLD_PER_PX
    w_cb = px_cb * WORLD_PER_PX

    # D/P arrow along x_gltf in front of unit cell, centered gap for label
    z_dp = R_hex + 0.14
    _add_dim_arrow(
        [-r_lam, 0.01, z_dp], [r_lam, 0.01, z_dp],
        [-r_lam, 0.01, r_lam], [r_lam, 0.01, r_lam],
        center_gap=w_dp + 0.04,
    )
    # P/lam_L arrow rotated 90 deg around Z to span the flat-to-flat pitch along x_gltf, centered gap for label
    z_pl = R_hex + 0.32
    _add_dim_arrow(
        [-0.5 * p_lam, 0.01, z_pl], [0.5 * p_lam, 0.01, z_pl],
        [-0.5 * p_lam, 0.01, 0.5 * R_hex], [0.5 * p_lam, 0.01, 0.5 * R_hex],
        center_gap=w_pl + 0.04,
    )
    box_pos = np.asarray(box_pos_list, dtype=np.float32)
    box_idx = np.asarray(box_segs, dtype=np.uint32)
    box_uv = np.column_stack([np.full(len(box_pos), 0.5, dtype=np.float32), np.asarray(box_vfade_list, dtype=np.float32)])
    box_png = make_2d_lut_png(np.ones((4, 3), dtype=float), alpha_u=np.full(4, 0.50), fade_v=True, height=64)

    label_quads = [
        ("Label_Title", *make_label_quad((0.0, z_max_lam + 0.14, R_hex + 0.08), width=w_title, aspect=asp_title, tilt_x_deg=-20.0), png_title),
        ("Label_D_over_P", *make_label_quad((0.0, 0.025, z_dp), width=w_dp, aspect=asp_dp, tilt_x_deg=-45.0), png_dp),
        ("Label_P_over_LamL", *make_label_quad((0.0, 0.025, z_pl), width=w_pl, aspect=asp_pl, tilt_x_deg=-45.0), png_pl),
        ("Label_Colorbar", *make_label_quad((0.0, -0.16, z_pl), width=w_cb, aspect=asp_cb, tilt_x_deg=-45.0), png_cb),
    ]

    pack_glb(
        out_path=out_path,
        p_nm=p_lam,
        surf_pos=surf_pos_gltf,
        surf_norm=surf_norm_gltf,
        surf_uv=surf_uv,
        surf_idx=st_dense,
        line_pos=line_pos_gltf,
        line_uv=line_uv,
        line_idx=l_idx,
        cont_pos=cont_pos,
        cont_idx=cont_idx,
        box_pos=box_pos,
        box_idx=box_idx,
        box_uv=box_uv,
        box_png=box_png,
        surf_png=surf_png,
        surf_emissive_png=surf_emissive_png,
        line_png=line_png,
        line_emissive_png=line_emissive_png,
        label_quads=label_quads,
        nbr_surf_pos=nbr_surf_pos_gltf,
        nbr_surf_norm=nbr_surf_norm_gltf,
        nbr_surf_uv=nbr_surf_uv,
        nbr_surf_idx=nbr_st,
        nbr_surf_png=nbr_surf_png,
        nbr_surf_emissive_png=nbr_surf_emissive_png,
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 3D near-field surface+streamlines .glb")
    parser.add_argument("slug", nargs="?", default="23", help="Basin slug (default: 23)")
    parser.add_argument("--zmax", type=float, default=2200.0, help="Max z height in nm for streamlines")
    args = parser.parse_args()
    build_for_slug(args.slug, z_max_stream=args.zmax)


if __name__ == "__main__":
    main()
