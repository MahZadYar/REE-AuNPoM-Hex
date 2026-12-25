"""Generate spectral cross-metric and self-correlation tables in Laser-Scaled (P_tilde_L, phi)
and Co-Moving Scattering (P_tilde_R, phi) coordinate frames.

Reads:
    - Database/database_Pred_spectral.h5 (400,000-point 800x500 (P_tilde_L, phi) spectral cube)
    - Database/database.mat (db.Sim: 6,138 QA-valid full-wave 3D FEM geometries x 30 wavelengths)

Writes:
    - Deliverables/Tables/spectral-frame-correlations/out/spectral-frame-correlations.tex
    - Deliverables/Tables/spectral-frame-correlations/out/spectral-frame-correlations.md
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
import h5py
import numpy as np
import scipy.io as sio
from scipy.interpolate import RegularGridInterpolator
from scipy.stats import rankdata


METRICS = ["Abs", "EF_max", "EE_V", "EE_S"]
METRIC_TEX = {
    "Abs": r"$\mathrm{Abs}(\lambda_R)$",
    "EF_max": r"$E^4_{\max}(\lambda_R)$",
    "EE_V": r"$\mathrm{EE}_V(\Delta\widetilde{\nu})$",
    "EE_S": r"$\mathrm{EE}_S(\Delta\widetilde{\nu})$",
}
METRIC_SHORT_TEX = {
    "Abs": r"$\mathrm{Abs}$",
    "EF_max": r"$E^4_{\max}$",
    "EE_V": r"$\mathrm{EE}_V$",
    "EE_S": r"$\mathrm{EE}_S$",
}
METRIC_ROLE = {
    "Abs": r"Single-$\lambda$ (far-field)",
    "EF_max": r"Single-$\lambda$ (0D hotspot)",
    "EE_V": r"Two-$\lambda$ (3D volume)",
    "EE_S": r"Two-$\lambda$ (2D surface)",
}
PAIRS = [
    ("EE_V", "EE_S", r"Intra-family (two-$\lambda$)"),
    ("Abs", "EF_max", r"Intra-family (single-$\lambda$)"),
    ("Abs", "EE_V", r"Cross-family (main pair)"),
    ("Abs", "EE_S", r"Cross-family"),
    ("EF_max", "EE_V", r"Cross-family"),
    ("EF_max", "EE_S", r"Cross-family"),
]


def pearson_fast(x: np.ndarray, y: np.ndarray) -> float:
    m = np.isfinite(x) & np.isfinite(y)
    xm = x[m].astype(np.float64, copy=False)
    ym = y[m].astype(np.float64, copy=False)
    xm = xm - xm.mean()
    ym = ym - ym.mean()
    denom = np.sqrt(np.dot(xm, xm) * np.dot(ym, ym))
    if denom == 0.0:
        return float("nan")
    return float(np.dot(xm, ym) / denom)


def spearman_exact(x: np.ndarray, y: np.ndarray) -> float:
    m = np.isfinite(x) & np.isfinite(y)
    rx = rankdata(x[m], method="average")
    ry = rankdata(y[m], method="average")
    return pearson_fast(rx, ry)


def decode_h5_slice(ds: h5py.Dataset, lam_idx: int) -> tuple[np.ndarray, np.ndarray]:
    raw = ds[lam_idx, :]
    min_val = float(np.asarray(ds.attrs["minVal"]).ravel()[0])
    max_val = float(np.asarray(ds.attrs["maxVal"]).ravel()[0])
    domain = ds.attrs["domain"]
    if isinstance(domain, bytes):
        domain = domain.decode("utf-8")
    elif isinstance(domain, np.ndarray):
        domain = str(domain.ravel()[0])
    domain = domain.strip().lower()

    nan_mask = raw == 65535
    y = min_val + raw.astype(np.float64) * ((max_val - min_val) / 65534.0)
    if domain == "log10":
        val_lin = 10.0 ** y
        val_log = y
    else:
        val_lin = y
        val_log = np.log10(np.maximum(y, 1e-12))
    val_lin[nan_mask] = np.nan
    val_log[nan_mask] = np.nan
    return val_lin, val_log


def invariance_r2(stack: np.ndarray) -> float:
    cnt = np.sum(np.isfinite(stack), axis=0)
    with np.errstate(invalid="ignore"):
        mean_uv = np.nanmean(stack, axis=0, keepdims=True)
    resid = stack - mean_uv
    mask = np.isfinite(stack) & np.isfinite(mean_uv) & (cnt[None, :, :] >= 2)
    var_tot = np.var(stack[mask].astype(np.float64))
    var_res = np.var(resid[mask].astype(np.float64))
    return float(1.0 - var_res / var_tot)


def main() -> None:
    script_path = Path(__file__).resolve()
    out_dir = script_path.parent.parent / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    root_dir = script_path.parents[4]
    h5_path = root_dir / "Database" / "database_Pred_spectral.h5"
    mat_path = root_dir / "Database" / "database.mat"

    print(f"[spectral-frame-correlations] Reading {h5_path} ...")
    with h5py.File(h5_path, "r") as f:
        lam_all = f["Pred/lambda"][:].ravel()
        rs_all = f["Pred/RamanShift"][:].ravel()
        p_all = f["Pred/period"][:].ravel()
        r_all = f["Pred/radius"][:].ravel()
        d_all = 2.0 * r_all

        lamL = 785.0
        u_all = np.round(p_all / lamL, 9)
        phi_all = np.round(d_all / p_all, 9)
        uU = np.unique(u_all)
        phiU = np.unique(phi_all)
        iu = np.searchsorted(uU, u_all)
        iphi = np.searchsorted(phiU, phi_all)
        nPhi, nU = len(phiU), len(uU)
        assert nPhi * nU == len(p_all), f"Expected rectangular (u, phi) grid, got {nU}x{nPhi} vs {len(p_all)}"

        # 43 canonical slices: 0 cm^-1 (785 nm) + 100..4200 cm^-1 in 100 cm^-1 steps
        shifts_target = np.concatenate([[0.0], np.arange(100.0, 4201.0, 100.0)])
        lam_idxs = [int(np.argmin(np.abs(rs_all - s))) for s in shifts_target]
        lams = lam_all[lam_idxs]
        shifts = rs_all[lam_idxs]
        nL = len(lam_idxs)

        # Frame L: Static Laser Frame (P_tilde_L in [0.70, 1.80], phi in [0.10, 0.98])
        uL_vec = np.linspace(float(uU[0]), float(uU[-1]), 220)
        v_vec = np.linspace(float(phiU[0]), float(phiU[-1]), 177)
        UL, VL = np.meshgrid(uL_vec, v_vec, indexing="xy")
        valid_L = np.ones_like(UL, dtype=bool)

        # Frame R: Co-Moving Scattering Frame (full union P_tilde_R in [u_min*lamL/lam_max, u_max])
        uR_min_union = float(uU[0]) * (lamL / float(lams[-1]))
        uR_max_union = float(uU[-1])
        uR_vec = np.linspace(uR_min_union, uR_max_union, 260)
        UR, VR = np.meshgrid(uR_vec, v_vec, indexing="xy")

        # Strictly matched common P_tilde overlap box valid across ALL 43 wavelengths in BOTH frames
        u_ov_min = float(uU[0])
        u_ov_max = float(uU[-1]) * (lamL / float(lams[-1]))
        uC_vec = np.linspace(u_ov_min, u_ov_max, 180)
        UC, VC = np.meshgrid(uC_vec, v_vec, indexing="xy")
        valid_C = np.ones_like(UC, dtype=bool)

        n_pts_L = int(valid_L.sum())
        n_pts_C = int(valid_C.sum())
        print(
            f"[spectral-frame-correlations] nL={nL} slices | Laser Frame valid={n_pts_L}/slice "
            f"| Common P_tilde box [{u_ov_min:.3f}, {u_ov_max:.3f}] valid={n_pts_C}/slice"
        )

        stack_L_lin = {m: np.full((nL, *UL.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_L_log = {m: np.full((nL, *UL.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_R_lin = {m: np.full((nL, *UR.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_R_log = {m: np.full((nL, *UR.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_CL_lin = {m: np.full((nL, *UC.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_CL_log = {m: np.full((nL, *UC.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_CR_lin = {m: np.full((nL, *UC.shape), np.nan, dtype=np.float32) for m in METRICS}
        stack_CR_log = {m: np.full((nL, *UC.shape), np.nan, dtype=np.float32) for m in METRICS}

        pts_L = np.column_stack([VL[valid_L], UL[valid_L]])
        pts_CL = np.column_stack([VC[valid_C], UC[valid_C]])

        for k, li in enumerate(lam_idxs):
            lam_k = float(lams[k])
            # In Frame R, u_R = P / lam_k => u_L_equiv = u_R * (lam_k / lamL)
            UL_from_UR = UR * (lam_k / lamL)
            valid_Rk = (UL_from_UR >= uU[0]) & (UL_from_UR <= uU[-1])
            pts_Rk = np.column_stack([VR[valid_Rk], UL_from_UR[valid_Rk]])
            pts_CRk = np.column_stack([VC[valid_C], (UC * (lam_k / lamL))[valid_C]])

            for m in METRICS:
                v_lin, v_log = decode_h5_slice(f[f"Pred/{m}"], li)
                Z_lin = np.full((nPhi, nU), np.nan, dtype=np.float64)
                Z_log = np.full((nPhi, nU), np.nan, dtype=np.float64)
                Z_lin[iphi, iu] = v_lin
                Z_log[iphi, iu] = v_log

                interp_lin = RegularGridInterpolator(
                    (phiU, uU), Z_lin, method="linear", bounds_error=False, fill_value=np.nan
                )
                interp_log = RegularGridInterpolator(
                    (phiU, uU), Z_log, method="linear", bounds_error=False, fill_value=np.nan
                )

                stack_L_lin[m][k][valid_L] = interp_lin(pts_L)
                stack_L_log[m][k][valid_L] = interp_log(pts_L)
                stack_R_lin[m][k][valid_Rk] = interp_lin(pts_Rk)
                stack_R_log[m][k][valid_Rk] = interp_log(pts_Rk)
                stack_CL_lin[m][k][valid_C] = interp_lin(pts_CL)
                stack_CL_log[m][k][valid_C] = interp_log(pts_CL)
                stack_CR_lin[m][k][valid_C] = interp_lin(pts_CRk)
                stack_CR_log[m][k][valid_C] = interp_log(pts_CRk)

    # Cross-wavelength SD of Abs (%) in Co-Moving Frame R
    cnt_abs = np.sum(np.isfinite(stack_R_lin["Abs"]), axis=0)
    with np.errstate(invalid="ignore"):
        sd_abs_R = np.nanstd(stack_R_lin["Abs"], axis=0)
    med_sd_abs_R = float(np.nanmedian(sd_abs_R[cnt_abs >= 2]))
    print(f"[spectral-frame-correlations] Co-moving Abs median SD_lambda = {med_sd_abs_R:.3f}% pts")

    # ---- Panel A: Cross-Metric Correlations (Pooled 3D volume, EXACT full-sample Spearman) ----
    print("[spectral-frame-correlations] Computing Panel A (cross-metric pooled 3D & slice-wise)...")
    panel_a = []
    panel_a_slices = {}
    for a, b, role in PAIRS:
        rL_lin = pearson_fast(stack_L_lin[a].ravel(), stack_L_lin[b].ravel())
        rL_log = pearson_fast(stack_L_log[a].ravel(), stack_L_log[b].ravel())
        rhoL = spearman_exact(stack_L_log[a].ravel(), stack_L_log[b].ravel())

        rR_lin = pearson_fast(stack_CR_lin[a].ravel(), stack_CR_lin[b].ravel())
        rR_log = pearson_fast(stack_CR_log[a].ravel(), stack_CR_log[b].ravel())
        rhoR = spearman_exact(stack_CR_log[a].ravel(), stack_CR_log[b].ravel())

        rRfull_lin = pearson_fast(stack_R_lin[a].ravel(), stack_R_lin[b].ravel())
        rRfull_log = pearson_fast(stack_R_log[a].ravel(), stack_R_log[b].ravel())
        rhoRfull = spearman_exact(stack_R_log[a].ravel(), stack_R_log[b].ravel())

        sl_lin = [pearson_fast(stack_L_lin[a][k].ravel(), stack_L_lin[b][k].ravel()) for k in range(nL)]
        sl_log = [pearson_fast(stack_L_log[a][k].ravel(), stack_L_log[b][k].ravel()) for k in range(nL)]
        sl_rho = [spearman_exact(stack_L_log[a][k].ravel(), stack_L_log[b][k].ravel()) for k in range(nL)]

        panel_a.append(
            {
                "a": a,
                "b": b,
                "role": role,
                "L": (rL_lin, rL_log, rhoL),
                "R": (rR_lin, rR_log, rhoR),
                "R_full": (rRfull_lin, rRfull_log, rhoRfull),
            }
        )
        panel_a_slices[(a, b)] = {
            "lin": sl_lin,
            "log": sl_log,
            "rho": sl_rho,
        }

    # ---- Panel B & C: Spectral Self-Correlation (Full Valid Overlap + Matched Common-u Box) ----
    print("[spectral-frame-correlations] Computing Panels B & C (spectral self-correlations)...")

    def compute_self_stats(st_lin: dict[str, np.ndarray], st_log: dict[str, np.ndarray]):
        res = {}
        for m in METRICS:
            vs0_lin = [pearson_fast(st_lin[m][0].ravel(), st_lin[m][k].ravel()) for k in range(1, nL)]
            vs0_log = [pearson_fast(st_log[m][0].ravel(), st_log[m][k].ravel()) for k in range(1, nL)]
            vs0_rho = [spearman_exact(st_log[m][0].ravel(), st_log[m][k].ravel()) for k in range(1, nL)]

            ap_lin, ap_log, ap_rho = [], [], []
            flat_lin = [st_lin[m][k].ravel() for k in range(nL)]
            flat_log = [st_log[m][k].ravel() for k in range(nL)]
            masks = [np.isfinite(flat_log[k]) for k in range(nL)]
            same_mask = all(np.array_equal(masks[0], masks[k]) for k in range(1, nL))
            if same_mask:
                m0 = masks[0]
                ranks = [rankdata(flat_log[k][m0], method="average") for k in range(nL)]
                for i in range(nL):
                    for j in range(i + 1, nL):
                        ap_lin.append(pearson_fast(flat_lin[i][m0], flat_lin[j][m0]))
                        ap_log.append(pearson_fast(flat_log[i][m0], flat_log[j][m0]))
                        ap_rho.append(pearson_fast(ranks[i], ranks[j]))
            else:
                for i in range(nL):
                    for j in range(i + 1, nL):
                        m_ij = masks[i] & masks[j]
                        if np.sum(m_ij) < 10:
                            continue
                        ap_lin.append(pearson_fast(flat_lin[i][m_ij], flat_lin[j][m_ij]))
                        ap_log.append(pearson_fast(flat_log[i][m_ij], flat_log[j][m_ij]))
                        ap_rho.append(spearman_exact(flat_log[i][m_ij], flat_log[j][m_ij]))

            res[m] = {
                "vs0_mean": (float(np.mean(vs0_lin)), float(np.mean(vs0_log)), float(np.mean(vs0_rho))),
                "vs0_min": (float(np.min(vs0_lin)), float(np.min(vs0_log)), float(np.min(vs0_rho))),
                "vs0_4200": (float(vs0_lin[-1]), float(vs0_log[-1]), float(vs0_rho[-1])),
                "vs0_1000": (float(vs0_lin[9]), float(vs0_log[9]), float(vs0_rho[9])),
                "vs0_2900": (float(vs0_lin[28]), float(vs0_log[28]), float(vs0_rho[28])),
                "ap_mean": (float(np.mean(ap_lin)), float(np.mean(ap_log)), float(np.mean(ap_rho))),
                "r2_inv_lin": invariance_r2(st_lin[m]),
                "r2_inv_log": invariance_r2(st_log[m]),
            }
        return res

    self_L_full = compute_self_stats(stack_L_lin, stack_L_log)
    self_R_full = compute_self_stats(stack_R_lin, stack_R_log)
    self_CL = compute_self_stats(stack_CL_lin, stack_CL_log)
    self_CR = compute_self_stats(stack_CR_lin, stack_CR_log)

    # ---- Direct 3D FEM Cross-Check (db.Sim: N = 6,138 x 30 wavelengths) ----
    print(f"[spectral-frame-correlations] Computing direct 3D FEM cross-check from {mat_path} ...")
    mat = sio.loadmat(mat_path, struct_as_record=False, squeeze_me=True)
    sim = mat["db"].Sim
    sim_lin = {m: np.asarray(getattr(sim, m), dtype=np.float64) for m in METRICS}
    sim_log = {m: np.log10(np.maximum(sim_lin[m], 1e-12)) for m in METRICS}
    n_fem_geom, n_fem_wl = sim_lin["Abs"].shape

    fem_cross = {}
    for a, b, _ in PAIRS:
        fem_cross[(a, b)] = (
            pearson_fast(sim_lin[a].ravel(), sim_lin[b].ravel()),
            pearson_fast(sim_log[a].ravel(), sim_log[b].ravel()),
            spearman_exact(sim_log[a].ravel(), sim_log[b].ravel()),
        )
    fem_self = {}
    for m in METRICS:
        vs0_lin = [pearson_fast(sim_lin[m][:, 0], sim_lin[m][:, k]) for k in range(1, n_fem_wl)]
        vs0_log = [pearson_fast(sim_log[m][:, 0], sim_log[m][:, k]) for k in range(1, n_fem_wl)]
        vs0_rho = [spearman_exact(sim_log[m][:, 0], sim_log[m][:, k]) for k in range(1, n_fem_wl)]
        ap_lin, ap_log, ap_rho = [], [], []
        for i in range(n_fem_wl):
            for j in range(i + 1, n_fem_wl):
                ap_lin.append(pearson_fast(sim_lin[m][:, i], sim_lin[m][:, j]))
                ap_log.append(pearson_fast(sim_log[m][:, i], sim_log[m][:, j]))
                ap_rho.append(spearman_exact(sim_log[m][:, i], sim_log[m][:, j]))
        fem_self[m] = {
            "vs0_mean": (float(np.mean(vs0_lin)), float(np.mean(vs0_log)), float(np.mean(vs0_rho))),
            "ap_mean": (float(np.mean(ap_lin)), float(np.mean(ap_log)), float(np.mean(ap_rho))),
        }

    # ---- Build Publication LaTeX Table Body ----
    def fmt(v: float, bold: bool = False) -> str:
        s = f"{v:.4f}"
        return rf"\textbf{{{s}}}" if bold else s

    tex_lines = [
        "% Auto-generated by Deliverables/Tables/spectral-frame-correlations/src/generate_spectral_frame_correlations.py",
        "% Spectrally resolved cross-metric and self-correlation analysis across Static Laser (P_tilde_L, phi) and Co-Moving Scattering (P_tilde_R, phi) frames.",
        r"\begingroup",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{3.8pt}",
        r"\renewcommand{\arraystretch}{1.08}",
        r"\rowcolors{3}{white}{astTableBand}",
        r"\begin{tabularx}{\textwidth}{l X ccc ccc}",
        r"  \toprule",
        r"  \rowcolor{astTableHead}",
        r"  \thdr{Metric / Pair} & \thdr{Class / Scope} & \multicolumn{3}{c}{\thdr{Static Laser Frame $(\tilde{P}_L, \phi)$}} & \multicolumn{3}{c}{\thdr{Co-Moving Scattering Frame $(\tilde{P}_R, \phi)$}} \\",
        r"  \rowcolor{astTableHead}",
        r"  & & \thdr{$r$} & \thdr{$r_{\log}$} & \thdr{$\rho_S$} & \thdr{$r$} & \thdr{$r_{\log}$} & \thdr{$\rho_S$} \\",
        r"  \midrule",
        r"  \rowcolor{astTableSubhead}",
        r"  \multicolumn{8}{l}{\bfseries\sffamily Panel A: Cross-Metric Spectral Correlations at Matched $(\tilde{P}_{L,R}, \phi, \lambda_R)$ (Pooled 3D Volume, 43 Slices)} \\",
    ]

    for row in panel_a:
        a, b, role = row["a"], row["b"], row["role"]
        is_intra = "Intra-family" in role
        l_lin, l_log, l_rho = row["L"]
        r_lin, r_log, r_rho = row["R"]
        pair_lbl = f"{METRIC_SHORT_TEX[a]} vs.\\ {METRIC_SHORT_TEX[b]}"
        tex_lines.append(
            f"  {pair_lbl} & {role} & "
            f"{fmt(l_lin, is_intra and l_lin >= 0.9)} & {fmt(l_log, is_intra)} & {fmt(l_rho, is_intra)} & "
            f"{fmt(r_lin, is_intra and r_lin >= 0.9)} & {fmt(r_log, is_intra)} & {fmt(r_rho, is_intra)} \\\\"
        )

    tex_lines += [
        r"  \midrule",
        r"  \rowcolor{astTableSubhead}",
        r"  \multicolumn{8}{l}{\bfseries\sffamily Panel B: Spectral Self-Correlation vs.\ Laser Line $\lambda_L$ (Mean Across $\Delta\widetilde{\nu} = 100\text{--}4200\,\text{cm}^{-1}$)} \\",
    ]
    for m in METRICS:
        l_lin, l_log, l_rho = self_L_full[m]["vs0_mean"]
        r_lin, r_log, r_rho = self_R_full[m]["vs0_mean"]
        win_L = l_log > r_log
        tex_lines.append(
            f"  {METRIC_TEX[m]} & {METRIC_ROLE[m]} & "
            f"{fmt(l_lin, win_L)} & {fmt(l_log, win_L)} & {fmt(l_rho, win_L)} & "
            f"{fmt(r_lin, not win_L)} & {fmt(r_log, not win_L)} & {fmt(r_rho, not win_L)} \\\\"
        )

    tex_lines += [
        r"  \midrule",
        r"  \rowcolor{astTableSubhead}",
        r"  \multicolumn{8}{l}{\bfseries\sffamily Panel C: Overall Spectral Self-Correlation (Mean Across All $\binom{43}{2} = 903$ Wavelength Pairs $(\lambda_i, \lambda_j)$)} \\",
    ]
    for m in METRICS:
        l_lin, l_log, l_rho = self_L_full[m]["ap_mean"]
        r_lin, r_log, r_rho = self_R_full[m]["ap_mean"]
        win_L = l_log > r_log
        tex_lines.append(
            f"  {METRIC_TEX[m]} & {METRIC_ROLE[m]} & "
            f"{fmt(l_lin, win_L)} & {fmt(l_log, win_L)} & {fmt(l_rho, win_L)} & "
            f"{fmt(r_lin, not win_L)} & {fmt(r_log, not win_L)} & {fmt(r_rho, not win_L)} \\\\"
        )

    tex_lines += [
        r"  \midrule",
        r"  \rowcolor{astTableSubhead}",
        rf"  \multicolumn{{8}}{{l}}{{\bfseries\sffamily Panel D: Matched-Domain Sensitivity Control (Common Overlap $\tilde{{P}} = {u_ov_min:.3f}\text{{--}}{u_ov_max:.3f}$, All-Pairs Mean \& $R^2_{{\text{{inv}}}}$)}} \\",
    ]
    for m in METRICS:
        l_lin, l_log, l_rho = self_CL[m]["ap_mean"]
        r_lin, r_log, r_rho = self_CR[m]["ap_mean"]
        win_L = l_log > r_log
        r2L = self_CL[m]["r2_inv_log"]
        r2R = self_CR[m]["r2_inv_log"]
        scope_txt = rf"$R^2_{{\text{{inv}},\log}} = {r2L:.3f}$ vs.\ ${r2R:.3f}$"
        tex_lines.append(
            f"  {METRIC_TEX[m]} & {scope_txt} & "
            f"{fmt(l_lin, win_L)} & {fmt(l_log, win_L)} & {fmt(l_rho, win_L)} & "
            f"{fmt(r_lin, not win_L)} & {fmt(r_log, not win_L)} & {fmt(r_rho, not win_L)} \\\\"
        )

    tex_lines += [
        r"  \bottomrule",
        r"\end{tabularx}",
        r"\endgroup",
    ]

    tex_out = out_dir / "spectral-frame-correlations.tex"
    tex_out.write_text("\n".join(tex_lines) + "\n", encoding="utf-8")
    print(f"[spectral-frame-correlations] Wrote {tex_out}")

    # ---- Build Twin Markdown Report ----
    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    md_lines = [
        "---",
        'okf_version: "0.2"',
        "type: DataTwinTable",
        "status: verified",
        "source_database:",
        "  - Database/database_Pred_spectral.h5",
        "  - Database/database.mat",
        "linked_tables:",
        "  - Deliverables/Tables/spectral-frame-correlations/out/spectral-frame-correlations.tex",
        "---",
        "",
        "# Twin Data Reference: Spectrally Resolved Cross-Metric & Self-Correlation Analysis Across Static Laser and Co-Moving Scattering Frames",
        "",
        f"> **Provenance**: Generated automatically by `generate_spectral_frame_correlations.py` at `{now_str}`.",
        f"> **Grid Specification**: `nL = {nL}` spectral slices ($\\Delta\\widetilde{{\\nu}} \\in \\{{0\\}} \\cup [100, 4200]\\text{{ cm}}^{{-1}}$, step $100\\text{{ cm}}^{{-1}}$, $\\lambda_R \\in [785.00, 1171.12]\\text{{ nm}}$). Static Laser Frame $\\mathcal{{F}}_L$ full domain: `{n_pts_L}` points/slice ($\\tilde{{P}}_L \\in [{uU[0]:.2f}, {uU[-1]:.2f}]$, packing factor $\\phi \\in [{phiU[0]:.2f}, {phiU[-1]:.2f}]$; underlying $800 \\times 500 = 400{{,}}000$-point spectral cube). Matched common overlap $\\Omega_{{\\text{{ov}}}}$: `{n_pts_C}` points/slice ($\\tilde{{P}} \\in [{u_ov_min:.3f}, {u_ov_max:.3f}]$). Co-moving $\\mathrm{{Abs}}$ median cross-wavelength scatter $\\mathrm{{SD}}_\\lambda = {med_sd_abs_R:.2f}\\%$ pts. Direct 3D FEM cross-check (`db.Sim`): `{n_fem_geom}` geometries $\\times$ `{n_fem_wl}` wavelengths.",
        "",
        "## Panel A: Cross-Metric Spectral Correlations (Pooled 3D Volume)",
        "",
        "| Pair | Class | Static Laser Frame $r$ | Static Laser Frame $r_{\\log}$ | Static Laser Frame $\\rho_S$ | Co-Moving Scattering (common) $r$ | Co-Moving Scattering (common) $r_{\\log}$ | Co-Moving Scattering (common) $\\rho_S$ | Co-Moving Scattering (full union) $r_{\\log}$ | FEM `db.Sim` $r_{\\log}$ / $\\rho_S$ |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in panel_a:
        a, b, role = row["a"], row["b"], row["role"]
        ll, lg, ls = row["L"]
        rl, rg, rs = row["R"]
        _, rfg, _ = row["R_full"]
        _, fg, fs = fem_cross[(a, b)]
        md_lines.append(
            f"| `{a}` vs `{b}` | {role} | {ll:.4f} | {lg:.4f} | {ls:.4f} | {rl:.4f} | {rg:.4f} | {rs:.4f} | {rfg:.4f} | {fg:.4f} / {fs:.4f} |"
        )

    md_lines += [
        "",
        "## Slice-Wise Cross-Metric Correlations (Static Laser Frame, Selected Raman Shifts)",
        "",
        "| Pair | Metric | $0\\text{ cm}^{-1}$ | $1000\\text{ cm}^{-1}$ | $2900\\text{ cm}^{-1}$ | $4200\\text{ cm}^{-1}$ | Mean [Min, Max] |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for a, b, _ in PAIRS:
        sd = panel_a_slices[(a, b)]
        for key, lbl in [("lin", "$r$"), ("log", "$r_{\\log}$"), ("rho", "$\\rho_S$")]:
            arr = sd[key]
            md_lines.append(
                f"| `{a}` vs `{b}` | {lbl} | {arr[0]:.4f} | {arr[10]:.4f} | {arr[29]:.4f} | {arr[-1]:.4f} | {np.mean(arr):.4f} [{np.min(arr):.4f}, {np.max(arr):.4f}] |"
            )

    md_lines += [
        "",
        "## Panel B & C: Spectral Self-Correlation (Full Valid Overlap)",
        "",
        "| Metric | vs $\\lambda_L$ Static Laser ($r$ / $r_{\\log}$ / $\\rho_S$) | vs $\\lambda_L$ Co-Moving Scattering ($r$ / $r_{\\log}$ / $\\rho_S$) | All-Pairs Static Laser ($r$ / $r_{\\log}$ / $\\rho_S$) | All-Pairs Co-Moving Scattering ($r$ / $r_{\\log}$ / $\\rho_S$) | $R^2_{\\text{inv},\\log}$ ($\\mathcal{F}_L$ / $\\mathcal{F}_R$) | At $4200\\text{ cm}^{-1}$ $r_{\\log}$ ($\\mathcal{F}_L$ / $\\mathcal{F}_R$) | FEM `db.Sim` vs $\\lambda_L$ / All-Pairs $r_{\\log}$ |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m in METRICS:
        bL = self_L_full[m]["vs0_mean"]
        bR = self_R_full[m]["vs0_mean"]
        cL = self_L_full[m]["ap_mean"]
        cR = self_R_full[m]["ap_mean"]
        r2L = self_L_full[m]["r2_inv_log"]
        r2R = self_R_full[m]["r2_inv_log"]
        eL = self_L_full[m]["vs0_4200"][1]
        eR = self_R_full[m]["vs0_4200"][1]
        f0 = fem_self[m]["vs0_mean"][1]
        fa = fem_self[m]["ap_mean"][1]
        md_lines.append(
            f"| `{m}` | {bL[0]:.4f} / {bL[1]:.4f} / {bL[2]:.4f} | {bR[0]:.4f} / {bR[1]:.4f} / {bR[2]:.4f} | "
            f"{cL[0]:.4f} / {cL[1]:.4f} / {cL[2]:.4f} | {cR[0]:.4f} / {cR[1]:.4f} / {cR[2]:.4f} | "
            f"{r2L:.4f} / {r2R:.4f} | {eL:.4f} / {eR:.4f} | {f0:.4f} / {fa:.4f} |"
        )

    md_lines += [
        "",
        f"## Panel D: Matched-Domain Sensitivity Control ($\\tilde{{P}} \\in [{u_ov_min:.3f}, {u_ov_max:.3f}]$)",
        "",
        "| Metric | vs $\\lambda_L$ Static Laser ($r$ / $r_{\\log}$ / $\\rho_S$) | vs $\\lambda_L$ Co-Moving Scattering ($r$ / $r_{\\log}$ / $\\rho_S$) | All-Pairs Static Laser ($r$ / $r_{\\log}$ / $\\rho_S$) | All-Pairs Co-Moving Scattering ($r$ / $r_{\\log}$ / $\\rho_S$) | $R^2_{\\text{inv},\\log}$ ($\\mathcal{F}_L$ / $\\mathcal{F}_R$) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m in METRICS:
        bL = self_CL[m]["vs0_mean"]
        bR = self_CR[m]["vs0_mean"]
        cL = self_CL[m]["ap_mean"]
        cR = self_CR[m]["ap_mean"]
        r2L = self_CL[m]["r2_inv_log"]
        r2R = self_CR[m]["r2_inv_log"]
        md_lines.append(
            f"| `{m}` | {bL[0]:.4f} / {bL[1]:.4f} / {bL[2]:.4f} | {bR[0]:.4f} / {bR[1]:.4f} / {bR[2]:.4f} | "
            f"{cL[0]:.4f} / {cL[1]:.4f} / {cL[2]:.4f} | {cR[0]:.4f} / {cR[1]:.4f} / {cR[2]:.4f} | "
            f"{r2L:.4f} / {r2R:.4f} |"
        )

    md_out = out_dir / "spectral-frame-correlations.md"
    md_out.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[spectral-frame-correlations] Wrote {md_out}")


if __name__ == "__main__":
    main()
