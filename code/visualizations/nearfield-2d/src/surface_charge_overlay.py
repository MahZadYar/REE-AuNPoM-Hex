"""
Shared pure-vector surface-charge & air-side surface-EF stripe overlay helpers
for the 2D E-plane (x = 0, y-z) near-field visualizations.

- Extracts air-side surface normal field directly from SERS_Volume domain
  boundary nodes (no COMSOL re-run needed; exact match to air-side surface
  export with outward +z_hat normal on the flat mirror plane).
- Sphere azimuthal wedge: +-15 deg (30 deg full width) about the y-z E-plane
  (fallback +-35 deg only if fewer than 35 boundary nodes fall inside +-15 deg).
- Mirror strip: |x| < max(50 nm, 0.08 * P_nm), outward +z_hat normal.
- Symmetry folding via modified Akima (makima): odd symmetry for surface charge
  sigma_s, even symmetry in log10 for air-side surface EF.
- Pure-vector PolyCollection annular / horizontal quad bands separated from
  black metal borders by a crisp black gap (zero circular markers, zero ticks).
"""

from __future__ import annotations

from pathlib import Path

import h5py
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, Rectangle
import numpy as np
from scipy.interpolate import Akima1DInterpolator

DIV_DARK_CMAP = LinearSegmentedColormap.from_list(
    "okhsl_div_dark_red",
    [
        "#a7bbf9",
        "#5d78da",
        "#241ec3",
        "#080050",
        "#000000",
        "#3a000c",
        "#8f0e1f",
        "#d93829",
        "#ff9a7a",
    ],
    N=512,
)

S0_CHARGE = 2.0


def _cvec(grp: h5py.Group) -> np.ndarray:
    return (np.array(grp["real"], dtype=float) + 1j * np.array(grp["imag"], dtype=float)).ravel()


def sig_to_u(v: np.ndarray, max_sig: float) -> np.ndarray:
    """Map signed surface charge onto [0, 1] using symmetric arcsinh compression."""
    nm = float(np.arcsinh(max(max_sig, 1e-6) / S0_CHARGE))
    return 0.5 * (np.clip(np.arcsinh(v / S0_CHARGE) / nm, -1.0, 1.0) + 1.0)


def ef_to_u(v: np.ndarray, ef_lim: tuple[float, float]) -> np.ndarray:
    """Map positive surface EF onto [0, 1] in log10 space."""
    lv = np.log10(np.clip(v, ef_lim[0], ef_lim[1]))
    lo, hi = np.log10(ef_lim[0]), np.log10(ef_lim[1])
    return (lv - lo) / (hi - lo)


def charge_cbar_ticks(q_max: float) -> tuple[list[float], list[str]]:
    """Return symmetric [-1, -0.5, 0, 0.5, 1] colorbar positions and labels."""
    q_mid = float(np.sinh(0.5 * np.arcsinh(max(q_max, 1e-6) / S0_CHARGE)) * S0_CHARGE)
    ticks = [-1.0, -0.5, 0.0, 0.5, 1.0]
    labels = [f"−{q_max:.0f}", f"−{q_mid:.0f}", "0", f"+{q_mid:.0f}", f"+{q_max:.0f}"]
    return ticks, labels


