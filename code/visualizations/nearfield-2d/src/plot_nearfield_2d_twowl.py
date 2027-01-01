#!/usr/bin/env python3
"""
Two-Frequency Side-by-Side Near-Field & Local EF Visualizations (EE_V^broad)
=============================================================================
For each dual-wavelength EE_V^broad optimum in
Database/Raw/Simulation/nearfield-3d/nearfield-3d-EEvBroad-*.mat,
renders a 3-panel figure:
  (a) Excitation Field |E_L| / |E_0| at lambda_L = 785 nm + white streamlines
  (b) Reciprocal Field |E_R^rec| / |E_0| at peak lambda_R + white streamlines
  (c) Two-Frequency Local EF = |E_L . E_R^rec|^2 + dual streamlines
Exports Deliverables/Visualizations/nearfield-2d/out/nearfield-2d-twowl-<slug>.{pdf,png}.
"""

from __future__ import annotations

import sys
from pathlib import Path

import h5py
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.cm import ScalarMappable
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle
import numpy as np
from scipy.interpolate import griddata

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from plot_nearfield_2d_all import (
    compute_magnitude_streamlines,
    load_assteroid_cmap,
    register_fira_fonts,
    save_with_retry,
    smooth_air_vector_field,
)
from surface_charge_overlay import (
    DIV_DARK_CMAP,
    charge_cbar_ticks,
    draw_charge_and_ef_overlay,
    ef_to_u,
    extract_air_surface_bands,
    sig_to_u,
)


MODES_TWOWL = [
    ("11", "1|1"),
    ("12m", "1|2−"),
    ("12p", "1|2+"),
    ("13m", "1|3−"),
    ("13p", "1|3+"),
    ("22", "2|2"),
    ("23", "2|3"),
    ("24", "2|4"),
    ("25", "2|5"),
]

ADAPTIVE_SWEEP_FILES = {
    "13m": "13m_eev_broad_fem_sweep.mat",
    "13p": "13p_eev_broad_fem_sweep.mat",
}

CROSSED_MODE_LABEL = {
    "11": "~1|0",
    "12m": "~0|1",
    "12p": "~0|1",
    "13m": "~1|2",
    "13p": "~1|2",
    "22": "~1|1",
    "23": "~1|2±",
    "24": "~1|3−",
    "25": "~1|3+",
}


def _cvec(grp: h5py.Group) -> np.ndarray:
    return (np.array(grp["real"], dtype=float) + 1j * np.array(grp["imag"], dtype=float)).ravel()


