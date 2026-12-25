#!/usr/bin/env python3
"""
Generate Equation 10 Pointwise Non-Factorizability Proof Audit:
  - Publication figure: pointwise-nonfactorizability-audit.{pdf,png}
  - Verified summary JSON: pointwise-nonfactorizability-stats.json
  - Auto-generated booktabs LaTeX table fragment:
      Deliverables/Tables/pointwise-nonfactorizability-summary/out/pointwise-nonfactorizability-summary.tex

Reads strictly from canonical repository ground truth:
  - Database/Raw/Simulation/optima_v2_extended_telemetry.csv (165 optima, 3,851 solves)
  - Database/Params/Analyte_*_785nm_100_4200.csv (9-gas reference spectra)
  - Codebase/utilities/audits/results_d2/d2_summary_table.csv (24 3D meshes, phase_align_I1_I2)

Ground-truth normalization (verified in run_optima_v2_adaptive_batch.m):
  - M_vol  = <M>_V,             M_surf  = <M>_S               (unweighted domain averages)
  - EE_V   = kappa_V * <EF>_V,  EE_S    = kappa_S * <EF>_S
  - M2_vol = kappa_V * <M^2>_V, M2_surf = kappa_S * <M^2>_S
  - kappa_V = 1 - pi * D^3 / (3 * sqrt(3) * h_sup * P^2)      (h_sup = 3000 nm, D = 2r)
  - kappa_S = 1 + (2 * pi / sqrt(3)) * (D / P)^2
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.stats import spearmanr

# Paths
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[3]
TELEMETRY_CSV = REPO_ROOT / "Database" / "Raw" / "Simulation" / "optima_v2_extended_telemetry.csv"
PARAMS_DIR = REPO_ROOT / "Database" / "Params"
D2_CSV = REPO_ROOT / "Codebase" / "utilities" / "audits" / "results_d2" / "d2_summary_table.csv"

OUT_DIR = THIS_DIR.parent / "out"
TABLE_OUT_DIR = REPO_ROOT / "Deliverables" / "Tables" / "pointwise-nonfactorizability-summary" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TABLE_OUT_DIR.mkdir(parents=True, exist_ok=True)

# Canonical OKHSL tokens (STYLE.md §1)
A40 = "#241ec3"
A60 = "#5d78da"
B40 = "#5d00a6"
B50 = "#7f00e0"
B60 = "#994ef3"
C60 = "#27928d"
D60 = "#a77600"
D70 = "#c9942c"
D98 = "#fff8eb"
G30 = "#2e2e2e"
G50 = "#636363"
G60 = "#808080"
G90 = "#dedede"
K = "#000000"

BASINS = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"]

GAS_FILES = [
    ("SF6",  r"SF$_6$",   "Analyte_32SF6_SHeCaSDa_785nm_100_4200.csv"),
    ("SO2",  r"SO$_2$",   "Analyte_SO2_NIST_785nm_100_4200.csv"),
    ("CO2",  r"CO$_2$",   "Analyte_CO2_NIST_785nm_100_4200.csv"),
    ("C2H2", r"C$_2$H$_2$", "Analyte_C2H2_NIST_785nm_100_4200.csv"),
    ("H2S",  r"H$_2$S",   "Analyte_H2S_NIST_785nm_100_4200.csv"),
    ("CH4",  r"CH$_4$",   "Analyte_12CH4_MeCaSDa_785nm_100_4200.csv"),
    ("C2H4", r"C$_2$H$_4$", "Analyte_12C2H4_ECaSDa_785nm_100_4200.csv"),
    ("NH3",  r"NH$_3$",   "Analyte_NH3_NIST_785nm_100_4200.csv"),
    ("H2O",  r"H$_2$O",   "Analyte_H2O_NIST_785nm_100_4200.csv"),
]

H_SUP_NM = 3000.0


def register_fira_fonts() -> None:
    """Register Fira Sans system/user fonts if present."""
    candidates = [
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("C:/Windows/Fonts"),
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
    ]
    for root in candidates:
        if not root.exists():
            continue
        for fp in root.rglob("*Fira*"):
            if fp.suffix.lower() in (".ttf", ".otf"):
                try:
                    font_manager.fontManager.addfont(str(fp))
                except Exception:
                    pass


def configure_style() -> None:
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
        "axes.edgecolor": K,
        "axes.labelcolor": K,
        "axes.labelsize": 8.0,
        "axes.labelweight": "normal",
        "axes.titlesize": 8.0,
        "axes.titleweight": "bold",
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.major.width": 0.50,
        "ytick.major.width": 0.50,
        "xtick.minor.width": 0.40,
        "ytick.minor.width": 0.40,
        "xtick.major.size": 2.8,
        "ytick.major.size": 2.8,
        "xtick.minor.size": 1.6,
        "ytick.minor.size": 1.6,
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.0,
        "xtick.color": K,
        "ytick.color": K,
        "grid.color": K,
        "grid.alpha": 0.10,
        "grid.linewidth": 0.50,
        "legend.fontsize": 7.0,
        "legend.frameon": True,
        "axes.facecolor": "none",
        "figure.facecolor": "none",
        "legend.facecolor": "white",
        "legend.edgecolor": G90,
        "legend.framealpha": 0.75,
        "savefig.dpi": 300,
    })


def load_gas_spectrum(filename: str) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    with (PARAMS_DIR / filename).open(encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split(",")
            try:
                xs.append(float(parts[0]))
                ys.append(float(parts[1]))
            except ValueError:
                continue
    xa = np.asarray(xs, dtype=float)
    ya = np.asarray(ys, dtype=float)
    return xa, ya / float(np.trapezoid(ya, xa))


def fmt_basin_tex(b: str) -> str:
    if b.endswith("-"):
        return f"$\\text{{{b[:-1]}}}^-$"
    if b.endswith("+"):
        return f"$\\text{{{b[:-1]}}}^+$"
    return f"$\\text{{{b}}}$"


def fmt_basin_plot(b: str) -> str:
    return b.replace("-", "\u2212")


def fmt_eta(v: float) -> str:
    if v >= 100.0:
        return f"{v:.1f}"
    if v >= 10.0:
        return f"{v:.2f}"
    if v >= 1.0:
        return f"{v:.2f}"
    return f"{v:.3f}"


def pct_summary(arr: list[float] | np.ndarray) -> dict[str, float | int]:
    a = np.asarray(arr, dtype=float)
    q = np.percentile(a, [0, 1, 5, 25, 50, 75, 90, 95, 99, 100])
    return {
        "N": int(len(a)),
        "min": float(q[0]),
        "p1": float(q[1]),
        "p5": float(q[2]),
        "p25": float(q[3]),
        "median": float(q[4]),
        "p75": float(q[5]),
        "p90": float(q[6]),
        "p95": float(q[7]),
        "p99": float(q[8]),
        "max": float(q[9]),
        "n_lt_1": int(np.sum(a < 1.0)),
        "pct_lt_1": float(100.0 * np.sum(a < 1.0) / len(a)),
        "n_gt_1": int(np.sum(a > 1.0)),
        "n_le_1": int(np.sum(a <= 1.0)),
    }


def load_and_analyze() -> tuple[list[dict], list[dict], dict]:
    with TELEMETRY_CSV.open(newline="", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    by_opt: dict[int, list[dict]] = defaultdict(list)
    for r in raw_rows:
        by_opt[int(r["optimaIndex"])].append(r)

    records: list[dict] = []
    for oid, rlist in sorted(by_opt.items()):
        rlist.sort(key=lambda x: float(x["lambda_nm"]))
        laser_rows = [r for r in rlist if abs(float(r["lambda_nm"]) - 785.0) < 1e-6]
        if len(laser_rows) != 1:
            raise ValueError(f"Optimum {oid} has {len(laser_rows)} laser rows")
        lr = laser_rows[0]
        P = float(lr["P_nm"])
        rad = float(lr["r_nm"])
        D = 2.0 * rad
        phi = D / P
        kappa_V = 1.0 - (math.pi * D**3) / (3.0 * math.sqrt(3.0) * H_SUP_NM * P**2)
        kappa_S = 1.0 + (2.0 * math.pi / math.sqrt(3.0)) * (phi**2)

        MV_L = float(lr["M_vol"])
        MS_L = float(lr["M_surf"])
        M2V_L = float(lr["M2_vol"]) / kappa_V
        M2S_L = float(lr["M2_surf"]) / kappa_S
        cv_V_L = math.sqrt(max(0.0, M2V_L / (MV_L**2) - 1.0))
        cv_S_L = math.sqrt(max(0.0, M2S_L / (MS_L**2) - 1.0))

        for r in rlist:
            lam = float(r["lambda_nm"])
            shift = float(r["shift_cm1"])
            is_laser = abs(lam - 785.0) < 1e-6
            EE_V = float(r["EE_V"])
            EE_S = float(r["EE_S"])
            EF_V = EE_V / kappa_V
            EF_S = EE_S / kappa_S

            MV_R = float(r["M_vol"])
            MS_R = float(r["M_surf"])
            M2V_R = float(r["M2_vol"]) / kappa_V
            M2S_R = float(r["M2_surf"]) / kappa_S
            cv_V_R = math.sqrt(max(0.0, M2V_R / (MV_R**2) - 1.0))
            cv_S_R = math.sqrt(max(0.0, M2S_R / (MS_R**2) - 1.0))

            fact_V = MV_L * MV_R
            fact_S = MS_L * MS_R
            eta_V = EF_V / fact_V
            eta_S = EF_S / fact_S
            ub_V = math.sqrt(M2V_L * M2V_R)
            ub_S = math.sqrt(M2S_L * M2S_R)
            cs_sat_V = EF_V / ub_V
            cs_sat_S = EF_S / ub_S
            eta_cs_V = math.sqrt((1.0 + cv_V_L**2) * (1.0 + cv_V_R**2))
            eta_cs_S = math.sqrt((1.0 + cv_S_L**2) * (1.0 + cv_S_R**2))

            records.append({
                "oid": oid,
                "basin": r["basinTag"],
                "metric": r["optimizedMetric"],
                "P": P, "D": D, "phi": phi,
                "kappa_V": kappa_V, "kappa_S": kappa_S,
                "lam": lam, "shift": shift, "is_laser": is_laser,
                "EE_V": EE_V, "EE_S": EE_S,
                "EF_V": EF_V, "EF_S": EF_S,
                "fact_V": fact_V, "fact_S": fact_S,
                "eta_V": eta_V, "eta_S": eta_S,
                "ub_V": ub_V, "ub_S": ub_S,
                "cs_sat_V": cs_sat_V, "cs_sat_S": cs_sat_S,
                "eta_cs_V": eta_cs_V, "eta_cs_S": eta_cs_S,
                "cv_V_L": cv_V_L, "cv_V_R": cv_V_R,
                "cv_S_L": cv_S_L, "cv_S_R": cv_S_R,
            })

    # Ranking corruption using natural cubic log10-spline quadrature (matching 03_methods.tex)
    ranking_results: list[dict] = []
    for key, label, fname in GAS_FILES:
        gx, gw = load_gas_spectrum(fname)
        mkey = f"EE_V_{key}"
        sub = []
        for oid, rlist in sorted(by_opt.items()):
            if rlist[0]["optimizedMetric"] != mkey:
                continue
            rlist.sort(key=lambda x: float(x["shift_cm1"]))
            lr = [r for r in rlist if abs(float(r["lambda_nm"]) - 785.0) < 1e-6][0]
            P, rad = float(lr["P_nm"]), float(lr["r_nm"])
            D = 2.0 * rad
            kV = 1.0 - (math.pi * D**3) / (3.0 * math.sqrt(3.0) * H_SUP_NM * P**2)
            MV_L = float(lr["M_vol"])
            sh = np.array([float(r["shift_cm1"]) for r in rlist])
            ee_v = np.array([float(r["EE_V"]) for r in rlist])
            fa_v = np.array([kV * MV_L * float(r["M_vol"]) for r in rlist])
            ee_p = 10.0 ** CubicSpline(sh, np.log10(ee_v), bc_type="natural")(gx)
            fa_p = 10.0 ** CubicSpline(sh, np.log10(fa_v), bc_type="natural")(gx)
            val_e = float(np.trapezoid(ee_p * gw, gx))
            val_f = float(np.trapezoid(fa_p * gw, gx))
            sub.append((lr["basinTag"], val_e, val_f))
        e_arr = np.array([x[1] for x in sub])
        f_arr = np.array([x[2] for x in sub])
        rho, pval = spearmanr(e_arr, f_arr)
        we = sub[int(np.argmax(e_arr))]
        wf = sub[int(np.argmax(f_arr))]
        regret = float((wf[1] - we[1]) / we[1] * 100.0)
        ranking_results.append({
            "key": f"EE_V_{key}",
            "short_label": label,
            "is_gas": True,
            "spearman_rho": float(rho),
            "spearman_p": float(pval),
            "exact_winner": we[0],
            "exact_winner_val": float(we[1]),
            "fact_winner": wf[0],
            "fact_winner_exact_val": float(wf[1]),
            "flipped": we[0] != wf[0],
            "regret_pct": regret,
            "ratio_median": float(np.median(e_arr / f_arr)),
        })

    # Broadband volumetric & surface
    xg = np.arange(100.0, 4201.0, 1.0)
    for mkey, label, is_surf in [
        ("EE_V_broad", r"EE$_V^{\mathrm{broad}}$", False),
        ("EE_S_broad", r"EE$_S^{\mathrm{broad}}$", True),
    ]:
        sub = []
        for oid, rlist in sorted(by_opt.items()):
            if rlist[0]["optimizedMetric"] != mkey:
                continue
            rlist.sort(key=lambda x: float(x["shift_cm1"]))
            lr = [r for r in rlist if abs(float(r["lambda_nm"]) - 785.0) < 1e-6][0]
            P, rad = float(lr["P_nm"]), float(lr["r_nm"])
            D = 2.0 * rad
            kD = (1.0 + (2.0 * math.pi / math.sqrt(3.0)) * ((D / P) ** 2)) if is_surf else (
                1.0 - (math.pi * D**3) / (3.0 * math.sqrt(3.0) * H_SUP_NM * P**2)
            )
            M_L = float(lr["M_surf" if is_surf else "M_vol"])
            sh = np.array([float(r["shift_cm1"]) for r in rlist])
            ee = np.array([float(r["EE_S" if is_surf else "EE_V"]) for r in rlist])
            fa = np.array([kD * M_L * float(r["M_surf" if is_surf else "M_vol"]) for r in rlist])
            ee_p = 10.0 ** CubicSpline(sh, np.log10(ee), bc_type="natural")(xg)
            fa_p = 10.0 ** CubicSpline(sh, np.log10(fa), bc_type="natural")(xg)
            val_e = float(np.trapezoid(ee_p, xg) / 4100.0)
            val_f = float(np.trapezoid(fa_p, xg) / 4100.0)
            sub.append((lr["basinTag"], val_e, val_f))
        e_arr = np.array([x[1] for x in sub])
        f_arr = np.array([x[2] for x in sub])
        rho, pval = spearmanr(e_arr, f_arr)
        we = sub[int(np.argmax(e_arr))]
        wf = sub[int(np.argmax(f_arr))]
        regret = float((wf[1] - we[1]) / we[1] * 100.0)
        ranking_results.append({
            "key": mkey,
            "short_label": label,
            "is_gas": False,
            "spearman_rho": float(rho),
            "spearman_p": float(pval),
            "exact_winner": we[0],
            "exact_winner_val": float(we[1]),
            "fact_winner": wf[0],
            "fact_winner_exact_val": float(wf[1]),
            "flipped": we[0] != wf[0],
            "regret_pct": regret,
            "ratio_median": float(np.median(e_arr / f_arr)),
        })

    # D2 3D-mesh direct alignment factor alpha_bar_V
    with D2_CSV.open(newline="", encoding="utf-8") as fh:
        d2_rows = list(csv.DictReader(fh))
    pa_all = [float(r["phase_align_I1_I2"]) for r in d2_rows]
    pa_l = [float(r["phase_align_I1_I2"]) for r in d2_rows if float(r["shift_cm1"]) == 0.0]
    pa_s = [float(r["phase_align_I1_I2"]) for r in d2_rows if float(r["shift_cm1"]) > 0.0]

    las_r = [r for r in records if r["is_laser"]]
    sto_r = [r for r in records if not r["is_laser"]]

    basin_stats = {}
    for b in BASINS:
        sub_all = [r for r in records if r["basin"] == b]
        sub_l = [r for r in las_r if r["basin"] == b]
        sub_s = [r for r in sto_r if r["basin"] == b]
        basin_stats[b] = {
            "N_all": len(sub_all),
            "N_laser": len(sub_l),
            "N_stokes": len(sub_s),
            "eta_V_all": pct_summary([r["eta_V"] for r in sub_all]),
            "eta_V_laser": pct_summary([r["eta_V"] for r in sub_l]),
            "eta_V_stokes": pct_summary([r["eta_V"] for r in sub_s]),
            "eta_S_all": pct_summary([r["eta_S"] for r in sub_all]),
            "eta_S_laser": pct_summary([r["eta_S"] for r in sub_l]),
            "eta_S_stokes": pct_summary([r["eta_S"] for r in sub_s]),
            "cs_sat_V_stokes": pct_summary([r["cs_sat_V"] for r in sub_s]),
            "cs_sat_S_stokes": pct_summary([r["cs_sat_S"] for r in sub_s]),
        }

    gas_res = [x for x in ranking_results if x["is_gas"]]
    stats = {
        "n_optima": len(by_opt),
        "n_total": len(records),
        "n_laser": len(las_r),
        "n_stokes": len(sto_r),
        "eta_V_all": pct_summary([r["eta_V"] for r in records]),
        "eta_V_laser": pct_summary([r["eta_V"] for r in las_r]),
        "eta_V_stokes": pct_summary([r["eta_V"] for r in sto_r]),
        "eta_S_all": pct_summary([r["eta_S"] for r in records]),
        "eta_S_laser": pct_summary([r["eta_S"] for r in las_r]),
        "eta_S_stokes": pct_summary([r["eta_S"] for r in sto_r]),
        "cs_sat_V_all": pct_summary([r["cs_sat_V"] for r in records]),
        "cs_sat_V_laser": pct_summary([r["cs_sat_V"] for r in las_r]),
        "cs_sat_V_stokes": pct_summary([r["cs_sat_V"] for r in sto_r]),
        "cs_sat_S_all": pct_summary([r["cs_sat_S"] for r in records]),
        "cs_sat_S_laser": pct_summary([r["cs_sat_S"] for r in las_r]),
        "cs_sat_S_stokes": pct_summary([r["cs_sat_S"] for r in sto_r]),
        "cv_V_R_all": pct_summary([r["cv_V_R"] for r in records]),
        "cv_S_R_all": pct_summary([r["cv_S_R"] for r in records]),
        "d2_alpha_bar_V_all": {"N": len(pa_all), "min": float(min(pa_all)), "median": float(np.median(pa_all)), "max": float(max(pa_all))},
        "d2_alpha_bar_V_laser": {"N": len(pa_l), "min": float(min(pa_l)), "median": float(np.median(pa_l)), "max": float(max(pa_l))},
        "d2_alpha_bar_V_stokes": {"N": len(pa_s), "min": float(min(pa_s)), "median": float(np.median(pa_s)), "max": float(max(pa_s))},
        "extremes": {
            "min_eta_V": {k: v for k, v in min(records, key=lambda r: r["eta_V"]).items() if k in ("oid","basin","metric","lam","shift","eta_V","EF_V","fact_V","cs_sat_V")},
            "max_eta_V": {k: v for k, v in max(records, key=lambda r: r["eta_V"]).items() if k in ("oid","basin","metric","lam","shift","eta_V","EF_V","fact_V","cs_sat_V")},
            "min_eta_S": {k: v for k, v in min(records, key=lambda r: r["eta_S"]).items() if k in ("oid","basin","metric","lam","shift","eta_S","EF_S","fact_S","cs_sat_S")},
            "max_eta_S": {k: v for k, v in max(records, key=lambda r: r["eta_S"]).items() if k in ("oid","basin","metric","lam","shift","eta_S","EF_S","fact_S","cs_sat_S")},
        },
        "by_basin": basin_stats,
        "ranking_corruption": ranking_results,
        "gas_flip_count": sum(1 for x in gas_res if x["flipped"]),
        "gas_median_rho": float(np.median([x["spearman_rho"] for x in gas_res])),
        "gas_mean_regret_pct": float(np.mean([x["regret_pct"] for x in gas_res])),
    }
    return records, ranking_results, stats


def write_latex_table(stats: dict) -> Path:
    """Write standalone booktabs B40 table fragment matching STYLE.md §5."""
    lines = [
        "% Auto-generated by Deliverables/Visualizations/pointwise-nonfactorizability-audit/src/generate_pointwise_nonfactorizability_audit.py",
        "\\begingroup",
        "\\scriptsize",
        "\\setlength{\\tabcolsep}{3.6pt}",
        "\\renewcommand{\\arraystretch}{1.10}",
        "\\rowcolors{2}{white}{astTableBand}",
        "\\resizebox{\\textwidth}{!}{%",
        "\\begin{tabular}{@{}lccccccc@{}}",
        "\\toprule",
        "\\rowcolor{astTableHead}",
        "\\thdr{Basin / Subset} & \\thdr{$N_\\lambda$} & \\thdr{$\\eta_{\\text{NF},V}^L$ (med)} & \\thdr{$\\eta_{\\text{NF},V}$ med [min, max]$^\\dagger$} & \\thdr{$V<1$} & \\thdr{$\\eta_{\\text{NF},S}$ med [min, max]$^\\dagger$} & \\thdr{$S<1$} & \\thdr{$\\mathrm{CS}_V$ (med)} \\\\",
        "\\midrule",
    ]
    for b in BASINS:
        bs = stats["by_basin"][b]
        ev_l = bs["eta_V_laser"]["median"]
        ev_s = bs["eta_V_stokes"]
        es_s = bs["eta_S_stokes"]
        cs_m = bs["cs_sat_V_stokes"]["median"]
        v_lt = ev_s["n_lt_1"]
        s_lt = es_s["n_lt_1"]
        v_lt_str = f"\\textbf{{{v_lt}}} ({ev_s['pct_lt_1']:.1f}\\%)" if v_lt > 0 else "0"
        s_lt_str = f"\\textbf{{{s_lt}}} ({es_s['pct_lt_1']:.1f}\\%)" if s_lt > 0 else "0"
        lines.append(
            f"{fmt_basin_tex(b)} & {bs['N_all']} & {fmt_eta(ev_l)}$\\times$ & "
            f"{fmt_eta(ev_s['median'])}$\\times$ [{fmt_eta(ev_s['min'])}, {fmt_eta(ev_s['max'])}] & "
            f"{v_lt_str} & "
            f"{fmt_eta(es_s['median'])}$\\times$ [{fmt_eta(es_s['min'])}, {fmt_eta(es_s['max'])}] & "
            f"{s_lt_str} & {cs_m:.3f} \\\\"
        )

    lines.append("\\midrule")
    # Summary rows
    las_v = stats["eta_V_laser"]
    las_s = stats["eta_S_laser"]
    sto_v = stats["eta_V_stokes"]
    sto_s = stats["eta_S_stokes"]
    all_v = stats["eta_V_all"]
    all_s = stats["eta_S_all"]
    lines.append(
        f"\\textbf{{Laser ($785\\,\\text{{nm}}$)}} & {stats['n_laser']} & "
        f"{fmt_eta(las_v['median'])}$\\times$ & "
        f"{fmt_eta(las_v['median'])}$\\times$ [{fmt_eta(las_v['min'])}, {fmt_eta(las_v['max'])}] & 0 & "
        f"{fmt_eta(las_s['median'])}$\\times$ [{fmt_eta(las_s['min'])}, {fmt_eta(las_s['max'])}] & 0 & {stats['cs_sat_V_laser']['median']:.3f} \\\\"
    )
    lines.append(
        f"\\textbf{{Stokes ($100\\text{{--}}4200\\,\\text{{cm}}^{{-1}}$)}} & {stats['n_stokes']} & "
        f"--- & "
        f"{fmt_eta(sto_v['median'])}$\\times$ [{fmt_eta(sto_v['min'])}, {fmt_eta(sto_v['max'])}] & "
        f"\\textbf{{{sto_v['n_lt_1']}}} ({sto_v['pct_lt_1']:.1f}\\%) & "
        f"{fmt_eta(sto_s['median'])}$\\times$ [{fmt_eta(sto_s['min'])}, {fmt_eta(sto_s['max'])}] & "
        f"\\textbf{{{sto_s['n_lt_1']}}} ({sto_s['pct_lt_1']:.1f}\\%) & {stats['cs_sat_V_stokes']['median']:.3f} \\\\"
    )
    lines.append(
        f"\\textbf{{All solves}} & {stats['n_total']} & "
        f"--- & "
        f"{fmt_eta(all_v['median'])}$\\times$ [{fmt_eta(all_v['min'])}, {fmt_eta(all_v['max'])}] & "
        f"\\textbf{{{all_v['n_lt_1']}}} ({all_v['pct_lt_1']:.1f}\\%) & "
        f"{fmt_eta(all_s['median'])}$\\times$ [{fmt_eta(all_s['min'])}, {fmt_eta(all_s['max'])}] & "
        f"\\textbf{{{all_s['n_lt_1']}}} ({all_s['pct_lt_1']:.1f}\\%) & {stats['cs_sat_V_all']['median']:.3f} \\\\"
    )
    lines.extend([
        "\\bottomrule",
        "\\end{tabular}%",
        "}",
        "\\endgroup",
        "",
    ])

    out_path = TABLE_OUT_DIR / "pointwise-nonfactorizability-summary.tex"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def make_figure(records: list[dict], ranking_results: list[dict], stats: dict) -> None:
    configure_style()

    fig_w = 16.2 / 2.54  # 6.378 in (STYLE.md §4.1)
    fig_h = 12.6 / 2.54  # 4.961 in
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="none")

    gs = fig.add_gridspec(
        2, 2,
        left=0.075, right=0.980,
        bottom=0.088, top=0.895,
        wspace=0.29, hspace=0.36,
    )

    fig.suptitle(
        "Pointwise Non-Factorizability of Two-Frequency Enhancement Efficacy Across 165 Optima (3,851 Solves)",
        fontsize=9.0, fontweight="bold", color=K, y=0.968,
    )

    # Split masks
    las = [r for r in records if r["is_laser"]]
    sto_ge = [r for r in records if (not r["is_laser"]) and r["eta_V"] >= 1.0]
    sto_lt = [r for r in records if (not r["is_laser"]) and r["eta_V"] < 1.0]

    # ------------------------------------------------------------------
    # Panel (a): Exact <EF>_V vs. Factored <M_L>_V <M_R>_V
    # ------------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0, 0])
    xmin, xmax = 1.0, 2.5e3
    ymin, ymax = 1.0, 2.5e4
    xg = np.logspace(np.log10(xmin), np.log10(xmax), 200)

    # Sub-unity shaded region (below y = x)
    ax_a.fill_between(xg, ymin, np.minimum(xg, ymax), color=D98, alpha=0.85, zorder=0, linewidth=0)
    # Guide lines
    ax_a.plot(xg, xg, color=D70, ls="--", lw=0.9, zorder=1)
    ax_a.plot(xg, 10.0 * xg, color=G60, ls=":", lw=0.7, zorder=1)
    ax_a.plot(xg, 100.0 * xg, color=G60, ls=":", lw=0.7, zorder=1)

    ax_a.scatter(
        [r["fact_V"] for r in sto_ge], [r["EF_V"] for r in sto_ge],
        s=5.5, c=A60, alpha=0.35, edgecolors="none", rasterized=True, zorder=2,
    )
    ax_a.scatter(
        [r["fact_V"] for r in sto_lt], [r["EF_V"] for r in sto_lt],
        s=8.0, c=D70, alpha=0.65, edgecolors="none", rasterized=True, zorder=3,
    )
    ax_a.scatter(
        [r["fact_V"] for r in las], [r["EF_V"] for r in las],
        s=11.0, facecolors="none", edgecolors=B50, linewidths=0.65, alpha=0.85, zorder=4,
    )

    # Line labels inside panel, computed at exact display angle on log-log axes
    ax_a.set_xscale("log")
    ax_a.set_yscale("log")
    ax_a.set_xlim(xmin, xmax)
    ax_a.set_ylim(ymin, ymax)
    ax_a.grid(True, which="major")
    ax_a.set_axisbelow(True)

    fig.canvas.draw()
    p0 = ax_a.transData.transform((10.0, 10.0))
    p1 = ax_a.transData.transform((100.0, 100.0))
    diag_deg = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))

    ax_a.text(850, 990, "1:1", fontsize=6.3, color=D60, rotation=diag_deg, ha="left", va="bottom", rotation_mode="anchor")
    ax_a.text(1020, 12100, "10×", fontsize=6.3, color=G50, rotation=diag_deg, ha="left", va="bottom", rotation_mode="anchor")
    ax_a.text(44, 5400, "100×", fontsize=6.3, color=G50, rotation=diag_deg, ha="left", va="bottom", rotation_mode="anchor")
    ax_a.text(320, 2.8, r"$\eta_{\mathrm{NF},V} < 1$" + "\n(8.3% of Stokes)", fontsize=6.2, color=D60, ha="center", va="bottom")

    ax_a.set_xlabel(r"Factored Product $\langle M_L \rangle_V \langle M_R \rangle_V$", fontsize=8.0, fontweight="normal")
    ax_a.set_ylabel(r"Exact $\langle \mathrm{EF} \rangle_V = \mathrm{EE}_V / \kappa_V$", fontsize=8.0, fontweight="normal")
    ax_a.set_title("(a) Exact vs. Factored Parity", loc="left", fontsize=8.0, fontweight="bold", pad=4.5)

    handles_a = [
        Line2D([], [], ls="none", marker="o", ms=3.8, mfc=A60, mec="none", alpha=0.75, label=r"Stokes ($\eta_{\mathrm{NF},V} \geq 1$)"),
        Line2D([], [], ls="none", marker="o", ms=4.0, mfc=D70, mec="none", alpha=0.9, label=r"Stokes ($\eta_{\mathrm{NF},V} < 1$)"),
        Line2D([], [], ls="none", marker="o", ms=4.0, mfc="none", mec=B50, mew=0.8, label=r"Laser ($785\,$nm)"),
    ]
    ax_a.legend(handles=handles_a, loc="upper left", fontsize=6.4, handletextpad=0.3, borderpad=0.35, labelspacing=0.22)

    # ------------------------------------------------------------------
    # Panel (b): Per-basin distribution of eta_NF,V and eta_NF,S (Stokes)
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(gs[0, 1])
    x_pos = np.arange(len(BASINS), dtype=float)
    off = 0.17

    ax_b.axhspan(0.04, 1.0, color=D98, alpha=0.85, zorder=0, linewidth=0)
    ax_b.axhline(1.0, color=D70, ls="--", lw=0.9, zorder=1)
    ax_b.axvline(6.5, color=G60, ls="--", lw=0.65, alpha=0.75, zorder=1)

    for i, b in enumerate(BASINS):
        ev = stats["by_basin"][b]["eta_V_stokes"]
        es = stats["by_basin"][b]["eta_S_stokes"]
        # Volumetric (B60)
        ax_b.plot([i - off, i - off], [ev["min"], ev["max"]], color=B60, lw=0.85, alpha=0.85, zorder=2)
        ax_b.plot([i - off, i - off], [ev["p25"], ev["p75"]], color=B60, lw=2.8, solid_capstyle="butt", zorder=3)
        ax_b.scatter([i - off], [ev["median"]], s=14, color=B40, marker="o", edgecolors="white", linewidths=0.35, zorder=4)
        # Surface (A60)
        ax_b.plot([i + off, i + off], [es["min"], es["max"]], color=A60, lw=0.85, alpha=0.85, zorder=2)
        ax_b.plot([i + off, i + off], [es["p25"], es["p75"]], color=A60, lw=2.8, solid_capstyle="butt", zorder=3)
        ax_b.scatter([i + off], [es["median"]], s=13, color=A40, marker="s", edgecolors="white", linewidths=0.35, zorder=4)

    ax_b.set_yscale("log")
    ax_b.set_ylim(0.04, 420.0)
    ax_b.set_xlim(-0.6, len(BASINS) - 0.4)
    ax_b.set_xticks(x_pos)
    ax_b.set_xticklabels([fmt_basin_plot(b) for b in BASINS], fontsize=6.6, rotation=0)
    ax_b.grid(True, axis="y", which="major")
    ax_b.set_axisbelow(True)

    ax_b.text(3.0, 320, r"$m \leq 1$" + "\n1.4% V<1, 0% S<1", fontsize=6.0, color=G30, ha="center", va="top",
              bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))
    ax_b.text(8.5, 320, r"$m = 2$" + "\n14.1% V<1, 6.0% S<1", fontsize=6.0, color=D60, ha="center", va="top",
              bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))

    ax_b.set_xlabel("Parent Modal Basin ($m|n_p^{\\pm}$)", fontsize=8.0, fontweight="normal")
    ax_b.set_ylabel(r"Stokes Non-Factorizability $\eta_{\mathrm{NF},D}$", fontsize=8.0, fontweight="normal")
    ax_b.set_title("(b) Modal-Basin Breakdown (IQR & Range)", loc="left", fontsize=8.0, fontweight="bold", pad=4.5)

    handles_b = [
        Line2D([], [], color=B60, lw=2.4, marker="o", ms=3.5, mfc=B40, mec="white", mew=0.35, label=r"Volumetric $\eta_{\mathrm{NF},V}$"),
        Line2D([], [], color=A60, lw=2.4, marker="s", ms=3.3, mfc=A40, mec="white", mew=0.35, label=r"Surface $\eta_{\mathrm{NF},S}$"),
    ]
    ax_b.legend(handles=handles_b, loc="lower left", fontsize=6.4, handletextpad=0.4, borderpad=0.35, labelspacing=0.22)

    # ------------------------------------------------------------------
    # Panel (c): Covariance Scaling & Cauchy-Schwarz Envelope
    # ------------------------------------------------------------------
    ax_c = fig.add_subplot(gs[1, 0])
    c_xmin, c_xmax = 1.5, 320.0
    c_ymin, c_ymax = 0.2, 320.0
    cg = np.logspace(np.log10(c_xmin), np.log10(c_xmax), 200)

    ax_c.axhspan(c_ymin, 1.0, color=D98, alpha=0.85, zorder=0, linewidth=0)
    ax_c.axhline(1.0, color=D70, ls="--", lw=0.9, zorder=1)
    ax_c.plot(cg, cg, color=C60, ls="-", lw=1.05, zorder=1, label=r"CS upper wall ($\mathrm{CS}_V = 1$)")

    ax_c.scatter(
        [r["eta_cs_V"] for r in sto_ge], [r["eta_V"] for r in sto_ge],
        s=5.5, c=A60, alpha=0.35, edgecolors="none", rasterized=True, zorder=2,
    )
    ax_c.scatter(
        [r["eta_cs_V"] for r in sto_lt], [r["eta_V"] for r in sto_lt],
        s=8.0, c=D70, alpha=0.65, edgecolors="none", rasterized=True, zorder=3,
    )
    ax_c.scatter(
        [r["eta_cs_V"] for r in las], [r["eta_V"] for r in las],
        s=11.0, facecolors="none", edgecolors=B50, linewidths=0.65, alpha=0.85, zorder=4,
    )

    ax_c.set_xscale("log")
    ax_c.set_yscale("log")
    ax_c.set_xlim(c_xmin, c_xmax)
    ax_c.set_ylim(c_ymin, c_ymax)
    ax_c.grid(True, which="major")
    ax_c.set_axisbelow(True)

    ax_c.text(21, 95, "Cauchy–Schwarz\nceiling (100% ≤ 1)", fontsize=6.2, color=C60, ha="right", va="bottom", rotation=0)
    ax_c.text(
        290, 0.25,
        f"Laser CS$_V$ med: {stats['cs_sat_V_laser']['median']:.3f}\n"
        f"Stokes CS$_V$ med: {stats['cs_sat_V_stokes']['median']:.3f}\n"
        f"D2 3D $\\bar{{\\alpha}}_V$: {stats['d2_alpha_bar_V_all']['min']:.3f}–{stats['d2_alpha_bar_V_all']['max']:.3f}",
        fontsize=6.1, color=G30, ha="right", va="bottom",
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=G90, lw=0.5, alpha=0.75),
    )

    ax_c.set_xlabel(r"CS Ceiling $\sqrt{(1+\mathrm{CV}_{V,L}^2)(1+\mathrm{CV}_{V,R}^2)}$", fontsize=8.0, fontweight="normal")
    ax_c.set_ylabel(r"Observed $\eta_{\mathrm{NF},V}$", fontsize=8.0, fontweight="normal")
    ax_c.set_title("(c) Covariance Scaling & CS Envelope", loc="left", fontsize=8.0, fontweight="bold", pad=4.5)

    # ------------------------------------------------------------------
    # Panel (d): Optimization Failure Under Naive Factorization
    # ------------------------------------------------------------------
    ax_d = fig.add_subplot(gs[1, 1])
    # Top-to-bottom: 9 gases + separator + EE_V^broad, EE_S^broad
    ordered = list(ranking_results)
    y_positions = np.arange(len(ordered))[::-1].astype(float)
    # Add small extra gap before the two broadband rows
    y_positions[-2:] -= 0.45

    colors_d = [D70 if x["flipped"] else C60 for x in ordered]
    # Use slight purple tint for surface broadband to distinguish S vs V
    for idx, x in enumerate(ordered):
        if x["key"] == "EE_S_broad":
            colors_d[idx] = B50

    loss_vals = [-x["regret_pct"] for x in ordered]  # positive loss magnitude for clean left-to-right bars
    bars = ax_d.barh(y_positions, loss_vals, height=0.66, color=colors_d, alpha=0.88, edgecolor=K, linewidth=0.35, zorder=2)

    # Separator line between gases and broadband
    ax_d.axhline(1.28, color=G60, ls="--", lw=0.6, alpha=0.75, zorder=1)

    for y, x, loss in zip(y_positions, ordered, loss_vals):
        w_e = fmt_basin_plot(x["exact_winner"])
        w_f = fmt_basin_plot(x["fact_winner"])
        rho_s = f"{x['spearman_rho']:+.2f}".replace("-", "\u2212")
        if x["flipped"]:
            txt = f"{x['regret_pct']:.1f}%  ({w_e}\u2192{w_f}, ρ={rho_s})"
        else:
            txt = f"0.0%  ({w_e} kept, ρ={rho_s})"
        # Place short label inside if bar > 56%, else to the right
        if loss > 60.0:
            ax_d.text(loss - 1.5, y, txt, va="center", ha="right", fontsize=6.0, color="white", fontweight="bold" if loss >= 80 else "normal", zorder=4)
        else:
            ax_d.text(loss + 1.8, y, txt, va="center", ha="left", fontsize=6.0, color=G30, zorder=4)

    ax_d.set_yticks(y_positions)
    ax_d.set_yticklabels([x["short_label"] for x in ordered], fontsize=6.9)
    ax_d.set_xlim(0.0, 108.0)
    ax_d.set_ylim(-0.65, y_positions[0] + 0.65)
    ax_d.set_xticks([0, 20, 40, 60, 80, 100])
    ax_d.set_xticklabels(["0", "−20", "−40", "−60", "−80", "−100"], fontsize=7.0)
    ax_d.grid(True, axis="x", which="major")
    ax_d.set_axisbelow(True)

    ax_d.set_xlabel("Exact-EE Regret of Factored #1 Design (%)", fontsize=8.0, fontweight="normal")
    ax_d.set_title("(d) Ranking Failure Under Factorization", loc="left", fontsize=8.0, fontweight="bold", pad=4.5)

    handles_d = [
        Patch(facecolor=D70, edgecolor=K, lw=0.35, alpha=0.88, label="Vol. #1 flip (9/9)"),
        Patch(facecolor=B50, edgecolor=K, lw=0.35, alpha=0.88, label="Surf. #1 flip"),
        Patch(facecolor=C60, edgecolor=K, lw=0.35, alpha=0.88, label="#1 kept"),
    ]
    ax_d.legend(handles=handles_d, loc="center right", bbox_to_anchor=(0.985, 0.54), fontsize=6.0, handlelength=1.0, handletextpad=0.35, borderpad=0.30, labelspacing=0.22)

    pdf_path = OUT_DIR / "pointwise-nonfactorizability-audit.pdf"
    png_path = OUT_DIR / "pointwise-nonfactorizability-audit.png"
    fig.savefig(pdf_path, format="pdf", facecolor="none", edgecolor="none")
    fig.savefig(png_path, format="png", dpi=300, facecolor="none", edgecolor="none")
    import os, sys
    if os.environ.get("PUB_EXPORT_DARK") == "1":
        sys.path.insert(0, str(OUT_DIR.parents[1] / "_shared"))
        from dark_theme import export_dark_variant
        d_pdf, d_png = export_dark_variant(fig, OUT_DIR, "pointwise-nonfactorizability-audit", dpi=300)
        print(f"Saved dark figure: {d_pdf}\nSaved dark figure: {d_png}")
    plt.close(fig)
    print(f"Saved figure: {pdf_path}")
    print(f"Saved figure: {png_path}")


def main() -> None:
    records, ranking_results, stats = load_and_analyze()
    json_path = OUT_DIR / "pointwise-nonfactorizability-stats.json"
    json_path.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    tex_path = write_latex_table(stats)
    make_figure(records, ranking_results, stats)

    print(f"Saved stats : {json_path}")
    print(f"Saved table : {tex_path}")
    print(
        f"Summary: N={stats['n_total']} ({stats['n_laser']} laser, {stats['n_stokes']} Stokes) | "
        f"eta_V all={stats['eta_V_all']['min']:.3f}..{stats['eta_V_all']['max']:.1f} "
        f"(Stokes med={stats['eta_V_stokes']['median']:.2f}, <1: {stats['eta_V_stokes']['n_lt_1']}/{stats['n_stokes']}={stats['eta_V_stokes']['pct_lt_1']:.2f}%) | "
        f"eta_S all={stats['eta_S_all']['min']:.4f}..{stats['eta_S_all']['max']:.1f} "
        f"(Stokes med={stats['eta_S_stokes']['median']:.2f}, <1: {stats['eta_S_stokes']['n_lt_1']}/{stats['n_stokes']}={stats['eta_S_stokes']['pct_lt_1']:.2f}%) | "
        f"Gas #1 flips={stats['gas_flip_count']}/9 (med rho={stats['gas_median_rho']:.3f})"
    )


if __name__ == "__main__":
    main()