def _sym_master(
    coord: np.ndarray,
    vals: np.ndarray,
    max_coord: float,
    merge_tol: float,
    n_half: int = 360,
    parity: str = "odd",
    zero_right_end: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Fold +/- side observations into a single symmetry-enforced makima master curve."""
    c_pos = np.abs(coord)
    if parity == "odd":
        v_pos = np.where(coord >= 0.0, vals, -vals)
        extras_c = [0.0] + ([max_coord] if zero_right_end else [])
        extras_v = [0.0] + ([0.0] if zero_right_end else [])
        c_all = np.concatenate([extras_c, c_pos])
        v_all = np.concatenate([extras_v, v_pos])
    else:
        c_all, v_all = c_pos, vals

    ord_i = np.argsort(c_all)
    cs, vs = c_all[ord_i], v_all[ord_i]
    cu: list[float] = []
    vu: list[float] = []
    cc, cv = [cs[0]], [vs[0]]
    for ci, vi in zip(cs[1:], vs[1:]):
        if ci - cc[-1] < merge_tol:
            cc.append(ci)
            cv.append(vi)
        else:
            if parity == "odd" and 0.0 in cc:
                cu.append(0.0)
                vu.append(0.0)
            elif parity == "odd" and zero_right_end and max_coord in cc:
                cu.append(max_coord)
                vu.append(0.0)
            else:
                cu.append(float(np.mean(cc)))
                vu.append(float(np.mean(cv)))
            cc, cv = [ci], [vi]
    if parity == "odd" and zero_right_end and max_coord in cc:
        cu.append(max_coord)
        vu.append(0.0)
    else:
        cu.append(float(np.mean(cc)))
        vu.append(float(np.mean(cv)))

    cu_a, vu_a = np.asarray(cu, float), np.asarray(vu, float)
    cg_pos = np.linspace(0.0, max_coord, n_half + 1)
    if parity == "even":
        interp = Akima1DInterpolator(cu_a, np.log10(np.maximum(vu_a, 1e-6)), method="makima")
        vg_pos = 10.0 ** interp(cg_pos, extrapolate=True)
        return np.concatenate([-cg_pos[:0:-1], cg_pos]), np.concatenate([vg_pos[:0:-1], vg_pos])

    interp = Akima1DInterpolator(cu_a, vu_a, method="makima")
    vg_pos = interp(cg_pos, extrapolate=True)
    vg_pos[0] = 0.0
    if zero_right_end:
        vg_pos[-1] = 0.0
    return np.concatenate([-cg_pos[:0:-1], cg_pos]), np.concatenate([-vg_pos[:0:-1], vg_pos])


def extract_air_surface_bands(
    mat_path: Path,
    two_wl: bool = True,
    az_half_deg: float = 15.0,
) -> dict[str, np.ndarray | float | int]:
    """
    Extract air-side surface-charge (and air-side surface EF when two_wl=True)
    profiles along the +-az_half_deg (default +-15 deg, 30 deg full width)
    E-plane azimuthal wedge from SERS_Volume domain boundary nodes.
    """
    with h5py.File(mat_path, "r") as f:
        p_nm = float(np.array(f["P_nm"])[0, 0])
        r_nm = float(np.array(f["r_nm"])[0, 0])
        p = np.array(f["p_nm"], dtype=float)
        dom = np.array(f["dom"]).ravel().astype(int)
        sers = np.array(f["domIds"]["SERS_Volume"]).ravel().astype(int)
        if two_wl:
            eL = np.column_stack([_cvec(f["Ex_L"]), _cvec(f["Ey_L"]), _cvec(f["Ez_L"])])
            eR = np.column_stack([_cvec(f["Ex_R"]), _cvec(f["Ey_R"]), _cvec(f["Ez_R"])])
        else:
            eL = np.column_stack([_cvec(f["Ex"]), _cvec(f["Ey"]), _cvec(f["Ez"])])
            eR = None

    is_air = np.isin(dom, sers)
    rmag = np.linalg.norm(p, axis=1)
    z_mir = -(r_nm + 5.0)
    on_sph = is_air & (np.abs(rmag - r_nm) < 1.0)
    on_mir = is_air & (np.abs(p[:, 2] - z_mir) < 1.0)

    # Sphere azimuthal wedge about y-z E-plane (fallback +-35 deg if sparse)
    az_full = np.degrees(np.abs(np.arctan2(p[:, 0], np.maximum(np.abs(p[:, 1]), 1e-9))))
    used_az = float(az_half_deg)
    mer_sph = on_sph & (np.abs(p[:, 1]) > 1e-6) & (az_full <= az_half_deg)
    if int(np.sum(mer_sph)) < 35:
        used_az = 35.0
        mer_sph = on_sph & (np.abs(p[:, 1]) > 1e-6) & (az_full <= used_az)

    rhat = p[mer_sph] / rmag[mer_sph, None]
    ang_sph = np.degrees(np.arctan2(p[mer_sph, 1], -p[mer_sph, 2]))  # 0 deg = nanogap (-z), 180 deg = apex (+z)
    enL_s = np.sum(rhat * eL[mer_sph], axis=1)
    pos_m = ang_sph > 0
    phiL = np.angle(enL_s[pos_m][np.argmax(np.abs(enL_s[pos_m]))])
    sigL_s = np.real(enL_s * np.exp(-1j * phiL))

    # Flat mirror strip (|x| < max(50 nm, 0.08 * P_nm)), outward air-gap normal +z_hat
    xcut = max(50.0, 0.08 * p_nm)
    mer_mir = on_mir & (np.abs(p[:, 0]) < xcut)
    y_mir = p[mer_mir, 1]
    sigL_m = np.real(eL[mer_mir, 2] * np.exp(-1j * phiL))

    ang_g, sgL = _sym_master(ang_sph, sigL_s, 180.0, merge_tol=0.25, parity="odd", zero_right_end=True)
    ym_g, smL = _sym_master(y_mir, sigL_m, 0.5 * p_nm, merge_tol=3.0, parity="odd", zero_right_end=False)

    out: dict[str, np.ndarray | float | int] = {
        "ang_g": ang_g,
        "sgL": sgL,
        "ym_g": ym_g,
        "smL": smL,
        "P_nm": p_nm,
        "r_nm": r_nm,
        "n_sph": int(np.sum(mer_sph)),
        "n_mir": int(np.sum(mer_mir)),
        "az_half_deg": used_az,
    }
    if two_wl and eR is not None:
        enR_s = np.sum(rhat * eR[mer_sph], axis=1)
        phiR = np.angle(enR_s[pos_m][np.argmax(np.abs(enR_s[pos_m]))])
        sigR_s = np.real(enR_s * np.exp(-1j * phiR))
        sigR_m = np.real(eR[mer_mir, 2] * np.exp(-1j * phiR))
        ef_s = np.abs(np.sum(eL[mer_sph] * eR[mer_sph], axis=1)) ** 2
        ef_m = np.abs(np.sum(eL[mer_mir] * eR[mer_mir], axis=1)) ** 2
        _, sgR = _sym_master(ang_sph, sigR_s, 180.0, merge_tol=0.25, parity="odd", zero_right_end=True)
        _, smR = _sym_master(y_mir, sigR_m, 0.5 * p_nm, merge_tol=3.0, parity="odd", zero_right_end=False)
        _, ef_gS = _sym_master(ang_sph, ef_s, 180.0, merge_tol=0.25, parity="even")
        _, ef_gM = _sym_master(y_mir, ef_m, 0.5 * p_nm, merge_tol=3.0, parity="even")
        out.update({"sgR": sgR, "smR": smR, "ef_gS": ef_gS, "ef_gM": ef_gM})
    return out


def add_vector_ring_band(
    ax,
    cx: float,
    cz: float,
    r_in: float,
    r_out: float,
    ang_deg: np.ndarray,
    vals: np.ndarray,
    u_fn,
    cmap_obj,
    half: str = "full",
) -> None:
    """Draw a seamless pure-vector annular quad band inside the nanoparticle."""
    if half == "left":
        m = ang_deg <= 0.0
    elif half == "right":
        m = ang_deg >= 0.0
    else:
        m = np.ones_like(ang_deg, dtype=bool)
    ag, vv = ang_deg[m], vals[m]
    rad = np.radians(ag)
    s, c = np.sin(rad), np.cos(rad)
    xi, zi = cx + r_in * s, cz - r_in * c
    xo, zo = cx + r_out * s, cz - r_out * c
    quads = np.stack(
        [
            np.column_stack([xi[:-1], zi[:-1]]),
            np.column_stack([xo[:-1], zo[:-1]]),
            np.column_stack([xo[1:], zo[1:]]),
            np.column_stack([xi[1:], zi[1:]]),
        ],
        axis=1,
    )
    fcols = cmap_obj(u_fn(0.5 * (vv[:-1] + vv[1:])))
    ax.add_collection(
        PolyCollection(quads, facecolors=fcols, edgecolors=fcols, linewidths=0.22, antialiased=True, zorder=4)
    )


def add_vector_mirror_band(
    ax,
    y_arr: np.ndarray,
    z_bot: float,
    z_top: float,
    vals: np.ndarray,
    u_fn,
    cmap_obj,
    half: str = "full",
) -> None:
    """Draw a seamless pure-vector horizontal quad band beneath the mirror IBC plane."""
    if half == "left":
        m = y_arr <= 0.0
    elif half == "right":
        m = y_arr >= 0.0
    else:
        m = np.ones_like(y_arr, dtype=bool)
    ya, vv = y_arr[m], vals[m]
    quads = np.stack(
        [
            np.column_stack([ya[:-1], np.full(len(ya) - 1, z_bot)]),
            np.column_stack([ya[:-1], np.full(len(ya) - 1, z_top)]),
            np.column_stack([ya[1:], np.full(len(ya) - 1, z_top)]),
            np.column_stack([ya[1:], np.full(len(ya) - 1, z_bot)]),
        ],
        axis=1,
    )
    fcols = cmap_obj(u_fn(0.5 * (vv[:-1] + vv[1:])))
    ax.add_collection(
        PolyCollection(quads, facecolors=fcols, edgecolors=fcols, linewidths=0.22, antialiased=True, zorder=4)
    )


def draw_charge_and_ef_overlay(
    ax,
    r_nm: float,
    z_center: float,
    p_nm: float,
    bands: dict[str, np.ndarray | float | int],
    sph_key: str,
    mir_key: str,
    u_fn,
    b_cmap,
    gap_frac: float = 0.050,
    band_frac: float = 0.085,
    min_gap_nm: float = 0.0,
    min_band_nm: float = 0.0,
    half: str = "full",
    z_mir_pad_override: float | None = None,
) -> float:
    """Paint black metal backing + thin pure-vector ring & mirror stripe separated by a gap."""
    gap_nm = max(gap_frac * r_nm, min_gap_nm)
    t_band_nm = max(band_frac * r_nm, min_band_nm)
    z_mir_pad = z_mir_pad_override if z_mir_pad_override is not None else (gap_nm + t_band_nm + max(10.0, 0.03 * r_nm))
    r_out = r_nm - gap_nm
    r_in = max(0.05 * r_nm, r_out - t_band_nm)
    z_mtop, z_mbot = -gap_nm, -gap_nm - t_band_nm

    if half == "full":
        ax.add_patch(Circle((0.0, z_center), r_nm, facecolor="#000000", edgecolor="none", zorder=3))
        ax.add_patch(Rectangle((-0.5 * p_nm, -z_mir_pad), p_nm, z_mir_pad, facecolor="#000000", edgecolor="none", zorder=2))
    add_vector_ring_band(ax, 0.0, z_center, r_in, r_out, bands["ang_g"], bands[sph_key], u_fn, b_cmap, half=half)
    add_vector_mirror_band(ax, bands["ym_g"], z_mbot, z_mtop, bands[mir_key], u_fn, b_cmap, half=half)
    return z_mir_pad