def slice_twowl_mesh_x0(mat_path: Path, z_max_keep: float | None = None) -> dict[str, object]:
    """Slice a paired two-wavelength 3D tetrahedral mesh at x = 0."""
    with h5py.File(mat_path, "r") as f:
        p = np.array(f["p_nm"], dtype=float)
        t = np.array(f["t"], dtype=np.int64) - 1
        dom = np.array(f["dom"]).ravel().astype(int)
        sers_doms = np.array(f["domIds"]["SERS_Volume"]).ravel().astype(int)
        part_doms = np.array(f["domIds"]["Particle"]).ravel().astype(int)

        exL, eyL, ezL = _cvec(f["Ex_L"]), _cvec(f["Ey_L"]), _cvec(f["Ez_L"])
        exR, eyR, ezR = _cvec(f["Ex_R"]), _cvec(f["Ey_R"]), _cvec(f["Ez_R"])
        normL = np.array(f["normE_L"], dtype=float).ravel()
        normR = np.array(f["normE_R"], dtype=float).ravel()

        p_nm = float(np.array(f["P_nm"])[0, 0])
        r_nm = float(np.array(f["r_nm"])[0, 0])
        wl_L = float(np.array(f["wl_L_nm"])[0, 0])
        wl_R = float(np.array(f["wl_R_nm"])[0, 0])

    # 3D volumetric means & EE_V(lambda_L, lambda_R) over SERS_Volume
    tet_dom = dom[t[:, 0]]
    tet_sers = np.isin(tet_dom, sers_doms)
    t_sers = t[tet_sers]
    pts_sers = p[t_sers]
    v1 = pts_sers[:, 1] - pts_sers[:, 0]
    v2 = pts_sers[:, 2] - pts_sers[:, 0]
    v3 = pts_sers[:, 3] - pts_sers[:, 0]
    tet_vol = np.abs(np.einsum("ij,ij->i", v1, np.cross(v2, v3))) / 6.0
    mean_L = float(np.sum(tet_vol * normL[t_sers].mean(axis=1)) / np.sum(tet_vol))
    mean_R = float(np.sum(tet_vol * normR[t_sers].mean(axis=1)) / np.sum(tet_vol))

    ef_3d = np.abs(exL * exR + eyL * eyR + ezL * ezR) ** 2
    v_cell = (np.sqrt(3.0) / 2.0 * p_nm ** 2) * 3000.0
    ee_v_2wl = float(np.sum(tet_vol * ef_3d[t_sers].mean(axis=1)) / v_cell)

    z_sers_max = float(np.max(p[t_sers, 2] + (r_nm + 5.0)))
    keep_doms = np.union1d(sers_doms, part_doms)
    if z_max_keep is None:
        tet_keep = np.isin(tet_dom, keep_doms)
    else:
        tet_keep = np.isin(tet_dom, keep_doms) & (p[t, 2].min(axis=1) <= -(r_nm + 5.0) + z_max_keep)
    t_sub = t[tet_keep]

    x = p[:, 0].copy()
    x[np.abs(x) < 1e-5] = 1e-5
    tx = x[t_sub]
    straddle = (tx > 0.0).any(axis=1) & (tx < 0.0).any(axis=1)
    t_cut = t_sub[straddle]

    pts_y, pts_z = [], []
    pts_nL, pts_nR = [], []
    pts_eyL, pts_ezL = [], []
    pts_eyR, pts_ezR = [], []
    pts_ef = []
    pts_air = []
    tris = []

    edges = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    sers_set = set(sers_doms.tolist())

    for tet in t_cut:
        xs = x[tet]
        cross = []
        for a, b in edges:
            xa, xb = xs[a], xs[b]
            if (xa > 0.0 and xb < 0.0) or (xa < 0.0 and xb > 0.0):
                alpha = -xa / (xb - xa)
                ia, ib = tet[a], tet[b]
                cross.append((
                    p[ia, 1] + alpha * (p[ib, 1] - p[ia, 1]),
                    p[ia, 2] + alpha * (p[ib, 2] - p[ia, 2]),
                    normL[ia] + alpha * (normL[ib] - normL[ia]),
                    normR[ia] + alpha * (normR[ib] - normR[ia]),
                    exL[ia] + alpha * (exL[ib] - exL[ia]),
                    eyL[ia] + alpha * (eyL[ib] - eyL[ia]),
                    ezL[ia] + alpha * (ezL[ib] - ezL[ia]),
                    exR[ia] + alpha * (exR[ib] - exR[ia]),
                    eyR[ia] + alpha * (eyR[ib] - eyR[ia]),
                    ezR[ia] + alpha * (ezR[ib] - ezR[ia]),
                ))

        if len(cross) not in (3, 4):
            continue
        if len(cross) == 4:
            cy = sum(c[0] for c in cross) * 0.25
            cz = sum(c[1] for c in cross) * 0.25
            cross.sort(key=lambda c: np.arctan2(c[1] - cz, c[0] - cy))

        is_air = int(dom[tet[0]]) in sers_set
        base = len(pts_y)
        for yy, zz, nL, nR, xL, yL, zL, xR, yR, zR in cross:
            pts_y.append(yy)
            pts_z.append(zz)
            pts_nL.append(nL)
            pts_nR.append(nR)
            pts_eyL.append(float(np.real(yL)))
            pts_ezL.append(float(np.real(zL)))
            pts_eyR.append(float(np.real(yR)))
            pts_ezR.append(float(np.real(zR)))
            pts_ef.append(float(np.abs(xL * xR + yL * yR + zL * zR) ** 2))
            pts_air.append(is_air)

        if len(cross) == 3:
            tris.append((base, base + 1, base + 2))
        else:
            tris.append((base, base + 1, base + 2))
            tris.append((base, base + 2, base + 3))

    return {
        "y": np.asarray(pts_y, float),
        "z": np.asarray(pts_z, float) + (r_nm + 5.0),
        "tris": np.asarray(tris, np.int64),
        "normL": np.asarray(pts_nL, float),
        "normR": np.asarray(pts_nR, float),
        "eyL": np.asarray(pts_eyL, float),
        "ezL": np.asarray(pts_ezL, float),
        "eyR": np.asarray(pts_eyR, float),
        "ezR": np.asarray(pts_ezR, float),
        "ef": np.asarray(pts_ef, float),
        "is_air": np.asarray(pts_air, bool),
        "P_nm": p_nm,
        "r_nm": r_nm,
        "D_nm": 2.0 * r_nm,
        "z_center": r_nm + 5.0,
        "wl_L": wl_L,
        "wl_R": wl_R,
        "mean_L": mean_L,
        "mean_R": mean_R,
        "ee_v_2wl": ee_v_2wl,
        "z_max_data": z_sers_max,
    }


def _streamlines(sl: dict[str, object], ey: np.ndarray, ez: np.ndarray, norm_e: np.ndarray, c_lim: tuple[float, float], z_hi: float) -> list[np.ndarray]:
    y, z, is_air = sl["y"], sl["z"], sl["is_air"]
    y_min, y_max = -0.5 * sl["P_nm"], 0.5 * sl["P_nm"]
    yg_1d = np.linspace(y_min, y_max, 280)
    zg_1d = np.linspace(0.0, z_hi, 460)
    Yg, Zg = np.meshgrid(yg_1d, zg_1d)
    pts_air = np.column_stack([y[is_air], z[is_air]])
    ey_i = griddata(pts_air, ey[is_air], (Yg, Zg), method="linear")
    ez_i = griddata(pts_air, ez[is_air], (Yg, Zg), method="linear")
    n_i = griddata(pts_air, norm_e[is_air], (Yg, Zg), method="linear")
    Uy, Vz = smooth_air_vector_field(Yg, Zg, ey_i, ez_i, r_mask=sl["r_nm"], z_center=sl["z_center"])
    log_e = np.log10(np.clip(np.nan_to_num(n_i, nan=c_lim[0]), c_lim[0], c_lim[1]))
    t_grid = np.clip((log_e - np.log10(c_lim[0])) / (np.log10(c_lim[1]) - np.log10(c_lim[0])), 0.0, 1.0)
    return compute_magnitude_streamlines(yg_1d, zg_1d, Uy, Vz, t_grid, sl["r_nm"], sl["z_center"], d_min_lam=0.006, d_max_lam=0.070, lam_ref_nm=sl["wl_L"])


def load_eev_spectrum(surr_cache: dict, mode_lbl: str) -> dict[str, object]:
    """Load all 30 FEM Sim EE_V points and 841-pt Surrogate curve for an EE_V_broad optimum."""
    mode_ascii = mode_lbl.replace("−", "-")
    c_basins = [str(x) for x in np.asarray(surr_cache["basins"]).ravel()]
    if mode_ascii not in c_basins:
        raise KeyError(f"Missing {mode_ascii} in twowl_surrogate_spectra.mat")
    c_idx = c_basins.index(mode_ascii)

    p_nm = float(np.asarray(surr_cache["pNm"], dtype=float).ravel()[c_idx])
    r_nm = float(np.asarray(surr_cache["rNm"], dtype=float).ravel()[c_idx])
    shifts_sim = np.asarray(surr_cache["shSimMat"][c_idx], dtype=float).ravel()
    eev_sim = np.asarray(surr_cache["eevSim"][c_idx], dtype=float).ravel()
    eev_broad_sim = float(np.asarray(surr_cache["eevBroadSim"], dtype=float).ravel()[c_idx])
    eev_laser_sim = float(np.asarray(surr_cache["eevLaserSim"], dtype=float).ravel()[c_idx])

    shifts_pred = np.asarray(surr_cache["shDense"], dtype=float).ravel()
    eev_pred = np.asarray(surr_cache["eevPred"][c_idx], dtype=float).ravel()

    win_mask = shifts_pred >= 100.0
    sh_win = shifts_pred[win_mask]
    eev_win = eev_pred[win_mask]
    eev_broad_pred = float(np.trapezoid(eev_win, sh_win) / (sh_win[-1] - sh_win[0]))
    pk_mask = (shifts_pred >= 500.0) & (shifts_pred < 4200.0)
    sh_pk = shifts_pred[pk_mask]
    eev_pk = eev_pred[pk_mask]
    local_max_idx = np.where((eev_pk[1:-1] > eev_pk[:-2]) & (eev_pk[1:-1] >= eev_pk[2:]))[0] + 1
    if len(local_max_idx) > 0:
        pk_i = int(local_max_idx[np.argmax(eev_pk[local_max_idx])])
    else:
        pk_i = int(np.argmax(eev_pk))
    peak_shift_cm1 = float(sh_pk[pk_i])
    peak_val = float(eev_pk[pk_i])
    peak_lam_nm = float(1.0 / (1.0 / 785.0 - peak_shift_cm1 * 1e-7))

    return {
        "P_nm": p_nm,
        "r_nm": r_nm,
        "D_nm": 2.0 * r_nm,
        "shifts_sim": shifts_sim,
        "eev_sim": eev_sim,
        "eev_broad_sim": eev_broad_sim,
        "eev_laser_sim": eev_laser_sim,
        "shifts_pred": shifts_pred,
        "eev_pred": eev_pred,
        "eev_broad_pred": eev_broad_pred,
        "eev_laser_pred": float(eev_pred[0]),
        "peak_shift_cm1": peak_shift_cm1,
        "peak_lam_nm": peak_lam_nm,
        "peak_val": peak_val,
    }


def load_adaptive_fem_sweep(mat_path: Path) -> dict[str, np.ndarray]:
    """Load a dense adaptive 3D FEM sweep (.mat v7.3 HDF5)."""
    with h5py.File(mat_path, "r") as f:
        sw = f["sweep"]
        sh = np.array(sw["shiftCm1"], dtype=float).ravel()
        eev = np.array(sw["EE_V"], dtype=float).ravel()
    return {"shift": sh, "eev": eev}


def render_mode_figure(
    slug: str,
    mode_lbl: str,
    sl: dict[str, object],
    spec: dict[str, object],
    bands: dict[str, object],
    cmap,
    out_dir: Path,
    z_hi: float,
    adapt: dict[str, np.ndarray] | None = None,
) -> None:
    lam_l = 785.0
    p_nm = float(sl["P_nm"])
    r_nm = float(sl["r_nm"])
    p_disp = float(spec["P_nm"])
    d_disp = float(spec["D_nm"])
    shift_cm1 = float(spec["peak_shift_cm1"])
    wl_r_peak = float(spec["peak_lam_nm"])
    y_min, y_max = -0.5 * p_nm, 0.5 * p_nm
    gap_nm, t_band_nm = 0.050 * r_nm, 0.085 * r_nm
    z_mir_pad = gap_nm + t_band_nm + 16.0
    triang = mtri.Triangulation(sl["y"], sl["z"], sl["tris"])

    e_lim = (0.3, 30.0)
    e_ticks = [0.3, 1, 3, 10, 30]
    ef_lim = (1e-1, 1e4)
    ef_ticks = [1e-1, 1e0, 1e1, 1e2, 1e3, 1e4]
    ef_tlabels = ["0.1", "1", "10", "$10^{2}$", "$10^{3}$", "$10^{4}$"]

    lines_L = _streamlines(sl, sl["eyL"], sl["ezL"], sl["normL"], e_lim, z_hi)
    lines_R = _streamlines(sl, sl["eyR"], sl["ezR"], sl["normR"], e_lim, z_hi)

    q_max = max(
        float(np.max(np.abs(bands["sgL"]))),
        float(np.max(np.abs(bands["sgR"]))),
        float(np.max(np.abs(bands["smL"]))),
        float(np.max(np.abs(bands["smR"]))),
        10.0,
    )
    q_ticks, q_labels = charge_cbar_ticks(q_max)
    u_q = lambda v: sig_to_u(v, max_sig=q_max)

    cm_to_in = 1.0 / 2.54
    fig_w_cm = 16.2
    left_cm, right_cm = 0.95, 0.25
    gap_ab_cm, gap_bc_cm = 0.30, 0.95
    panel_w_cm = (fig_w_cm - left_cm - right_cm - gap_ab_cm - gap_bc_cm) / 3.0
    panel_h_cm = panel_w_cm * ((z_hi + z_mir_pad) / p_nm)
    spec_h_cm = 3.45
    spec_bottom_cm = 1.06 if adapt is not None else 0.72
    cbar_y_cm = spec_bottom_cm + spec_h_cm + 1.85
    top_cm, bottom_cm = 1.10, cbar_y_cm + 1.25
    fig_h_cm = top_cm + bottom_cm + panel_h_cm

    fig = plt.figure(figsize=(fig_w_cm * cm_to_in, fig_h_cm * cm_to_in), dpi=300, facecolor="none")
    fig.suptitle(
        f"Mode {mode_lbl} (Optimized for EE$_{{\\mathbf{{V}}}}^{{\\mathbf{{broad}}}}$)",
        x=0.5, y=1.0 - 0.14 / fig_h_cm, va="top", fontsize=9.0, fontweight="bold", color="black",
    )

    panels = [
        ("a", "Pump Field", np.log10(np.clip(sl["normL"], *e_lim)), e_lim, [lines_L], ["white"],
         f"$\\lambda_\\mathrm{{L}} = {lam_l:.0f}$ nm\n$\\langle|\\widetilde{{\\mathbf{{E}}}}_\\mathrm{{L}}|/E_0\\rangle_V = {sl['mean_L']:.2f}$",
         f"$\\tilde{{P}}_\\mathrm{{L}} = {p_disp/lam_l:.2f}$", ("sgL", "smL", u_q, DIV_DARK_CMAP)),
        ("b", f"Reciprocal Field ({CROSSED_MODE_LABEL.get(slug, '')})", np.log10(np.clip(sl["normR"], *e_lim)), e_lim, [lines_R], [(0.0, 0.0, 0.0, 0.48)],
         f"$\\lambda_\\mathrm{{R}} = {wl_r_peak:.0f}$ nm ($\\Delta\\widetilde{{\\nu}}={shift_cm1:.0f}$ cm$^{{-1}}$)\n$\\langle|\\widetilde{{\\mathbf{{E}}}}_\\mathrm{{R}}|/E_0\\rangle_V = {sl['mean_R']:.2f}$",
         f"$\\tilde{{P}}_\\mathrm{{R}} = {p_disp/wl_r_peak:.2f}$", ("sgR", "smR", u_q, DIV_DARK_CMAP)),
        ("c", "Enhancement Factor", np.log10(np.clip(sl["ef"], *ef_lim)), ef_lim, [lines_L, lines_R], [(1, 1, 1, 0.55), (0, 0, 0, 0.45)],
         f"$\\mathrm{{EE}}_V(\\lambda_\\mathrm{{L}}, \\lambda_\\mathrm{{R}}) = {spec['peak_val']:,.0f}$",
         f"$\\tilde{{P}}_\\mathrm{{L}} = {p_disp/lam_l:.2f}$", ("ef_gS", "ef_gM", lambda v: ef_to_u(v, ef_lim), cmap)),
    ]

    z_ticks_nm = [v * lam_l for v in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0) if v * lam_l <= z_hi + 1e-6]
    z_tlabels = [f"{v / lam_l:.1f}" for v in z_ticks_nm]
    tpcs = []

    x_positions = [
        left_cm,
        left_cm + panel_w_cm + gap_ab_cm,
        left_cm + 2 * panel_w_cm + gap_ab_cm + gap_bc_cm,
    ]
    for idx, (tag, title_s, field_log, lims, lsets, lcols, stat_s, p_callout, bp) in enumerate(panels):
        x0 = x_positions[idx]
        ax = fig.add_axes([x0 / fig_w_cm, bottom_cm / fig_h_cm, panel_w_cm / fig_w_cm, panel_h_cm / fig_h_cm])
        ax.set_facecolor("#000000")

        tpc = ax.tripcolor(triang, field_log, shading="gouraud", cmap=cmap, vmin=np.log10(lims[0]), vmax=np.log10(lims[1]), rasterized=False, zorder=1)
        tpcs.append(tpc)

        for lset, col in zip(lsets, lcols):
            if lset:
                c = (1.0, 1.0, 1.0, 0.50) if col == "white" else col
                ax.add_collection(LineCollection(lset, colors=[c], linewidths=0.42, capstyle="round", joinstyle="round", zorder=2))

        sk, mk, ufn, bcm = bp
        draw_charge_and_ef_overlay(
            ax, r_nm, sl["z_center"], p_nm, bands, sk, mk, ufn, bcm,
            gap_frac=0.050, band_frac=0.085, z_mir_pad_override=z_mir_pad,
        )
        ax.add_patch(Circle((0.0, sl["z_center"]), r_nm, fill=False, edgecolor="black", linewidth=0.60, zorder=5))
        ax.axhline(0.0, color="black", linewidth=0.65, zorder=5)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(y_min, y_max)
        ax.set_ylim(-z_mir_pad, z_hi)
        if idx == 1:
            zr_ticks_nm = [v * wl_r_peak for v in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5) if v * wl_r_peak <= z_hi + 1e-6]
            zr_tlabels = [f"{v / wl_r_peak:.1f}" for v in zr_ticks_nm]
            ax.set_yticks(zr_ticks_nm)
            ax.set_yticklabels(zr_tlabels)
            ax.tick_params(axis="y", which="both", length=3.0, width=0.50, colors="black", labelsize=7.0, labelleft=False, labelright=True)
            ax.yaxis.set_label_position("right")
            ax.set_ylabel("$\\tilde{z}_\\mathrm{R}$", fontsize=8.0, fontweight="normal", color="black", labelpad=3.0)
        else:
            ax.set_yticks(z_ticks_nm)
            ax.set_yticklabels(z_tlabels)
            ax.tick_params(axis="y", which="both", length=3.0, width=0.50, colors="black", labelsize=7.0, labelleft=(idx == 0))
            if idx == 0:
                ax.set_ylabel("$\\tilde{z}_\\mathrm{L}$", fontsize=8.0, fontweight="normal", color="black")
        ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)

        ax.set_title(f"({tag})  {title_s}", loc="left", fontsize=8.0, fontweight="bold", color="black", pad=4.0)
        ax.text(0.04, 0.965, stat_s, transform=ax.transAxes, ha="left", va="top", fontsize=6.4, fontweight="normal", color="white",
                bbox=dict(boxstyle="round,pad=0.22", facecolor=(0, 0, 0, 0.58), edgecolor="none"), zorder=6)

        # D/P and P/lambda callouts (arrow above, label directly below, no whiteout frame)
        x_trans = ax.get_xaxis_transform()
        y_d_arr, y_d_txt = -0.014, -0.020
        y_p_arr, y_p_txt = -0.048, -0.054
        for xp in (-r_nm, r_nm):
            ax.plot([xp, xp], [-0.006, y_d_arr - 0.008], transform=x_trans, color="black", lw=0.50, clip_on=False)
        ax.annotate("", xy=(r_nm, y_d_arr), xytext=(-r_nm, y_d_arr), xycoords=x_trans, textcoords=x_trans,
                    arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6.5), annotation_clip=False)
        ax.text(0.0, y_d_txt, f"$\\phi = {d_disp/p_disp:.2f}$", transform=x_trans, ha="center", va="top", fontsize=7.0, fontweight="normal",
                color="black", clip_on=False)

        for xp in (y_min, y_max):
            ax.plot([xp, xp], [-0.006, y_p_arr - 0.008], transform=x_trans, color="black", lw=0.50, clip_on=False)
        ax.annotate("", xy=(y_max, y_p_arr), xytext=(y_min, y_p_arr), xycoords=x_trans, textcoords=x_trans,
                    arrowprops=dict(arrowstyle="<->", color="black", lw=0.50, shrinkA=0, shrinkB=0, mutation_scale=6.5), annotation_clip=False)
        ax.text(0.0, y_p_txt, p_callout, transform=x_trans, ha="center", va="top", fontsize=7.0, fontweight="normal",
                color="black", clip_on=False)

    # Split colorbars under (a)-(b): |E|/|E0| (left) & Surface Charge sigma_s (right)
    w_ab = 2 * panel_w_cm + gap_ab_cm
    w_cb = 0.47 * w_ab
    cax1 = fig.add_axes([left_cm / fig_w_cm, cbar_y_cm / fig_h_cm, w_cb / fig_w_cm, 0.25 / fig_h_cm])
    cb1 = fig.colorbar(tpcs[0], cax=cax1, orientation="horizontal")
    cb1.set_ticks(np.log10(e_ticks))
    cb1.set_ticklabels([f"{t:g}" for t in e_ticks])
    cb1.ax.tick_params(labelsize=6.8, direction="in", length=2.8, width=0.50, colors="black")
    cb1.outline.set_linewidth(0.50)
    cb1.set_label("$|\\widetilde{\\mathbf{E}}| / |E_0|$", fontsize=7.8, fontweight="normal", labelpad=2.5)

    caxQ = fig.add_axes([(left_cm + w_ab - w_cb) / fig_w_cm, cbar_y_cm / fig_h_cm, w_cb / fig_w_cm, 0.25 / fig_h_cm])
    smQ = ScalarMappable(norm=Normalize(vmin=-1.0, vmax=1.0), cmap=DIV_DARK_CMAP)
    smQ.set_array([])
    cbQ = fig.colorbar(smQ, cax=caxQ, orientation="horizontal")
    cbQ.set_ticks(q_ticks)
    cbQ.set_ticklabels(q_labels)
    cbQ.ax.tick_params(labelsize=6.8, direction="in", length=2.8, width=0.50, colors="black")
    cbQ.outline.set_linewidth(0.50)
    cbQ.set_label("Surface Charge $\\sigma_s$ (a.u.)", fontsize=7.8, fontweight="normal", labelpad=2.5)

    # Colorbar under (c): EF(r; omega_L, omega_R)
    cax2 = fig.add_axes([x_positions[2] / fig_w_cm, cbar_y_cm / fig_h_cm, panel_w_cm / fig_w_cm, 0.25 / fig_h_cm])
    cb2 = fig.colorbar(tpcs[2], cax=cax2, orientation="horizontal")
    cb2.set_ticks(np.log10(ef_ticks))
    cb2.set_ticklabels(ef_tlabels)
    cb2.ax.tick_params(labelsize=6.8, direction="in", length=2.8, width=0.50, colors="black")
    cb2.outline.set_linewidth(0.50)
    cb2.set_label("$\\mathrm{EF}(\\mathbf{r}; \\omega_\\mathrm{L}, \\omega_\\mathrm{R})$", fontsize=7.8, fontweight="normal", labelpad=2.5)

    # Panel (d): EE_V(Delta nu) spectrum from laser line (0 cm^-1) to 4200 cm^-1
    ax_d = fig.add_axes([
        left_cm / fig_w_cm,
        spec_bottom_cm / fig_h_cm,
        (fig_w_cm - left_cm - right_cm) / fig_w_cm,
        spec_h_cm / fig_h_cm,
    ])
    ax_d.set_facecolor((1.0, 1.0, 1.0, 0.10))
    sh_pred = spec["shifts_pred"]
    eev_pred = spec["eev_pred"]
    sh_sim = spec["shifts_sim"]
    eev_sim = spec["eev_sim"]
    eev_b = float(spec["eev_broad_pred"])
    eev_L = float(spec["eev_laser_pred"])

    broad_mask = sh_pred >= 100.0
    ax_d.fill_between(sh_pred[broad_mask], 1.0, eev_pred[broad_mask], color="#241ec3", alpha=0.18, zorder=2)
    ax_d.plot(sh_pred, eev_pred, color="#241ec3", linewidth=1.0, label="Surrogate Predictions", zorder=3)
    if adapt is not None:
        # Plot ALL adaptive FEM knots as transparent hollow black circles (preserving opaque gold ^ for maxima)
        ax_d.plot(
            adapt["shift"], adapt["eev"], "o", markersize=4.0,
            markerfacecolor="none", markeredgecolor=(0.0, 0.0, 0.0, 0.50), markeredgewidth=0.80,
            linestyle="none", label=f"Adaptive FEM (N={len(adapt['shift'])})", zorder=4,
        )
    else:
        ax_d.plot(
            sh_sim, eev_sim, "o", markersize=4.0,
            markerfacecolor="none", markeredgecolor=(0.0, 0.0, 0.0, 0.50), markeredgewidth=0.80,
            linestyle="none", label="FEM Simulations", zorder=4,
        )

    ax_d.axhline(eev_b, color="#241ec3", linestyle="--", linewidth=0.50, zorder=4)
    ax_d.axvline(shift_cm1, color="#c9942c", linestyle="--", linewidth=0.50, zorder=4)
    ax_d.plot(shift_cm1, spec["peak_val"], "^", markersize=4.5, markerfacecolor="#c9942c", markeredgecolor="black", markeredgewidth=0.50, zorder=5)

    ax_d.set_yscale("log")
    y_lo = max(1.0, float(min(np.min(eev_pred), np.min(eev_sim))) * 0.65)
    y_hi = float(max(np.max(eev_pred), np.max(eev_sim))) * 2.25
    ax_d.set_xlim(0.0, 4200.0)
    ax_d.set_ylim(y_lo, y_hi)

    _lbl_bbox = dict(boxstyle="round,pad=0.18", facecolor=(1.0, 1.0, 1.0, 0.50), edgecolor="none")
    # Keep EE_V^L clear of flat early-Stokes plateaus (e.g., 2|3, 2|4, 2|5)
    _early_mask = (sh_pred >= 40.0) & (sh_pred <= 450.0)
    _flat_early = bool(np.any(_early_mask) and (float(np.max(eev_pred[_early_mask])) > 0.65 * eev_L))
    _eev_l_y = eev_L * 1.18 if _flat_early else eev_L
    _eev_l_va = "bottom" if _flat_early else "center"
    ax_d.text(
        0.018, _eev_l_y,
        f"$\\mathrm{{EE}}_V^{{\\mathrm{{L}}}} = {eev_L:,.0f}$",
        transform=ax_d.get_yaxis_transform(), ha="left", va=_eev_l_va, fontsize=7.0, fontweight="normal", color="black",
        bbox=_lbl_bbox, zorder=6,
    )
    ax_d.text(
        0.015, eev_b,
        f"$\\mathrm{{EE}}_V^{{\\mathrm{{broad}}}} = {eev_b:,.0f}$",
        transform=ax_d.get_yaxis_transform(), ha="left", va="center", fontsize=7.0, fontweight="normal", color="black",
        bbox=_lbl_bbox, zorder=6,
    )
    pk_x = shift_cm1 + 60 if shift_cm1 < 500 else shift_cm1
    pk_ha = "left" if shift_cm1 < 500 else "center"
    pk_y = spec["peak_val"] * 1.35 if (shift_cm1 < 500 and abs(spec["peak_val"] - eev_L) / eev_L < 0.35) else spec["peak_val"] * 1.25
    ax_d.text(
        pk_x, pk_y,
        f"$\\Delta\\widetilde{{\\nu}}_{{\\mathrm{{peak}}}} = {shift_cm1:.0f}$ cm$^{{-1}}$ ({wl_r_peak:.0f} nm)",
        ha=pk_ha, va="bottom", fontsize=7.0, fontweight="normal", color="#825b00", zorder=5,
    )

    ax_d.grid(True, which="major", linestyle="-", color="black", alpha=0.10, linewidth=0.50)
    ax_d.set_xlabel("Raman Shift $\\Delta\\widetilde{\\nu}$ (cm$^{-1}$)", fontsize=8.0, fontweight="normal", labelpad=2.5)
    ax_d.set_ylabel("$\\mathrm{EE}_V(\\Delta\\widetilde{\\nu})$", fontsize=8.0, fontweight="normal", labelpad=3.0)
    ax_d.tick_params(labelsize=7.0, direction="in", length=3.0, width=0.50, colors="black", top=False, right=True)
    ax_d.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.24), frameon=True, facecolor="white",
        edgecolor="none", framealpha=0.50, fontsize=6.8, ncol=2,
        handlelength=1.4, columnspacing=1.1, handletextpad=0.45,
    )

    teal = "#00736e"
    ax_top = ax_d.twiny()
    ax_top.set_xlim(ax_d.get_xlim())
    lam_ticks = [800, 850, 900, 950, 1000, 1050, 1100, 1150]
    lam_pos = [(1e7 / lam_l) - (1e7 / lt) for lt in lam_ticks]
    valid_top = [(pos, lbl) for pos, lbl in zip(lam_pos, lam_ticks) if 0.0 <= pos <= 4200.0]
    ax_top.set_xticks([p for p, _ in valid_top])
    ax_top.set_xticklabels([str(l) for _, l in valid_top])
    ax_top.grid(True, which="major", axis="x", linestyle="-", color=teal, alpha=0.18, linewidth=0.50)
    ax_top.set_axisbelow(True)
    ax_top.spines["top"].set_color(teal)
    ax_top.spines["top"].set_linewidth(0.50)
    ax_top.tick_params(labelsize=7.0, direction="in", length=3.0, width=0.50, colors=teal)
    ax_top.set_xlabel("Wavelength $\\lambda_\\mathrm{R}$ (nm)", fontsize=8.0, fontweight="normal", color=teal, labelpad=3.0)
    ax_top.set_title("(d)  EE$_{\\mathbf{V}}$ Spectrum", loc="left", fontsize=8.0, fontweight="bold", color="black", pad=2.0)

    save_with_retry(fig, out_dir, f"nearfield-2d-twowl-{slug}")
    plt.close(fig)
    print(f"[nearfield-2d-twowl] Exported nearfield-2d-twowl-{slug}.{{pdf,png}} (EE_V_broad={eev_b:.1f}, peak={spec['peak_val']:.1f}@{shift_cm1:.0f}cm-1, q_max={q_max:.1f})")


def main() -> None:
    import scipy.io

    repo_root = THIS_DIR.parents[3]
    mat_dir = repo_root / "Database" / "Raw" / "Simulation" / "nearfield-3d"
    adapt_dir = repo_root / "Database" / "Raw" / "Simulation" / "adaptive-spectral-fem"
    out_dir = THIS_DIR.parent / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmap_path = repo_root / "Codebase" / "ASSTEROID" / "src" / "vis" / "AssteroidColormap.txt"
    surr_cache_path = THIS_DIR / ".cache" / "twowl_surrogate_spectra.mat"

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
    })
    cmap = load_assteroid_cmap(cmap_path, n_colors=256)
    surr_cache = scipy.io.loadmat(str(surr_cache_path), simplify_cells=True)

    only_slugs = set(sys.argv[1:]) if len(sys.argv) > 1 else None

    loaded = []
    for slug, mode_lbl in MODES_TWOWL:
        mat_path = mat_dir / f"nearfield-3d-EEvBroad-{slug}.mat"
        if not mat_path.exists():
            print(f"[skip] Missing {mat_path.name}")
            continue
        sl = slice_twowl_mesh_x0(mat_path, z_max_keep=None)
        spec = load_eev_spectrum(surr_cache, mode_lbl)
        bands = extract_air_surface_bands(mat_path, two_wl=True, az_half_deg=15.0)
        loaded.append((slug, mode_lbl, sl, spec, bands))

    if loaded:
        # Uniform aspect ratio across ALL 9 EE_V_broad modes (Figs. S7-S15)
        r_max = min(float(sl["z_max_data"]) / float(sl["P_nm"]) for _, _, sl, _, _ in loaded)
        print(f"[nearfield-2d-twowl] Uniform aspect ratio z_hi/P = {r_max:.4f} (max data height)")

        import json
        v2_knots_path = THIS_DIR / ".cache" / "twowl_adaptive_v2_knots.json"
        v2_knots = json.loads(v2_knots_path.read_text(encoding="utf-8")) if v2_knots_path.exists() else {}

        for slug, mode_lbl, sl, spec, bands in loaded:
            if only_slugs and slug not in only_slugs:
                continue
            adapt = None
            b_key = f"b_{slug}"
            if slug in ADAPTIVE_SWEEP_FILES:
                ap = adapt_dir / ADAPTIVE_SWEEP_FILES[slug]
                if ap.exists():
                    adapt = load_adaptive_fem_sweep(ap)
            elif b_key in v2_knots:
                vk = v2_knots[b_key]
                adapt = {
                    "shift": np.asarray(vk["shiftCm1"], dtype=float),
                    "eev": np.asarray(vk["EE_V"], dtype=float),
                }
            z_hi = r_max * float(sl["P_nm"])
            render_mode_figure(slug, mode_lbl, sl, spec, bands, cmap, out_dir, z_hi=z_hi, adapt=adapt)


if __name__ == "__main__":
    main()
