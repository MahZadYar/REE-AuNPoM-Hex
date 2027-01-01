#!/usr/bin/env python3
"""
Sync REE-AuNPoM-Hex showcase assets, figure/table scripts, catalog.json
(including unified 18-entry Studio taxonomy), and tables.json into
Deliverables/Release-Showcase/.

Strictly read-only with respect to workspace source files. Never mutates
Database/database.mat or Deliverables/Manuscript/src/.
"""

from __future__ import annotations

import csv
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

from PIL import Image
import pymupdf

SCRIPT_DIR = Path(__file__).resolve().parent
SHOWCASE_ROOT = SCRIPT_DIR.parent
WP_ROOT = SHOWCASE_ROOT.parent.parent
DOCS_DIR = SHOWCASE_ROOT / "docs"
CODE_DIR = SHOWCASE_ROOT / "code"
MEDIA_DIR = WP_ROOT / "Deliverables" / "Manuscript" / "src" / "media"
VIS_ROOT = WP_ROOT / "Deliverables" / "Visualizations"
TABLES_TEX_DIR = WP_ROOT / "Deliverables" / "Manuscript" / "src" / "tables"
RELEASE_DATA_DIR = WP_ROOT / "Deliverables" / "Release-Data" / "payload"

ACTIVE_VIS_PACKAGES = [
    "_shared",
    "adaptive-sampling-vs-surrogate",
    "adaptive-spectral-fem-audit",
    "analytes-spectra",
    "comsol-convergence-audit",
    "fabrication-tolerance-audit",
    "field-physics-audit",
    "gap-and-support-realism-audit",
    "ibc-film-and-au-dispersion-audit",
    "metric-landscape-slices",
    "metric-landscapes",
    "metric-landscapes-3d",
    "metric-metrology-distributions",
    "metric-ranking-matrix",
    "mirrorless-and-axial-confocal-audit",
    "nearfield-2d",
    "nearfield-3d",
    "npom-unit-cell",
    "oblique-finite-na-audit",
    "optima-spectra-summary",
    "pointwise-nonfactorizability-audit",
    "polarization-crosspol-anisotropic-audit",
    "sim-repeatability",
    "surrogate-architecture",
    "surrogate-training-and-performance",
    "toc-graphic",
]

ACTIVE_TABLE_PACKAGES = [
    "_shared",
    "basin-optima-summary",
    "fabrication-tolerance-baseline",
    "gap-and-support-realism-summary",
    "ibc-film-and-au-dispersion-summary",
    "intra-basin-regret",
    "manuscript-metrics-summary",
    "mirrorless-and-axial-confocal-summary",
    "oblique-finite-na-summary",
    "optima-fem-verification",
    "optima-master-88",
    "pointwise-nonfactorizability-summary",
    "polarization-crosspol-anisotropic-summary",
    "spectral-frame-correlations",
    "surrogate-tiers",
]

CODE_EXCLUDE_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".mp4", ".pyc", ".pyo", ".fig", ".mat"}
CODE_EXCLUDE_NAMES = {"fig-3.svg"}  # Exclude legacy 16 MB scratch SVG
CODE_EXCLUDE_DIRS = {"__pycache__", "out", "drafts", "node_modules"}

# Dense multi-panel figures rendered at higher width for crisp zooming
HIGH_RES_STEMS = {
    "metric-ranking-matrix",
    "nearfield-2d-combined",
    "metric-landscapes-proxies-dual-frame",
    "metric-landscapes-analytes-selected",
    "metric-landscapes-combined",
    "metric-landscapes-surface",
    "nearfield-2d-4metric-comparison",
    "fabrication-tolerance-audit",
}

# Verified sweep timing from Database/database_Vis_dualframe.h5 &
# Deliverables/Visualizations/metric-landscape-slices/src/generate_metric_landscape_slice_video.m
MOVIE_SWEEP_META = {
    "lamLaserNm": 785.0,
    "lamMinNm": 785.0,
    "lamMaxNm": 1200.0,
    "holdIntroFrames": 200,
    "sweepFrames": 500,
    "holdOutroFrames": 200,
    "totalFrames": 900,
    "fps": 60,
}

# Canonical 9-gas library ordered monotonically by dominant Stokes shift (NOTATION.md §4)
GASES = [
    {"slug": "sf6",  "label": "SF₆",  "formula": "SF6",  "math": r"{}^{32}\mathrm{SF_6}",  "shift": 774,  "note": "Symmetric stretching band (774 cm⁻¹)"},
    {"slug": "so2",  "label": "SO₂",  "formula": "SO2",  "math": r"\mathrm{SO_2}",          "shift": 1151, "note": "Symmetric bending/stretching mode (1151 cm⁻¹)"},
    {"slug": "co2",  "label": "CO₂",  "formula": "CO2",  "math": r"\mathrm{CO_2}",          "shift": 1388, "note": "Fermi dyad (1285 / 1388 cm⁻¹)"},
    {"slug": "c2h2", "label": "C₂H₂", "formula": "C2H2", "math": r"\mathrm{C_2H_2}",        "shift": 1974, "note": "C≡C triple-bond stretch (1974 cm⁻¹)"},
    {"slug": "h2s",  "label": "H₂S",  "formula": "H2S",  "math": r"\mathrm{H_2S}",          "shift": 2617, "note": "S–H symmetric stretch (2617 cm⁻¹)"},
    {"slug": "ch4",  "label": "CH₄",  "formula": "CH4",  "math": r"{}^{12}\mathrm{CH_4}",   "shift": 2917, "note": "ν₁ C–H symmetric stretch (2917 cm⁻¹)"},
    {"slug": "c2h4", "label": "C₂H₄", "formula": "C2H4", "math": r"{}^{12}\mathrm{C_2H_4}", "shift": 3021, "note": "C–H / C=C bands (1342 / 1623 / 3021 cm⁻¹)"},
    {"slug": "nh3",  "label": "NH₃",  "formula": "NH3",  "math": r"\mathrm{NH_3}",          "shift": 3337, "note": "N–H symmetric stretch (3337 cm⁻¹)"},
    {"slug": "h2o",  "label": "H₂O",  "formula": "H2O",  "math": r"\mathrm{H_2O}",          "shift": 3657, "note": "O–H symmetric stretch (3657 cm⁻¹)"},
]


def shift_to_movie_marker(g: dict) -> dict:
    lam_l = MOVIE_SWEEP_META["lamLaserNm"]
    lam_r = 1.0 / (1.0 / lam_l - 1e-7 * g["shift"])
    u = (lam_r - MOVIE_SWEEP_META["lamMinNm"]) / (MOVIE_SWEEP_META["lamMaxNm"] - MOVIE_SWEEP_META["lamMinNm"])
    u_clamped = max(0.0, min(1.0, u))
    frac = (MOVIE_SWEEP_META["holdIntroFrames"] + MOVIE_SWEEP_META["sweepFrames"] * u_clamped) / MOVIE_SWEEP_META["totalFrames"]
    return {
        "slug": g["slug"],
        "label": g["label"],
        "shiftCm1": g["shift"],
        "lambdaRNm": round(lam_r, 1),
        "timeFraction": round(frac, 5),
    }


GAS_MOVIE_MARKERS = [shift_to_movie_marker(g) for g in GASES]

MOVIE_MAP = [
    {
        "id": "Movie_S1",
        "num": "Movie S1",
        "metric": "Abs",
        "title": "Single-Frequency Absorptance Abs(λ_R)",
        "titleHtml": r"Single-Frequency Absorptance $\mathrm{Abs}(\lambda_R)$",
        "src": VIS_ROOT / "metric-landscape-slices" / "out" / "metric-landscape-slices-abs.mp4",
        "dstName": "Movie_S1_Abs_DualFrame.mp4",
        "description": "Side-by-side Full-HD animation sweeping Δν̃ = 0 → 4200 cm⁻¹ (λ_R = 785.0 → 1200.0 nm) across the Static Laser Frame (P̃_L, φ) and Co-Moving Scattering Frame (P̃_R, φ). Demonstrates near-scale-invariant stationarity of single-frequency modal ridges in F_R.",
        "descriptionHtml": r"Side-by-side Full-HD animation sweeping $\Delta\widetilde{\nu} \in [0, 4200]\,\mathrm{cm}^{-1}$ (full H5 grid $\lambda_R = 785.0\text{--}1200.0\,\mathrm{nm}$) across the Static Laser Frame $\mathcal{F}_L = (\tilde{P}_L, \phi)$ and Co-Moving Scattering Frame $\mathcal{F}_R = (\tilde{P}_R, \phi)$. Demonstrates near-scale-invariant stationarity of single-frequency modal ridges in $\mathcal{F}_R$.",
    },
    {
        "id": "Movie_S2",
        "num": "Movie S2",
        "metric": "E4_max",
        "title": "Single-Frequency Local Hotspot Peak E⁴_max(λ_R)",
        "titleHtml": r"Single-Frequency Local Hotspot Peak $E^4_{\max}(\lambda_R)$",
        "src": VIS_ROOT / "metric-landscape-slices" / "out" / "metric-landscape-slices-e4_max.mp4",
        "dstName": "Movie_S2_E4max_DualFrame.mp4",
        "description": "Dual-frame spectral slice-show for the pointwise fourth-power hotspot peak E⁴_max(λ_R), showing hotspot ridges locked to the co-moving scattering frame F_R while drifting steadily rightward in the static laser frame F_L.",
        "descriptionHtml": r"Dual-frame spectral slice-show for the pointwise fourth-power hotspot peak $E^4_{\max}(\lambda_R)$, showing hotspot ridges locked to the Co-Moving Scattering Frame $\mathcal{F}_R$ while drifting steadily rightward in the Static Laser Frame $\mathcal{F}_L$.",
    },
    {
        "id": "Movie_S3",
        "num": "Movie S3",
        "metric": "EE_V",
        "title": "Volumetric Spectral Enhancement Efficacy EE_V(Δν̃)",
        "titleHtml": r"Volumetric Spectral Enhancement Efficacy $\mathrm{EE}_V(\Delta\widetilde{\nu})$",
        "src": VIS_ROOT / "metric-landscape-slices" / "out" / "metric-landscape-slices-ee_v.mp4",
        "dstName": "Movie_S3_EE_V_DualFrame.mp4",
        "description": "Two-frequency Volumetric Spectral Enhancement Efficacy at fixed pump λ_L = 785 nm. Unlike single-frequency metrics, the landscape shapeshifts in both coordinate frames as migrating scattering modes cross stationary pump resonances.",
        "descriptionHtml": r"Two-frequency Volumetric Spectral Enhancement Efficacy at fixed pump $\lambda_L = 785\,\mathrm{nm}$. Unlike single-frequency metrics, the landscape shapeshifts in both coordinate frames as migrating scattering modes cross stationary pump resonances.",
    },
    {
        "id": "Movie_S4",
        "num": "Movie S4",
        "metric": "EE_S",
        "title": "Surface Spectral Enhancement Efficacy EE_S(Δν̃)",
        "titleHtml": r"Surface Spectral Enhancement Efficacy $\mathrm{EE}_S(\Delta\widetilde{\nu})$",
        "src": VIS_ROOT / "metric-landscape-slices" / "out" / "metric-landscape-slices-ee_s.mp4",
        "dstName": "Movie_S4_EE_S_DualFrame.mp4",
        "description": "Two-frequency Surface Spectral Enhancement Efficacy for 2D surface-adsorbed overlayers across fixed λ_L = 785 nm and varying λ_R, highlighting hybrid inter-order pump–Stokes double resonances.",
        "descriptionHtml": r"Two-frequency Surface Spectral Enhancement Efficacy for 2D surface-adsorbed overlayers across fixed $\lambda_L = 785\,\mathrm{nm}$ and varying $\lambda_R$, highlighting hybrid inter-order pump&ndash;Stokes double resonances.",
    },
]

STEM_TO_PKG = {
    "toc-graphic": "toc-graphic",
    "unitcell-nearfield-ef": "nearfield-2d",
    "npom-unit-cell": "npom-unit-cell",
    "metric-metrology-distributions": "metric-metrology-distributions",
    "metric-landscapes-proxies-dual-frame": "metric-landscapes",
    "metric-landscapes-analytes-selected": "metric-landscapes",
    "optima-spectra-summary": "optima-spectra-summary",
    "metric-ranking-matrix": "metric-ranking-matrix",
    "adaptive-sampling-vs-surrogate": "adaptive-sampling-vs-surrogate",
    "analytes-spectra-combined": "analytes-spectra",
    "surrogate-architecture": "surrogate-architecture",
    "surrogate-training-and-performance": "surrogate-training-and-performance",
    "adaptive-spectral-fem-audit": "adaptive-spectral-fem-audit",
    "fabrication-tolerance-audit": "fabrication-tolerance-audit",
    "field-physics-audit": "field-physics-audit",
    "sim-repeatability": "sim-repeatability",
    "comsol-convergence-audit": "comsol-convergence-audit",
    "ibc-film-and-au-dispersion-audit": "ibc-film-and-au-dispersion-audit",
    "gap-and-support-realism-audit": "gap-and-support-realism-audit",
    "oblique-finite-na-audit": "oblique-finite-na-audit",
    "mirrorless-and-axial-confocal-audit": "mirrorless-and-axial-confocal-audit",
    "polarization-crosspol-anisotropic-audit": "polarization-crosspol-anisotropic-audit",
    "pointwise-nonfactorizability-audit": "pointwise-nonfactorizability-audit",
    "modal-dispersion-trajectories": "metric-landscapes-3d",
    "dimensionless-dispersion-prototype": "metric-landscapes-3d",
}

BASIN_INFO = [
    ("01",  "0|1",  0, "Sub-diffractive dipolar gap mode"),
    ("10",  "1|0",  1, "First-order lattice mode (n_p = 0)"),
    ("11",  "1|1",  1, "First-order hybridized mode (n_p = 1)"),
    ("12m", "1|2−", 1, "Lower-packing in-phase twin (n_p = 2)"),
    ("12p", "1|2+", 1, "Upper-packing out-of-phase twin (n_p = 2)"),
    ("13m", "1|3−", 1, "Lower-packing sharp RA_L twin (n_p = 3)"),
    ("13p", "1|3+", 1, "Upper-packing out-of-phase twin (n_p = 3)"),
    ("22",  "2|2",  2, "Super-Rayleigh higher-order mode (n_p = 2)"),
    ("23",  "2|3",  2, "Flagship broadband double-resonant basin (n_p = 3)"),
    ("24",  "2|4",  2, "Super-Rayleigh multipolar mode (n_p = 4)"),
    ("25",  "2|5",  2, "High-packing constraint-bound mode (n_p = 5)"),
]

BASIN_LABEL_TO_SLUG = {
    "0|1": "01", "1|0": "10", "1|1": "11",
    "1|2-": "12m", "1|2−": "12m", "1|2+": "12p",
    "1|3-": "13m", "1|3−": "13m", "1|3+": "13p",
    "2|2": "22", "2|3": "23", "2|4": "24", "2|5": "25",
}

CE_MAP = {
    "^{32}SF6": r"{}^{32}\mathrm{SF_6}",
    "SF6": r"\mathrm{SF_6}",
    "SO2": r"\mathrm{SO_2}",
    "CO2": r"\mathrm{CO_2}",
    "C2H2": r"\mathrm{C_2H_2}",
    "H2S": r"\mathrm{H_2S}",
    "^{12}CH4": r"{}^{12}\mathrm{CH_4}",
    "CH4": r"\mathrm{CH_4}",
    "^{12}C2H4": r"{}^{12}\mathrm{C_2H_4}",
    "C2H4": r"\mathrm{C_2H_4}",
    "NH3": r"\mathrm{NH_3}",
    "H2O": r"\mathrm{H_2O}",
}


def convert_ce_expr(formula: str) -> str:
    f = formula.strip()
    if f in CE_MAP:
        return CE_MAP[f]
    # Generic fallback: convert isotope superscripts and digit subscripts
    f = re.sub(r"\^\{([^}]+)\}", r"{}^{\1}", f)
    f = re.sub(r"([A-Za-z])(\d+)", r"\1_{\2}", f)
    return rf"\mathrm{{{f}}}"


def replace_ce_macros(text: str, wrap_in_math: bool = False) -> str:
    def _repl(m: re.Match) -> str:
        inner = convert_ce_expr(m.group(1))
        return f"${inner}$" if wrap_in_math else inner
    return re.sub(r"\\ce\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", _repl, text)


def extract_brace_group(text: str, start_brace_idx: int) -> tuple[str, int]:
    depth = 0
    for i in range(start_brace_idx, len(text)):
        ch = text[i]
        if ch == "{" and (i == 0 or text[i - 1] != "\\"):
            depth += 1
        elif ch == "}" and (i == 0 or text[i - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return text[start_brace_idx + 1 : i], i + 1
    return text[start_brace_idx + 1 :], len(text)


def replace_macro_with_tag(text: str, macro: str, open_tag: str, close_tag: str) -> str:
    pat = re.compile(rf"\\{macro}\s*\{{")
    out = []
    pos = 0
    while True:
        m = pat.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        inner, end_idx = extract_brace_group(text, m.end() - 1)
        out.append(f"{open_tag}{inner}{close_tag}")
        pos = end_idx
    return "".join(out)


def pkg_for_stem(stem: str) -> str:
    if stem in STEM_TO_PKG:
        return STEM_TO_PKG[stem]
    if stem.startswith("nearfield-2d"):
        return "nearfield-2d"
    if stem.startswith("analyte-"):
        return "analytes-spectra"
    if stem.startswith("metric-landscapes"):
        return "metric-landscapes"
    return "metric-landscapes"


def clean_latex_text(raw: str) -> str:
    """Convert a LaTeX fragment into clean, readable plain text for search/JSON."""
    txt = re.sub(r"\\label\{[^}]*\}", "", raw)
    txt = re.sub(r"\\(?:auto)?cite\{[^}]*\}", "", txt)
    txt = re.sub(r"\\ref\{([^}]*)\}", r"\1", txt)
    txt = re.sub(r"\\ce\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", lambda m: re.sub(r"[\^\{\}]", "", m.group(1)), txt)
    for _ in range(3):
        txt = re.sub(r"\\(?:textbf|emph|textit|textrm|mathrm|text|texttt|mathsf|mathbf|textsuperscript|tiny|footnotesize|scriptsize|small)\{([^{}]*)\}", r"\1", txt)
    txt = txt.replace(r"\text{\textdegree}", "°").replace(r"\textdegree", "°")
    txt = txt.replace("~", " ").replace("\\,", " ").replace("\\%", "%").replace("\\&", "&").replace("\\#", "#")
    txt = txt.replace("---", "—").replace("--", "–").replace("``", '"').replace("''", '"')
    txt = txt.replace("\\allowbreak", "").replace("\\ ", " ")
    txt = txt.replace("\\tilde{P}_L", "P̃_L").replace("\\tilde{P}_R", "P̃_R")
    txt = txt.replace("\\tilde{D}_L", "D̃_L").replace("\\tilde{D}_R", "D̃_R")
    txt = txt.replace("\\Delta\\widetilde{\\nu}", "Δν̃").replace("\\Delta\\tilde{\\nu}", "Δν̃")
    txt = txt.replace("\\lambda_L", "λ_L").replace("\\lambda_R", "λ_R")
    txt = txt.replace("\\phi", "φ").replace("\\kappa_V", "κ_V").replace("\\kappa_S", "κ_S")
    txt = txt.replace("\\rho", "ρ").replace("\\eta", "η").replace("\\to", "→").replace("\\times", "×")
    txt = txt.replace("$", "")
    txt = re.sub(r"\\[a-zA-Z]+\s*", "", txt)
    txt = txt.replace("{", "").replace("}", "")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def sanitize_math_for_katex(math_src: str) -> str:
    """Keep LaTeX math strictly KaTeX-compatible (no mhchem, no unsupported macros)."""
    m = replace_ce_macros(math_src, wrap_in_math=False)
    m = m.replace(r"\allowbreak", "")
    m = m.replace(r"\text{\textdegree}", r"^\circ").replace(r"\textdegree", r"^\circ")
    m = m.replace(r"\%", "%")
    m = m.replace("≤", r"\le ").replace("≥", r"\ge ").replace("−", "-")
    return m.strip()


def latex_to_katex_html(raw: str) -> str:
    """Convert LaTeX caption/cell text into HTML preserving $...$ spans for KaTeX."""
    txt = re.sub(r"\\label\{[^}]*\}", "", raw)
    txt = re.sub(r"\\(?:auto)?cite\{[^}]*\}", "", txt)
    txt = txt.replace("\\allowbreak", "")
    txt = re.sub(r"\\\((.+?)\\\)", r"$\1$", txt, flags=re.S)
    txt = txt.replace("``", "&ldquo;").replace("''", "&rdquo;")

    # Handle brace-scoped font-size switches like {\tiny(\#9, $-61\%$)} BEFORE splitting on $
    def _unwrap_size_groups(s: str) -> str:
        pat = re.compile(r"\{\s*\\(?:tiny|scriptsize|footnotesize|small)\s*")
        out = []
        pos = 0
        while True:
            m = pat.search(s, pos)
            if not m:
                out.append(s[pos:])
                break
            out.append(s[pos : m.start()])
            # Find matching closing brace starting at m.start()
            inner, end_idx = extract_brace_group(s, m.start())
            cleaned_inner = re.sub(r"^\s*\\(?:tiny|scriptsize|footnotesize|small)\s*", "", inner)
            out.append(f'<span class="tbl-sub">{cleaned_inner}</span>')
            pos = end_idx
        return "".join(out)

    # Repeat once in case nested
    txt = _unwrap_size_groups(txt)

    parts = re.split(r"(\$(?:\\\$|[^$])*\$)", txt)
    out_parts: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            inner = sanitize_math_for_katex(part[1:-1])
            # Escape % inside KaTeX math so KaTeX doesn't treat it as a LaTeX comment
            inner = re.sub(r"(?<!\\)%", r"\%", inner)
            out_parts.append(f"${inner}$")
        else:
            s = part
            s = replace_ce_macros(s, wrap_in_math=True)
            s = re.sub(r"\\ref\{([^}]*)\}", lambda m: m.group(1), s)
            s = re.sub(r"\\eqref\{([^}]*)\}", lambda m: f"({m.group(1)})", s)
            s = replace_macro_with_tag(s, "textbf", "<strong>", "</strong>")
            s = replace_macro_with_tag(s, "emph", "<em>", "</em>")
            s = replace_macro_with_tag(s, "textit", "<em>", "</em>")
            s = replace_macro_with_tag(s, "texttt", "<code>", "</code>")
            s = replace_macro_with_tag(s, "textsuperscript", "<sup>", "</sup>")
            s = replace_macro_with_tag(s, "textrm", "", "")
            s = replace_macro_with_tag(s, "mathrm", "", "")
            s = replace_macro_with_tag(s, "text", "", "")
            s = replace_macro_with_tag(s, "tiny", '<span class="tbl-sub">', "</span>")
            s = replace_macro_with_tag(s, "footnotesize", '<span class="tbl-sub">', "</span>")
            s = replace_macro_with_tag(s, "scriptsize", '<span class="tbl-sub">', "</span>")
            s = s.replace(r"\%", "%").replace(r"\&", "&amp;").replace(r"\#", "#").replace(r"\,", "&thinsp;").replace(r"\ ", " ")
            s = s.replace(r"\textdegree", "°")
            s = s.replace("~", "&nbsp;")
            s = s.replace("---", "&mdash;").replace("--", "&ndash;")
            s = s.replace(r"\dagger", "†")
            s = s.replace(r"\bfseries", "").replace(r"\sffamily", "")
            s = re.sub(r"\\(?:textbackslash|quad|qquad)", " ", s)
            s = s.replace("{", "").replace("}", "")
            out_parts.append(s)

    joined = "".join(out_parts)
    joined = re.sub(r"[ \t]+", " ", joined).strip()
    return joined


def parse_figures_from_tex(tex_path: Path, kind: str, section_group: str, start_num: int) -> list[dict]:
    txt = tex_path.read_text(encoding="utf-8")
    items = []
    num = start_num
    for blk in re.finditer(r"\\begin\{figure\*?\}(.*?)\\end\{figure\*?\}", txt, re.S):
        body = blk.group(1)
        inc = re.search(r"\\includegraphics\[[^\]]*\]\{media/([^}]+)\}", body)
        if not inc:
            continue
        filename = inc.group(1).strip()
        stem = Path(filename).stem
        lbl_m = re.search(r"\\label\{([^}]+)\}", body)
        label = lbl_m.group(1).strip() if lbl_m else stem

        caption_plain = ""
        caption_html = ""
        cap_m = re.search(r"\\caption(?:\[[^\]]*\])?\s*\{", body)
        if cap_m:
            raw_cap, _ = extract_brace_group(body, cap_m.end() - 1)
            caption_plain = clean_latex_text(raw_cap)
            caption_html = latex_to_katex_html(raw_cap)

        # Clean sentence title
        first_sent = re.split(r"(?<=[.!?])\s+(?=[A-Z$])", caption_plain, maxsplit=1)[0].strip() if caption_plain else stem
        first_sent = first_sent.rstrip(".")
        title = first_sent if len(first_sent) <= 120 else first_sent[:117].rstrip() + "..."

        fig_tag = f"Fig. {num}" if kind == "main" else f"Fig. S{num}"
        if stem == "toc-graphic":
            fig_tag = "TOC"
            title = "Table of Contents Graphic"

        items.append({
            "id": label,
            "tag": fig_tag,
            "order": num,
            "kind": kind,
            "group": section_group,
            "stem": stem,
            "title": title,
            "caption": caption_plain,
            "captionHtml": caption_html,
            "scriptPkg": pkg_for_stem(stem),
            "sourceTex": tex_path.name,
            "mediaFile": filename,
        })
        num += 1
    return items


def mirror_code_tree() -> tuple[int, float]:
    (CODE_DIR / "visualizations").mkdir(parents=True, exist_ok=True)
    (CODE_DIR / "tables").mkdir(parents=True, exist_ok=True)
    for excluded in CODE_EXCLUDE_NAMES:
        for stale in CODE_DIR.rglob(excluded):
            if stale.is_file():
                stale.unlink()

    count = 0
    total_bytes = 0

    def copy_pkg(src_root: Path, dst_pkg: Path, is_shared: bool):
        nonlocal count, total_bytes
        if not src_root.exists():
            return
        targets = [src_root] if is_shared else [src_root / "src"]
        for t in targets:
            if not t.exists():
                continue
            for root, dirs, files in os.walk(t):
                dirs[:] = sorted(d for d in dirs if d not in CODE_EXCLUDE_DIRS)
                for fn in sorted(files):
                    fp = Path(root) / fn
                    if fp.suffix.lower() in CODE_EXCLUDE_EXTS or fp.name in CODE_EXCLUDE_NAMES:
                        continue
                    rel = fp.relative_to(src_root)
                    dest = dst_pkg / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(fp, dest)
                    count += 1
                    total_bytes += fp.stat().st_size

    for pkg in ACTIVE_VIS_PACKAGES:
        copy_pkg(VIS_ROOT / pkg, CODE_DIR / "visualizations" / pkg, is_shared=(pkg == "_shared"))
    for pkg in ACTIVE_TABLE_PACKAGES:
        copy_pkg(WP_ROOT / "Deliverables" / "Tables" / pkg, CODE_DIR / "tables" / pkg, is_shared=(pkg == "_shared"))

    code_readme = """# Paper Figure & Table Generation Scripts

This folder mirrors the active MATLAB and Python source code used to generate every manuscript and Supporting Information figure (`visualizations/`) and table (`tables/`).

## Prerequisites

1. **Software (`ASSTEROID v8.0.0`, Zenodo Concept DOI [`10.5281/zenodo.25794419`](https://doi.org/10.5281/zenodo.25794419)):** Clone [MahZadYar/ASSTEROID](https://github.com/MahZadYar/ASSTEROID) and run `setup_project`.
2. **Data (`REE-AuNPoM-Hex v1.0.0`, pre-reserved DOI `10.5281/zenodo.25870476`):** Download `REE-AuNPoM-Hex_database.mat` (or `REE-AuNPoM-Hex_dataset.h5`; and `Params/` from `REE-AuNPoM-Hex_raw_comsol_sweeps.zip` where applicable) from the companion Zenodo archive.
3. Place `database.mat` in a `Database/` folder alongside `Deliverables/`, or pass the path directly to the respective generator script.

Shared publication styling helpers (`getPubStyle.m`, `applyPubStyle.m`, `getMetricStyle.m`, `getLogColorbarTicks.m`, `pubMath.m`, `exportPubFigure.m`, and `AssteroidColormap.txt`) live in `visualizations/_shared/`.
"""
    (CODE_DIR / "README.md").write_text(code_readme, encoding="utf-8")
    return count, total_bytes / (1024 * 1024)


def find_source_file(stem: str, exts: tuple[str, ...]) -> Path | None:
    for ext in exts:
        p = MEDIA_DIR / f"{stem}{ext}"
        if p.exists():
            return p
    pkg = pkg_for_stem(stem)
    out_dir = VIS_ROOT / pkg / "out"
    for ext in exts:
        p = out_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def render_web_image(stem: str, out_dir: Path, prefer_svg: bool = False) -> tuple[str, int, str]:
    """Copy exact publication PDF (for PDF.js vector rendering) or native SVG verbatim."""
    if prefer_svg:
        svg_src = find_source_file(stem, (".svg",))
        if svg_src is not None:
            dst = out_dir / f"{stem}.svg"
            shutil.copy2(svg_src, dst)
            return f"assets/figures/{dst.name}", dst.stat().st_size, "svg"

    pdf_src = find_source_file(stem, (".pdf",))
    if pdf_src is not None:
        dst = out_dir / f"{stem}.pdf"
        shutil.copy2(pdf_src, dst)
        return f"assets/figures/{dst.name}", dst.stat().st_size, "pdf"

    # Fallback to WebP only if no PDF exists
    png_src = find_source_file(stem, (".png",))
    if png_src is None:
        raise FileNotFoundError(f"No PDF/PNG found for figure '{stem}'")
    dst = out_dir / f"{stem}.webp"
    img = Image.open(png_src).convert("RGBA" if stem == "toc-graphic" else "RGB")
    if img.width > 2400:
        img = img.resize((2400, int(round(img.height * (2400 / img.width)))), Image.Resampling.LANCZOS)
    img.save(dst, format="WEBP", quality=88, method=4)
    return f"assets/figures/{dst.name}", dst.stat().st_size, "webp"


def find_dark_source_file(stem: str, exts: tuple[str, ...]) -> Path | None:
    if stem == "npom-unit-cell":
        p = VIS_ROOT / "npom-unit-cell" / "src" / "UnitCell_Hex-Sphere_V2-Dark.svg"
        if p.exists():
            return p
    pkg = pkg_for_stem(stem)
    dark_dir = VIS_ROOT / pkg / "out" / "dark"
    for ext in exts:
        p = dark_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def render_dark_web_image(stem: str, dark_out_dir: Path, prefer_svg: bool = False) -> tuple[str | None, int]:
    """Copy dark publication PDF (or native dark SVG) verbatim into assets/figures/dark/."""
    dark_out_dir.mkdir(parents=True, exist_ok=True)
    if prefer_svg:
        svg_src = find_dark_source_file(stem, (".svg",))
        if svg_src is not None:
            dst = dark_out_dir / f"{stem}.svg"
            shutil.copy2(svg_src, dst)
            return f"assets/figures/dark/{dst.name}", dst.stat().st_size
    pdf_src = find_dark_source_file(stem, (".pdf",))
    if pdf_src is not None:
        dst = dark_out_dir / f"{stem}.pdf"
        shutil.copy2(pdf_src, dst)
        return f"assets/figures/dark/{dst.name}", dst.stat().st_size
    return None, 0


def ensure_toc_hero_webp(out_dir: Path, dark_out_dir: Path | None = None) -> None:
    """Keep fast RGBA WebP copies of light & dark toc-graphic for the index.html hero card."""
    png_src = find_source_file("toc-graphic", (".png",))
    if png_src is not None:
        img = Image.open(png_src).convert("RGBA")
        if img.width > 1800:
            img = img.resize((1800, int(round(img.height * (1800 / img.width)))), Image.Resampling.LANCZOS)
        img.save(out_dir / "toc-graphic.webp", format="WEBP", quality=90, method=4)
    if dark_out_dir is not None:
        dark_png = find_dark_source_file("toc-graphic", (".png",))
        if dark_png is not None:
            dark_out_dir.mkdir(parents=True, exist_ok=True)
            img = Image.open(dark_png).convert("RGBA")
            if img.width > 1800:
                img = img.resize((1800, int(round(img.height * (1800 / img.width)))), Image.Resampling.LANCZOS)
            img.save(dark_out_dir / "toc-graphic.webp", format="WEBP", quality=90, method=4)


def read_nearfield_coords() -> dict[str, dict]:
    manifest = WP_ROOT / "Database" / "Raw" / "Simulation" / "nearfield-3d" / "manifest.csv"
    coords: dict[str, dict] = {}
    with manifest.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["Metric"] == "EE_V_laser":
                slug = Path(row["File"]).stem.split("-")[-1]
                p_nm = float(row["P_nm"])
                d_nm = float(row["D_nm"])
                coords[slug] = {
                    "periodNm": round(p_nm, 2),
                    "diameterNm": round(d_nm, 2),
                    "phi": round(d_nm / p_nm, 3),
                    "pTildeL": round(p_nm / 785.0, 3),
                }
    return coords


# =============================================================================
# LaTeX Table Parser -> tables.json
# =============================================================================

def split_latex_row(row_str: str) -> list[str]:
    """Split a LaTeX table row on unescaped & outside braces."""
    cells: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    n = len(row_str)
    while i < n:
        ch = row_str[i]
        if ch == "\\" and i + 1 < n and row_str[i + 1] in "&%$#_{}":
            buf.append(row_str[i : i + 2])
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        if ch == "&" and depth == 0:
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def unwrap_thdr(cell: str) -> str:
    m = re.match(r"^\s*\\thdr\s*\{", cell)
    if m:
        inner, _ = extract_brace_group(cell, m.end() - 1)
        return inner.strip()
    return cell.strip()


def detect_basin_slug(plain_text: str) -> str | None:
    m = re.search(r"(?<!\d)([012]\|[0-5][−\-+]?)(?![\d])", plain_text)
    if m:
        tok = m.group(1).replace("-", "−")
        return BASIN_LABEL_TO_SLUG.get(tok) or BASIN_LABEL_TO_SLUG.get(m.group(1))
    return None


def parse_cell_metrics(plain_text: str) -> dict:
    """Extract numeric sort value and optional regret % for subtle OKHSL tinting."""
    # Check for regret percentage in parentheses like "(-89%)" or "(-1%)" or "(0%)"
    regret_m = re.search(r"\(([−\-]?\d+(?:\.\d+)?)\s*%\)", plain_text)
    regret_pct = None
    if regret_m:
        regret_pct = float(regret_m.group(1).replace("−", "-"))
    elif re.fullmatch(r"\s*[−\-]?\d+(?:\.\d+)?\s*%\s*", plain_text):
        regret_pct = float(plain_text.replace("−", "-").replace("%", "").strip())

    # First numeric value for column sorting
    num_m = re.search(r"[−\-]?\d+(?:,\d{3})*(?:\.\d+)?", plain_text)
    sort_num = float(num_m.group(0).replace("−", "-").replace(",", "")) if num_m else None

    is_winner = bool(re.search(r"#1\b", plain_text))
    return {
        "sortNum": sort_num,
        "regretPct": regret_pct,
        "isWinner": is_winner,
        "basinSlug": detect_basin_slug(plain_text),
    }


def parse_latex_tabular_panels(tex_path: Path) -> list[dict]:
    """Parse one or more tabular/tabularx environments inside a .tex table file into panels."""
    src = tex_path.read_text(encoding="utf-8")
    src = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("%"))

    panels: list[dict] = []
    start_re = re.compile(r"\\begin\{(tabularx?)\}")
    end_re = re.compile(r"\\end\{tabularx?\}")

    pos = 0
    while True:
        sm = start_re.search(src, pos)
        if not sm:
            break
        env_name = sm.group(1)
        idx = sm.end()
        # Skip optional width brace group for tabularx
        if env_name == "tabularx":
            while idx < len(src) and src[idx].isspace():
                idx += 1
            if idx < len(src) and src[idx] == "{":
                _, idx = extract_brace_group(src, idx)
        # Skip column spec brace group (supports nested @{...}, >{...}, p{...})
        while idx < len(src) and src[idx].isspace():
            idx += 1
        if idx < len(src) and src[idx] == "{":
            _, idx = extract_brace_group(src, idx)
        em = end_re.search(src, idx)
        if not em:
            break
        body = src[idx : em.start()]
        pos = em.end()

        raw_rows = re.split(r"\\\\(?:\s*\[[^\]]*\])?", body)

        current_panel_title = ""
        current_header_rows: list[list[dict]] = []
        current_data_rows: list[list[dict]] = []
        in_header = True

        def flush_panel():
            nonlocal current_panel_title, current_header_rows, current_data_rows
            if not current_data_rows:
                return
            if current_header_rows:
                ncols = max(len(r) for r in current_data_rows)
                bottom_hdr = current_header_rows[-1]
                top_hdr = current_header_rows[0] if len(current_header_rows) > 1 else []
                col_labels = []
                for ci in range(ncols):
                    cell = bottom_hdr[ci] if ci < len(bottom_hdr) else {"text": "", "html": ""}
                    # Inherit label from top header row if bottom cell is blank
                    if not cell.get("text", "").strip() and ci < len(top_hdr) and top_hdr[ci].get("colspan", 1) == 1:
                        cell = top_hdr[ci]
                    col_labels.append(cell)
            else:
                col_labels = []

            panels.append({
                "title": clean_latex_text(current_panel_title) if current_panel_title else "",
                "titleHtml": latex_to_katex_html(current_panel_title) if current_panel_title else "",
                "headerRows": current_header_rows,
                "columns": col_labels,
                "rows": current_data_rows,
            })
            current_data_rows = []

        for raw_r in raw_rows:
            r = raw_r.strip()
            if not r:
                continue
            # Strip booktabs rules and detect header/data transition
            had_toprule = r"\toprule" in r
            had_midrule = r"\midrule" in r
            had_rowhead = r"\rowcolor{astTableHead}" in r
            had_subhead = r"\rowcolor{astTableSubhead}" in r

            r_clean = re.sub(r"\\(?:toprule|bottomrule|midrule|cmidrule(?:\([^)]*\))?\{[^}]*\}|cline\{[^}]*\})", "", r)
            r_clean = re.sub(r"\\rowcolor\{[^}]*\}", "", r_clean).strip()

            if had_subhead and r_clean:
                sub_m = re.search(r"\\multicolumn\{\d+\}\{[^}]*\}\{(.*)\}\s*$", r_clean, re.S)
                sub_title = sub_m.group(1).strip() if sub_m else r_clean
                if current_data_rows:
                    flush_panel()
                    in_header = False
                current_panel_title = sub_title
                continue

            if had_midrule and not r_clean:
                in_header = False
                continue

            if not r_clean:
                continue

            raw_cells = split_latex_row(r_clean)

            # Reset header row state when encountering a mid-table \rowcolor{astTableHead}
            # full-width \multicolumn banner (e.g. "Part A:" / "Part B:" sub-panels).
            mc_full = re.match(r"^\s*\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*)\}\s*$", r_clean, re.S)
            if had_rowhead and mc_full and "&" not in r_clean and int(mc_full.group(1)) > 1:
                inner_banner = unwrap_thdr(mc_full.group(2))
                if current_data_rows:
                    flush_panel()
                    current_header_rows = []
                current_panel_title = inner_banner
                in_header = True
                continue

            # Check if this row is purely a \rowcolor{astTableHead} row
            if had_rowhead or (in_header and not had_midrule and any(r"\thdr" in c for c in raw_cells)):
                hdr_cells = []
                for c in raw_cells:
                    mc = re.match(r"^\s*\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*)\}\s*$", c, re.S)
                    if mc:
                        span = int(mc.group(1))
                        inner = unwrap_thdr(mc.group(2))
                        hdr_cells.append({
                            "colspan": span,
                            "text": clean_latex_text(inner),
                            "html": latex_to_katex_html(inner),
                        })
                    else:
                        inner = unwrap_thdr(c)
                        hdr_cells.append({
                            "colspan": 1,
                            "text": clean_latex_text(inner),
                            "html": latex_to_katex_html(inner),
                        })
                current_header_rows.append(hdr_cells)
                if had_midrule:
                    in_header = False
                continue

            if had_midrule:
                in_header = False

            # Data row
            data_cells = []
            for c in raw_cells:
                plain = clean_latex_text(c)
                html_cell = latex_to_katex_html(c)
                meta = parse_cell_metrics(plain)
                is_bold = r"\textbf" in c
                data_cells.append({
                    "text": plain,
                    "html": html_cell,
                    "bold": is_bold,
                    **meta,
                })
            current_data_rows.append(data_cells)

        flush_panel()

    return panels


def build_optima_165_table() -> dict:
    csv_path = RELEASE_DATA_DIR / "optima_165_summary.csv"
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)

    # Sort cleanly by basin order then metric
    basin_order = {lbl: idx for idx, (_, lbl, _, _) in enumerate(BASIN_INFO)}
    basin_order_ascii = {lbl.replace("−", "-"): idx for lbl, idx in basin_order.items()}

    def fmt_sci_or_num(val_str: str, digits: int = 1) -> tuple[str, float | None]:
        try:
            v = float(val_str)
        except Exception:
            return "—", None
        if abs(v) >= 1e6:
            return f"{v:.2e}", v
        if abs(v) >= 100:
            return f"{v:,.0f}", v
        return f"{v:.{digits}f}", v

    metric_display = {
        "Abs_laser": (r"$\mathrm{Abs}^L$", "Abs^L"),
        "EF_max_laser": (r"$\mathrm{EF}_{\max}^L$", "EF_max^L"),
        "EE_S_laser": (r"$\mathrm{EE}_S^L$", "EE_S^L"),
        "EE_V_laser": (r"$\mathrm{EE}_V^L$", "EE_V^L"),
        "EE_S_broad": (r"$\mathrm{EE}_S^{\text{broad}}$", "EE_S^broad"),
        "EE_V_broad": (r"$\mathrm{EE}_V^{\text{broad}}$", "EE_V^broad"),
        "EE_V_SF6": (r"$\mathrm{EE}_V^{\mathrm{SF_6}}$", "EE_V^SF6"),
        "EE_V_SO2": (r"$\mathrm{EE}_V^{\mathrm{SO_2}}$", "EE_V^SO2"),
        "EE_V_CO2": (r"$\mathrm{EE}_V^{\mathrm{CO_2}}$", "EE_V^CO2"),
        "EE_V_C2H2": (r"$\mathrm{EE}_V^{\mathrm{C_2H_2}}$", "EE_V^C2H2"),
        "EE_V_H2S": (r"$\mathrm{EE}_V^{\mathrm{H_2S}}$", "EE_V^H2S"),
        "EE_V_CH4": (r"$\mathrm{EE}_V^{\mathrm{CH_4}}$", "EE_V^CH4"),
        "EE_V_C2H4": (r"$\mathrm{EE}_V^{\mathrm{C_2H_4}}$", "EE_V^C2H4"),
        "EE_V_NH3": (r"$\mathrm{EE}_V^{\mathrm{NH_3}}$", "EE_V^NH3"),
        "EE_V_H2O": (r"$\mathrm{EE}_V^{\mathrm{H_2O}}$", "EE_V^H2O"),
    }

    # Check actual column names safely
    sample = raw_rows[0]
    def pick(row: dict, *keys: str) -> str:
        for k in keys:
            if k in row and row[k] != "":
                return row[k]
        return ""

    columns = [
        {"text": "Basin", "html": "Basin"},
        {"text": "Optimized Metric", "html": "Optimized Metric"},
        {"text": "P (nm)", "html": r"$P$ (nm)"},
        {"text": "D (nm)", "html": r"$D$ (nm)"},
        {"text": "P̃_L", "html": r"$\tilde{P}_L$"},
        {"text": "φ", "html": r"$\phi$"},
        {"text": "Abs^L (%)", "html": r"$\mathrm{Abs}^L$ (%)"},
        {"text": "EF_max^L", "html": r"$\mathrm{EF}_{\max}^L$"},
        {"text": "EE_V^L", "html": r"$\mathrm{EE}_V^L$"},
        {"text": "EE_V^broad", "html": r"$\mathrm{EE}_V^{\text{broad}}$"},
        {"text": "EE_S^L", "html": r"$\mathrm{EE}_S^L$"},
        {"text": "EE_S^broad", "html": r"$\mathrm{EE}_S^{\text{broad}}$"},
    ]

    basins_seen = set()
    metrics_seen = set()
    rows = []
    for r in raw_rows:
        btag_raw = r.get("basinTag", "").strip()
        btag_disp = btag_raw.replace("-", "−")
        bslug = BASIN_LABEL_TO_SLUG.get(btag_disp) or BASIN_LABEL_TO_SLUG.get(btag_raw)
        basins_seen.add(btag_disp)

        mkey = r.get("optimizedMetric", "").strip()
        metrics_seen.add(mkey)
        m_html, m_txt = metric_display.get(mkey, (mkey, mkey))

        p_nm = float(r["period_nm"])
        d_nm = float(r["diameter_nm"])
        phi = float(r["packing_factor_phi"])
        p_tilde = p_nm / 785.0

        abs_s, abs_v = fmt_sci_or_num(pick(r, "Abs_laser", "fem_Abs_laser"), 1)
        ef_s, ef_v = fmt_sci_or_num(pick(r, "EF_max_laser", "fem_EF_max_laser"), 0)
        eev_l_s, eev_l_v = fmt_sci_or_num(pick(r, "EE_V_laser", "fem_EE_V_laser"), 0)
        eev_b_s, eev_b_v = fmt_sci_or_num(pick(r, "EE_V_broad", "fem_EE_V_broad"), 0)
        ees_l_s, ees_l_v = fmt_sci_or_num(pick(r, "EE_S_laser", "fem_EE_S_laser"), 0)
        ees_b_s, ees_b_v = fmt_sci_or_num(pick(r, "EE_S_broad", "fem_EE_S_broad"), 0)

        rows.append([
            {"text": btag_disp, "html": btag_disp, "bold": True, "sortNum": basin_order.get(btag_disp, basin_order_ascii.get(btag_raw, 99)), "regretPct": None, "isWinner": False, "basinSlug": bslug},
            {"text": m_txt, "html": m_html, "bold": False, "sortNum": None, "regretPct": None, "isWinner": False, "basinSlug": None, "filterMetric": mkey},
            {"text": f"{p_nm:.1f}", "html": f"{p_nm:.1f}", "bold": False, "sortNum": p_nm, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": f"{d_nm:.1f}", "html": f"{d_nm:.1f}", "bold": False, "sortNum": d_nm, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": f"{p_tilde:.3f}", "html": f"{p_tilde:.3f}", "bold": False, "sortNum": p_tilde, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": f"{phi:.3f}", "html": f"{phi:.3f}", "bold": False, "sortNum": phi, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": abs_s, "html": abs_s, "bold": False, "sortNum": abs_v, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": ef_s, "html": ef_s, "bold": False, "sortNum": ef_v, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": eev_l_s, "html": eev_l_s, "bold": False, "sortNum": eev_l_v, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": eev_b_s, "html": eev_b_s, "bold": False, "sortNum": eev_b_v, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": ees_l_s, "html": ees_l_s, "bold": False, "sortNum": ees_l_v, "regretPct": None, "isWinner": False, "basinSlug": None},
            {"text": ees_b_s, "html": ees_b_s, "bold": False, "sortNum": ees_b_v, "regretPct": None, "isWinner": False, "basinSlug": None},
        ])

    return {
        "id": "optima-165-explorer",
        "tag": "Dataset · 165 Rows",
        "shortTitle": "165 Verified Optima",
        "title": "Complete 165 Refined-Mesh Verified Optima Explorer",
        "titleHtml": r"Complete 165 Refined-Mesh Verified Optima Explorer ($11$ Basins $\times$ $15$ Objectives)",
        "source": "optima_165_summary.csv",
        "caption": "Searchable and filterable catalog of all 165 unique optimum geometries verified with independent refined-mesh adaptive 3D FEM in COMSOL 6.4. Click any basin pill to inspect its 3D near-field modal profile in Visual Studio.",
        "captionHtml": r"Searchable and filterable catalog of all $165$ unique optimum geometries verified with independent refined-mesh adaptive 3D FEM in COMSOL~6.4. Click any basin pill to inspect its 3D near-field modal profile in <strong>Visual Studio</strong>.",
        "filters": {
            "basins": sorted(basins_seen, key=lambda b: basin_order.get(b, 99)),
            "metrics": sorted(metrics_seen),
        },
        "panels": [
            {
                "title": "All 165 Verified Optima (Geometry & Core Laser/Broadband Observables)",
                "titleHtml": r"All 165 Verified Optima (Geometry &amp; Core Laser / Broadband Observables)",
                "headerRows": [],
                "columns": columns,
                "rows": rows,
            }
        ],
    }


def parse_labeled_table(tex_path: Path, label: str) -> list[dict]:
    """Extract the single table/longtable environment containing \\label{label}."""
    src = tex_path.read_text(encoding="utf-8")
    for env in ("table", "longtable"):
        pat = re.compile(rf"\\begin\{{{env}\*?\}}(.*?)\\end\{{{env}\*?\}}", re.S)
        for m in pat.finditer(src):
            if f"\\label{{{label}}}" in m.group(1):
                tmp = tex_path.parent / f".__tmp_{label.replace(':', '_')}.tex"
                try:
                    tmp.write_text(m.group(0), encoding="utf-8")
                    return parse_latex_tabular_panels(tmp)
                finally:
                    if tmp.exists():
                        tmp.unlink()
    raise RuntimeError(f"Could not find table label '{label}' in {tex_path}")


def build_tables_json() -> dict:
    # Verify actual CSV columns for optima_165_summary.csv gracefully
    ms_sec = WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections"
    tables = [
        {
            "id": "literature-positioning",
            "tag": "Table 1 · Main",
            "category": "core",
            "shortTitle": "Literature Comparison",
            "title": "Positioning of Raman Enhancement Efficacy Relative to Prior SERS Frameworks",
            "titleHtml": r"Positioning of Raman Enhancement Efficacy ($\mathrm{EE}$) Relative to Prior Computational SERS Frameworks",
            "source": "01_intro.tex (tab:lit-comparison)",
            "caption": "Comparison of physical model, two-frequency coupling, spatial domain & loading factor, spectral coverage, and design/regret scope across prior SERS optimization and metrology studies.",
            "captionHtml": r"Comparison of physical model, two-frequency coupling, spatial domain &amp; loading factor, spectral coverage, and design/regret scope across prior SERS optimization and metrology studies.",
            "panels": parse_labeled_table(ms_sec / "01_intro.tex", "tab:lit-comparison"),
        },
        {
            "id": "manuscript-metrics-summary",
            "tag": "Table 2 · Main",
            "category": "core",
            "shortTitle": "Core Metrics Summary",
            "title": "Quantitative Summary of Surrogate Validation, Atlas Correlations & Dual-Frame Self-Correlation",
            "titleHtml": r"Quantitative Summary of Physics-Guided Neural Surrogate Validation, Atlas Correlations &amp; Dual-Frame Self-Correlation",
            "source": "manuscript-metrics-summary.tex",
            "caption": "Three-panel main-text quantitative summary covering four-tier surrogate validation (Panel A), full 400,650-point surrogate atlas correlation matrix (Panel B), and dual-frame spectral self-correlation across 903 wavelength pairs (Panel C).",
            "captionHtml": r"Three-panel main-text quantitative summary covering four-tier surrogate validation (Panel A), the uncropped surrogate atlas correlation matrix (Panel B), and dual-frame spectral self-correlation across all $903$ wavelength pairs (Panel C).",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "manuscript-metrics-summary.tex"),
        },
        {
            "id": "modal-basin-taxonomy",
            "tag": "Table S · Taxonomy",
            "category": "core",
            "shortTitle": "11 Modal Basins Taxonomy",
            "title": "Topological Classification & Optical Signatures of All 11 NPoM Modal Basins",
            "titleHtml": r"Topological Classification &amp; Optical Signatures of All $11$ NPoM Modal Basins ($m|n_p^\pm$)",
            "source": "S04.tex (tab-si-modal-taxonomy)",
            "caption": "Mode label, dimensionless coordinates, physical dimensions, EE_V^L benchmark, and near-field/mirror-footprint signature across all 11 canonical modal catchment basins.",
            "captionHtml": r"Mode label, dimensionless coordinates ($\tilde{P}_L^*, \phi^*$), physical dimensions ($P^*, D^*$), $\mathrm{EE}_V^L$ benchmark, and near-field/mirror-footprint signature across all $11$ canonical modal catchment basins.",
            "panels": parse_labeled_table(ms_sec / "S04.tex", "tab-si-modal-taxonomy"),
        },
        {
            "id": "gas-reference-library",
            "tag": "Table S · 9 Gases",
            "category": "core",
            "shortTitle": "9-Gas Raman Library",
            "title": "Nine-Gas Quantitative Raman Reference Cross-Section Library",
            "titleHtml": r"Nine-Gas Quantitative Raman Reference Cross-Section Library ($\mathrm{SF_6}$ &ndash; $\mathrm{H_2O}$)",
            "source": "S02.tex (tab-si-gas-library)",
            "caption": "Primary cross-section sources, vibrational band positions, Stokes wavelengths at 785 nm excitation, depolarization ratios, and archived reference spectrum files for all nine benchmark gases.",
            "captionHtml": r"Primary cross-section sources, vibrational band positions ($\Delta\widetilde{\nu}$), Stokes wavelengths ($\lambda_R$ at $785\,\mathrm{nm}$), depolarization ratios ($\rho_{\text{dep}}$), and archived reference files for all nine benchmark gases.",
            "panels": parse_labeled_table(ms_sec / "S02.tex", "tab-si-gas-library"),
        },
        {
            "id": "basin-optima-summary",
            "tag": "Table S · Basins",
            "category": "optima",
            "shortTitle": "Basin Optima & Ranks",
            "title": "Self-Optimized Modal-Basin Performance, Ranks & Inter-Basin Regret",
            "titleHtml": r"Self-Optimized Modal-Basin Performance, Inter-Basin Rank &amp; Regret Across All $11$ Basins",
            "source": "basin-optima-summary.tex",
            "caption": "Performance, tuning regime (L = laser-tuned, R = Raman-tuned, LR = double-resonant), inter-basin rank (#1–#11), and regret relative to the global optimum across all 11 canonical modal basins.",
            "captionHtml": r"Performance, tuning regime (<sup>L</sup>&nbsp;laser-tuned, <sup>R</sup>&nbsp;Raman-tuned, <sup>LR</sup>&nbsp;double-resonant), inter-basin rank (#1&ndash;#11), and percentage regret relative to the global optimum across all $11$ canonical modal basins.",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "basin-optima-summary.tex"),
        },
        {
            "id": "global-cross-metric-regret",
            "category": "optima",
            "tag": "Table S · Regret",
            "shortTitle": "Global Proxy Regret",
            "title": "Global Cross-Metric Deployment Regret (4 General Proxies)",
            "titleHtml": r"Global Cross-Metric Deployment Regret for Four General Proxies Across $12$ Target Objectives",
            "source": "global-cross-metric-regret.tex",
            "caption": "Target performance achieved (and percentage regret vs. each target's own global #1 optimum) when deploying the fixed #1 geometry chosen by Abs^L, EF_max^L, EE_V^L, or EE_V^broad.",
            "captionHtml": r"Target performance achieved (and percentage regret relative to each target's own global #1 optimum) when deploying the fixed #1 geometry selected by $\mathrm{Abs}^L$, $\mathrm{EF}_{\max}^L$, $\mathrm{EE}_V^L$, or $\mathrm{EE}_V^{\text{broad}}$.",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "global-cross-metric-regret.tex"),
        },
        {
            "id": "proxy-overall-regret",
            "category": "optima",
            "tag": "Table S · Scorecard",
            "shortTitle": "Multi-Analyte Scorecard",
            "title": "Overall Multi-Analyte Proxy Scorecard Across 9 Volatile Gases",
            "titleHtml": r"Overall Multi-Analyte Proxy Scorecard Across All $9$ Gas Analytes",
            "source": "proxy-overall-regret.tex",
            "caption": "Ranking fidelity (near-ties <= 5%, tie-expected loss, mean Spearman rho_S), global #1 deployment loss across the 9 benchmark gases, intra-basin loss, and analyte gain relative to worst-case proxy selection.",
            "captionHtml": r"Ranking fidelity (near-ties $\le 5\%$, tie-expected loss, mean Spearman $\bar{\rho}_S$), global #1 deployment loss across the $9$ benchmark gases, intra-basin loss, and mean analyte gain.",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "proxy-overall-regret.tex"),
        },
        {
            "id": "intra-basin-regret",
            "category": "optima",
            "tag": "Table S · Intra-Basin",
            "shortTitle": "Intra-Basin Regret",
            "title": "Intra-Basin Cross-Metric Regret Within Each Identical Modal Basin",
            "titleHtml": r"Intra-Basin Cross-Metric Regret Within Each Identical Modal Basin",
            "source": "intra-basin-regret.tex",
            "caption": "Performance lost even after picking the right modal basin when optimizing its (P, D) coordinates for a proxy metric instead of the target objective.",
            "captionHtml": r"Performance lost <em>within the same modal basin</em> when optimizing $(P, D)$ for a proxy metric instead of the target objective.",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "intra-basin-regret.tex"),
        },
        {**build_optima_165_table(), "category": "optima"},
        {
            "id": "fabrication-tolerance-baseline",
            "category": "audits",
            "tag": "Table S20 · Tolerance",
            "shortTitle": "Fabrication Tolerance",
            "title": "Connected 5% Fabrication Tolerances, Bare-Au Baselines & Lithography Yield",
            "titleHtml": r"Connected $5\%$ Fabrication Tolerances, Bare-Au Baselines &amp; Lithography Yield",
            "source": "fabrication-tolerance-baseline.tex",
            "caption": "Volumetric loading capacity (kappa_V), analytical bare-Au Fresnel baselines, excess enhancement length (L_eff), exact bisected 5% tolerance widths (delta P_5%, delta D_5%, w_min x w_max, ridge tilt theta), connected Area_95, and dense 2D Gaussian EBL/NIL/LIL expected retention and 95%-pass yields across all 11 broadband modal basins and 10 global #1 targets (CAPA off-center trap seating included in sigma_P).",
            "captionHtml": r"Volumetric loading capacity ($\kappa_V$), analytical bare-Au Fresnel baselines, excess enhancement length ($L_{\text{eff}}$), exact bisected $5\%$ tolerance widths ($\delta P_{5\%}, \delta D_{5\%}, w_{\min}\times w_{\max}, \theta$), connected $\mathrm{Area}_{95}$, and dense 2D Gaussian EBL/NIL/LIL expected retention and $P_{95\%}$ pass yields across all $11$ broadband modal basins and $10$ global #1 targets ($\sigma_P$ includes CAPA off-center trap seating).",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "fabrication-tolerance-baseline.tex"),
        },
        {
            "id": "spectral-frame-correlations",
            "category": "core",
            "tag": "Table S · Frames",
            "shortTitle": "Dual-Frame Correlations",
            "title": "Spectrally Resolved Cross-Metric & Self-Correlations (Static F_L vs. Co-Moving F_R)",
            "titleHtml": r"Spectrally Resolved Cross-Metric &amp; Self-Correlations: Static $\mathcal{F}_L$ vs.\ Co-Moving $\mathcal{F}_R$",
            "source": "spectral-frame-correlations.tex",
            "caption": "Four-panel comparison proving that single-frequency metrics (Abs, E^4_max) collapse onto near-invariant ridges in the co-moving scattering frame F_R, whereas two-frequency EE_V and EE_S resist single-frame collapse.",
            "captionHtml": r"Four-panel comparison demonstrating that single-frequency metrics ($\mathrm{Abs}$, $E^4_{\max}$) collapse onto near-invariant ridges in $\mathcal{F}_R$, whereas two-frequency $\mathrm{EE}_V$ and $\mathrm{EE}_S$ resist single-frame collapse.",
            "panels": parse_latex_tabular_panels(TABLES_TEX_DIR / "spectral-frame-correlations.tex"),
        },
        {
            "id": "verification-audits",
            "category": "audits",
            "tag": "Tables S · Audits",
            "shortTitle": "FEM & Non-Factorizability",
            "title": "Refined-Mesh 3D FEM Verification & Pointwise Non-Factorizability Summary",
            "titleHtml": r"Refined-Mesh 3D FEM Verification &amp; Pointwise Non-Factorizability Summary",
            "source": "optima-fem-verification.tex + pointwise-nonfactorizability-summary.tex",
            "caption": "Panel A compares the dual-frame neural surrogate against independent refined-mesh COMSOL 6.4 FEM across all 165 optima. Panel B quantifies exact pointwise non-factorizability ratios across 3,854 adaptive solves.",
            "captionHtml": r"<strong>Panel A:</strong> Neural surrogate vs.\ independent refined-mesh COMSOL~6.4 3D FEM across all $165$ optima. <strong>Panel B:</strong> Exact pointwise non-factorizability ratios $\eta_{\text{NF},D} = \langle \mathrm{EF} \rangle_D / (\langle M_L \rangle_D \langle M_R \rangle_D)$ across $3{,}854$ adaptive solves.",
            "panels": [
                {**parse_latex_tabular_panels(TABLES_TEX_DIR / "optima-fem-verification.tex")[0], "title": "Panel A: Refined-Mesh 3D FEM Verification (165 Optima)", "titleHtml": r"Panel A: Refined-Mesh 3D FEM Verification ($165$ Optima)"},
                {**parse_latex_tabular_panels(TABLES_TEX_DIR / "pointwise-nonfactorizability-summary.tex")[0], "title": "Panel B: Exact Pointwise Non-Factorizability Ratios (3,854 Solves)", "titleHtml": r"Panel B: Exact Pointwise Non-Factorizability Ratios ($3{,}854$ Adaptive Solves)"},
            ],
        },
        {
            "id": "ibc-au-dispersion",
            "category": "audits",
            "tag": "Tables S31–32 · Au",
            "shortTitle": "IBC & Au Dispersion",
            "title": "Planar Leontovich IBC Validation & Au Optical-Constant Dispersion Sensitivity",
            "titleHtml": r"Planar Leontovich IBC Validation &amp; Au Optical-Constant Dispersion Sensitivity",
            "source": "ibc-slab-ladder-summary.tex + au-dispersion-summary.tex",
            "caption": "Table S31 benchmarks the planar Leontovich IBC against pure finite-thickness Au slabs (no glass backing). Table S32 quantifies sensitivity across four Au optical-constant datasets (Olmon-SC, Olmon-TS, McPeak, and Johnson–Christy).",
            "captionHtml": r"<strong>Table S31:</strong> Pure Au slab thickness convergence ladder (no glass backing) benchmarking the planar Leontovich IBC. <strong>Table S32:</strong> Four-dataset Au optical-constant dispersion sensitivity across intrinsic and evaporated datasets.",
            "panels": [
                {**p, "title": "Table S31: Pure Au Slab Thickness Convergence Ladder (No Glass)", "titleHtml": r"Table S31: Pure Au Slab Thickness Convergence Ladder (No Glass)"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "ibc-slab-ladder-summary.tex")
            ] + [
                {**p, "title": "Table S32: Four-Dataset Au Optical-Constant Dispersion Sensitivity", "titleHtml": r"Table S32: Four-Dataset Au Optical-Constant Dispersion Sensitivity"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "au-dispersion-summary.tex")
            ],
        },
        {
            "id": "gap-support-realism",
            "category": "audits",
            "tag": "Tables S33–34 · Supports",
            "shortTitle": "Gap, Supports & Facets",
            "title": "Gap-Height Scaling, Mechanical-Support Controls & Nanofacet Sensitivity",
            "titleHtml": r"Gap-Height Scaling, Mechanical-Support Controls &amp; Nanofacet Sensitivity",
            "source": "gap-and-support-peak-summary.tex + supported-stokes-and-broadband-summary.tex",
            "caption": "Table S33 reports cross-support peak-recovered volumetric Enhancement Efficacy across dielectric nanopedestals, spacers, and facets. Table S34 compares Stokes-integrated broadband EE_V^broad across supported architectures.",
            "captionHtml": r"<strong>Table S33:</strong> Cross-support peak-recovered volumetric Enhancement Efficacy across dielectric nanopedestals, spacers, and nanofacets. <strong>Table S34:</strong> Stokes-integrated broadband $\mathrm{EE}_V^{\text{broad}}$ comparison across supported architectures.",
            "panels": [
                {**p, "title": "Table S33: Cross-Support Peak-Recovered Volumetric Enhancement Efficacy", "titleHtml": r"Table S33: Cross-Support Peak-Recovered Volumetric Enhancement Efficacy"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "gap-and-support-peak-summary.tex")
            ] + [
                {**p, "title": "Table S34: Stokes-Integrated Broadband (EE_V^broad) Under Supports", "titleHtml": r"Table S34: Stokes-Integrated Broadband ($\mathrm{EE}_V^{\text{broad}}$) Under Supports"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "supported-stokes-and-broadband-summary.tex")
            ],
        },
        {
            "id": "oblique-finite-na",
            "category": "audits",
            "tag": "Tables S35–36 · Finite NA",
            "shortTitle": "Oblique & Finite-NA",
            "title": "Oblique-Incidence Angular Acceptance & Finite-NA Collection Summary",
            "titleHtml": r"Oblique-Incidence Angular Acceptance &amp; Finite-NA Collection Summary",
            "source": "oblique-angular-and-na-summary.tex + oblique-stokes-and-broadband-summary.tex",
            "caption": "Table S35 summarizes unpolarized angular half-widths and finite-NA retention. Table S36 details unpolarized Stokes-integrated broadband EE_V^broad across incidence angles and collection apertures.",
            "captionHtml": r"<strong>Table S35:</strong> Unpolarized angular half-widths ($\theta_{50\%}$) and finite-NA retention. <strong>Table S36:</strong> Unpolarized Stokes-integrated broadband $\mathrm{EE}_V^{\text{broad}}$ across incidence angles and collection apertures.",
            "panels": [
                {**p, "title": "Table S35: Unpolarized Angular Half-Widths & Finite-NA Retention", "titleHtml": r"Table S35: Unpolarized Angular Half-Widths &amp; Finite-NA Retention"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "oblique-angular-and-na-summary.tex")
            ] + [
                {**p, "title": "Table S36: Unpolarized Stokes-Integrated Broadband (EE_V^broad)", "titleHtml": r"Table S36: Unpolarized Stokes-Integrated Broadband ($\mathrm{EE}_V^{\text{broad}}$)"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "oblique-stokes-and-broadband-summary.tex")
            ],
        },
        {
            "id": "mirrorless-confocal",
            "category": "audits",
            "tag": "Tables S37–38 · Mirror",
            "shortTitle": "Mirrorless & Confocal",
            "title": "Mirrorless Lattice Controls & Axial Confocal Confinement Summary",
            "titleHtml": r"Mirrorless Lattice Controls &amp; Axial Confocal Confinement Summary",
            "source": "mirrorless-brackets-and-stokes-summary.tex + axial-confinement-and-confocal-summary.tex",
            "caption": "Table S37 contrasts mirror-coupled hexagonal Au NPoM metasurfaces against mirrorless Au-sphere lattice controls. Table S38 quantifies axial confinement quantiles, cumulative shares, and confocal slab-height convergence.",
            "captionHtml": r"<strong>Table S37:</strong> Mirrorless hexagonal Au-sphere lattice benchmarks and mirror-coupling gain. <strong>Table S38:</strong> Axial confinement quantiles, cumulative shares, and outer-slab field contributions.",
            "panels": [
                {**p, "title": f"Table S37 — {p['title']}" if p.get("title") else "Table S37: Mirrorless Lattice Benchmarks & Stokes Gain",
                 "titleHtml": f"Table S37 &mdash; {p['titleHtml']}" if p.get("titleHtml") else r"Table S37: Mirrorless Lattice Benchmarks &amp; Stokes Gain"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "mirrorless-brackets-and-stokes-summary.tex")
            ] + [
                {**p, "title": "Table S38: Axial Confinement Quantiles & Confocal Slab Shares", "titleHtml": r"Table S38: Axial Confinement Quantiles &amp; Confocal Slab Shares"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "axial-confinement-and-confocal-summary.tex")
            ],
        },
        {
            "id": "polarization-anisotropic",
            "category": "audits",
            "tag": "Tables S39–40 · Tensors",
            "shortTitle": "C₆ Pol. & Raman Tensors",
            "title": "Continuous C₆ Polarization Stability & Anisotropic Raman Tensor Summary",
            "titleHtml": r"Continuous $C_6$ Polarization Stability &amp; Anisotropic Raman Tensor Summary",
            "source": "polarization-symmetry-and-circular-summary.tex + anisotropic-raman-tensor-summary.tex",
            "caption": "Table S39 verifies continuous C_6 azimuthal stability, direct cross-polarization, and circular excitation. Table S40 compares broadband unpolarized volumetric and surface Enhancement Efficacy across anisotropic Raman tensors.",
            "captionHtml": r"<strong>Table S39:</strong> Continuous $C_6$ azimuthal stability, direct cross-polarization, and circular excitation. <strong>Table S40:</strong> Broadband unpolarized volumetric and surface Enhancement Efficacy across anisotropic Raman tensors.",
            "panels": [
                {**p, "title": f"Table S39 — {p['title']}" if p.get("title") else "Table S39: C₆ Azimuthal Stability, Cross-Pol. & Circular Excitation",
                 "titleHtml": f"Table S39 &mdash; {p['titleHtml']}" if p.get("titleHtml") else r"Table S39: $C_6$ Azimuthal Stability, Cross-Pol.\ &amp; Circular Excitation"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "polarization-symmetry-and-circular-summary.tex")
            ] + [
                {**p, "title": f"Table S40 — {p['title']}" if p.get("title") else "Table S40: Anisotropic Raman Tensor Broadband Summary",
                 "titleHtml": f"Table S40 &mdash; {p['titleHtml']}" if p.get("titleHtml") else r"Table S40: Anisotropic Raman Tensor Broadband Summary"}
                for p in parse_latex_tabular_panels(TABLES_TEX_DIR / "anisotropic-raman-tensor-summary.tex")
            ],
        },
        {
            "id": "validation-synthesis",
            "tag": "Table S · Synthesis",
            "category": "audits",
            "shortTitle": "Validation Synthesis",
            "title": "Consolidated Numerical & Physical Validation Synthesis",
            "titleHtml": r"Consolidated Numerical &amp; Physical Validation Synthesis (Supplementary Note 5)",
            "source": "S05.tex (tab-si-validation-synthesis)",
            "caption": "End-to-end summary of every numerical convergence, solver parity, non-factorizability, IBC/Au dispersion, support realism, finite-NA, mirrorless/confocal, and polarization/tensor verification audit.",
            "captionHtml": r"End-to-end summary of every numerical convergence, solver parity, non-factorizability, IBC/Au dispersion, support realism, finite-NA, mirrorless/confocal, and polarization/tensor verification audit.",
            "panels": parse_labeled_table(ms_sec / "S05.tex", "tab-si-validation-synthesis"),
        },
    ]

    # Validate zero empty panels and zero leftover raw \thdr / \tiny / \textdegree
    for t in tables:
        if not t["panels"]:
            raise RuntimeError(f"Table '{t['id']}' parsed 0 panels!")
        for p in t["panels"]:
            if not p["rows"]:
                raise RuntimeError(f"Table '{t['id']}' panel '{p['title']}' has 0 rows!")
            for r in p["rows"]:
                for c in r:
                    if r"\thdr" in c["html"] or r"\tiny" in c["html"] or r"\textdegree" in c["html"] or r"\autocite" in c["html"]:
                        raise RuntimeError(f"Leftover raw macro in table '{t['id']}': {c['html'][:80]}")

    return {
        "categories": [
            {"id": "core", "label": "Main & Core Benchmarks"},
            {"id": "optima", "label": "Modal Optima & Regret Matrices"},
            {"id": "audits", "label": "Numerical & Physical Realism Audits"},
        ],
        "tables": tables,
    }


def main() -> int:
    print("[1/6] Mirroring figure & table generation scripts into code/ ...")
    code_cnt, code_mb = mirror_code_tree()
    print(f"      Copied {code_cnt} script files ({code_mb:.2f} MB)")

    print("[2/6] Syncing OKHSL palette.css ...")
    palette_src = WP_ROOT / "Codebase" / "ASSTEROID" / "docs" / "palette.css"
    (DOCS_DIR / "styles").mkdir(parents=True, exist_ok=True)
    shutil.copy2(palette_src, DOCS_DIR / "styles" / "palette.css")

    print("[3/6] Copying Movies S1-S4 ...")
    movies_out = DOCS_DIR / "assets" / "movies"
    movies_out.mkdir(parents=True, exist_ok=True)
    movies_catalog = []
    for mv in MOVIE_MAP:
        dst = movies_out / mv["dstName"]
        shutil.copy2(mv["src"], dst)
        size_mb = dst.stat().st_size / (1024 * 1024)
        movies_catalog.append({
            "id": mv["id"],
            "num": mv["num"],
            "metric": mv["metric"],
            "title": mv["title"],
            "titleHtml": mv["titleHtml"],
            "file": f"assets/movies/{mv['dstName']}",
            "sizeMb": round(size_mb, 2),
            "description": mv["description"],
            "descriptionHtml": mv["descriptionHtml"],
            "sweep": MOVIE_SWEEP_META,
            "gasMarkers": GAS_MOVIE_MARKERS,
        })
        print(f"      {mv['dstName']} ({size_mb:.2f} MB)")

    print("[4/6] Syncing 70 vector 2D visuals (69 light + dark transparent PDFs + 1 SVG) ...")
    fig_out = DOCS_DIR / "assets" / "figures"
    fig_dark_out = fig_out / "dark"
    fig_out.mkdir(parents=True, exist_ok=True)
    fig_dark_out.mkdir(parents=True, exist_ok=True)
    for old in fig_out.glob("*"):
        if old.is_file():
            old.unlink()
    for old in fig_dark_out.glob("*"):
        if old.is_file():
            old.unlink()
    ensure_toc_hero_webp(fig_out, fig_dark_out)

    all_figs: list[dict] = []
    all_figs.extend(parse_figures_from_tex(WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections" / "03_methods.tex", "main", "Main Text (1–6)", 1))
    all_figs.extend(parse_figures_from_tex(WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections" / "04_results.tex", "main", "Main Text (1–6)", 2))
    s02 = parse_figures_from_tex(WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections" / "S02.tex", "si", "SI Methods & Surrogate (S1–S4)", 1)
    all_figs.extend(s02)
    s04 = parse_figures_from_tex(WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections" / "S04.tex", "si", "SI Modal & Metric Atlas (S5–S31)", len(s02) + 1)
    all_figs.extend(s04)
    s05 = parse_figures_from_tex(WP_ROOT / "Deliverables" / "Manuscript" / "src" / "sections" / "S05.tex", "si", "SI Numerical & Realism Validation (S32–S39)", len(s02) + len(s04) + 1)
    all_figs.extend(s05)

    toc_entry = {
        "id": "toc-graphic",
        "tag": "TOC",
        "order": 0,
        "kind": "toc",
        "group": "Main Text (1–6)",
        "stem": "toc-graphic",
        "title": "Table of Contents Graphic",
        "caption": "Visual overview contrasting single-wavelength design proxies against spatially and spectrally aware Raman Enhancement Efficacy across hexagonal Au NPoM metasurfaces.",
        "captionHtml": r"Visual overview contrasting single-wavelength design proxies against spatially and spectrally aware <strong>Raman Enhancement Efficacy</strong> across hexagonal Au NPoM metasurfaces.",
        "scriptPkg": "toc-graphic",
        "sourceTex": "main.tex",
        "mediaFile": "toc-graphic.pdf",
    }
    all_figs.insert(0, toc_entry)

    fig_by_stem: dict[str, dict] = {}
    fig_bytes = 0
    for fig in all_figs:
        rel_img, sz, fmt = render_web_image(fig["stem"], fig_out, prefer_svg=False)
        rel_dark, sz_dark = render_dark_web_image(fig["stem"], fig_dark_out, prefer_svg=False)
        fig["image"] = rel_img
        if rel_dark:
            fig["darkImage"] = rel_dark
            fig_bytes += sz_dark
        fig["format"] = fmt
        fig["sizeKb"] = round(sz / 1024, 1)
        fig_bytes += sz
        fig_by_stem[fig["stem"]] = fig

    nf_coords = read_nearfield_coords()

    # Sync the 25 additional visuals (1 SVG + 24 PDFs)
    extra_visuals: list[dict] = []

    # 1. Clean SVG schematic for Fig. 1
    rel_svg, sz_svg, fmt_svg = render_web_image("npom-unit-cell", fig_out, prefer_svg=True)
    rel_svg_dark, sz_svg_dark = render_dark_web_image("npom-unit-cell", fig_dark_out, prefer_svg=True)
    fig_bytes += sz_svg + sz_svg_dark
    extra_visuals.append({
        "stem": "npom-unit-cell",
        "tag": "Schematic · SVG",
        "title": "Hexagonal Au NPoM Unit-Cell Vector Schematic",
        "caption": "Scalable vector schematic of the periodic hexagonal gold nanoparticle-on-mirror (Au NPoM) unit cell defining lattice period P, nanoparticle diameter D, spacer gap h_gap = 5 nm, and analyte-accessible surface and volumetric domains.",
        "captionHtml": r"Scalable vector schematic of the periodic hexagonal gold nanoparticle-on-mirror (Au NPoM) unit cell defining lattice period $P$, nanoparticle diameter $D = 2r$, spacer gap $h_{\text{gap}} = 5\,\mathrm{nm}$, and analyte-accessible surface ($\Omega_S$) and volumetric ($\Omega_V$) domains.",
        "image": rel_svg,
        **({"darkImage": rel_svg_dark} if rel_svg_dark else {}),
        "format": fmt_svg,
        "sizeKb": round(sz_svg / 1024, 1),
        "scriptPkg": "npom-unit-cell",
    })

    # 2. 11 individual laser-line 2D near-fields
    for slug, label, m_order, note in BASIN_INFO:
        stem = f"nearfield-2d-{slug}"
        rel_img, sz, fmt = render_web_image(stem, fig_out)
        rel_dark, sz_dark = render_dark_web_image(stem, fig_dark_out)
        fig_bytes += sz + sz_dark
        c = nf_coords.get(slug, {})
        cap_plain = f"2D cross-sectional laser-line near-field distribution (λ_L = 785 nm) for modal basin {label}: {note}. Optimal geometry P = {c.get('periodNm')} nm, D = {c.get('diameterNm')} nm (P̃_L = {c.get('pTildeL')}, φ = {c.get('phi')})."
        cap_html = (
            rf"2D cross-sectional laser-line near-field distribution ($\lambda_L = 785\,\mathrm{{nm}}$) for modal basin <strong>{label}</strong>: {note}. "
            rf"Optimal geometry: $P = {c.get('periodNm')}\,\mathrm{{nm}}$, $D = {c.get('diameterNm')}\,\mathrm{{nm}}$ ($\tilde{{P}}_L = {c.get('pTildeL')}$, $\phi = {c.get('phi')}$)."
        )
        extra_visuals.append({
            "stem": stem,
            "tag": f"Basin {label} · 2D",
            "title": f"Laser-Line 2D Near-Field — Basin {label}",
            "caption": cap_plain,
            "captionHtml": cap_html,
            "image": rel_img,
            **({"darkImage": rel_dark} if rel_dark else {}),
            "format": fmt,
            "sizeKb": round(sz / 1024, 1),
            "scriptPkg": "nearfield-2d",
            "basinSlug": slug,
            "diffractionOrder": m_order,
            "coords": c,
        })

    # 3. 2 extra near-field diagnostics
    for stem, tag, title, cap_p, cap_h in [
        (
            "nearfield-2d-4metric-comparison",
            "Diagnostic · 2D",
            "Four-Metric Optimal Near-Field Comparison",
            "Side-by-side comparison of the near-field mode profiles selected by four distinct optimization objectives (Abs^L, EF_max^L, EE_V^L, and EE_V^broad).",
            r"Side-by-side comparison of the near-field mode profiles selected by four distinct optimization objectives ($\mathrm{Abs}^L$, $\mathrm{EF}_{\max}^L$, $\mathrm{EE}_V^L$, and $\mathrm{EE}_V^{\text{broad}}$).",
        ),
        (
            "nearfield-2d-23-reciprocity",
            "Audit · Reciprocity",
            "Basin 2|3 Lorentz Reciprocity Verification",
            "Direct 2D spatial verification of Lorentz reciprocity between forward scattering excitation and reciprocal dipole emission fields for the flagship double-resonant basin 2|3.",
            r"Direct 2D spatial verification of Lorentz reciprocity between forward excitation $\widetilde{\mathbf{E}}_L(\mathbf{r})$ and reciprocal emission $\widetilde{\mathbf{E}}_R^{\mathrm{rec}}(\mathbf{r})$ fields for flagship double-resonant basin <strong>2|3</strong>.",
        ),
    ]:
        rel_img, sz, fmt = render_web_image(stem, fig_out)
        rel_dark, sz_dark = render_dark_web_image(stem, fig_dark_out)
        fig_bytes += sz + sz_dark
        extra_visuals.append({
            "stem": stem,
            "tag": tag,
            "title": title,
            "caption": cap_p,
            "captionHtml": cap_h,
            "image": rel_img,
            **({"darkImage": rel_dark} if rel_dark else {}),
            "format": fmt,
            "sizeKb": round(sz / 1024, 1),
            "scriptPkg": "nearfield-2d",
        })

    # 4. 9 individual gas spectra
    for g in GASES:
        stem = f"analyte-{g['slug']}-spectrum"
        rel_img, sz, fmt = render_web_image(stem, fig_out)
        rel_dark, sz_dark = render_dark_web_image(stem, fig_dark_out)
        fig_bytes += sz + sz_dark
        extra_visuals.append({
            "stem": stem,
            "tag": f"{g['label']} · {g['shift']} cm⁻¹",
            "title": f"{g['label']} Spontaneous Raman Weighting Spectrum",
            "caption": f"Normalized spontaneous Raman differential cross-section weighting spectrum for {g['label']} (dominant band Δν̃_0 = {g['shift']} cm⁻¹): {g['note']}.",
            "captionHtml": rf"Normalized spontaneous Raman differential cross-section weighting spectrum $\mathcal{{W}}_{{\text{{spec}}}}(\Delta\widetilde{{\nu}})$ for ${g['math']}$ (dominant band $\Delta\widetilde{{\nu}}_0 = {g['shift']}\,\mathrm{{cm}}^{{-1}}$): {g['note']}.",
            "image": rel_img,
            **({"darkImage": rel_dark} if rel_dark else {}),
            "format": fmt,
            "sizeKb": round(sz / 1024, 1),
            "scriptPkg": "analytes-spectra",
            "gasSlug": g["slug"],
        })

    # 5. 2 dispersion analysis figures from metric-landscapes-3d/out
    for stem, tag, title, cap_p, cap_h in [
        (
            "modal-dispersion-trajectories",
            "Dispersion · 2D",
            "Modal Dispersion Trajectories Across Dual Frames",
            "Analytical dispersion trajectories tracking resonant mode migration across wavelength and Raman shift in both Static Laser (F_L) and Co-Moving Scattering (F_R) frames.",
            r"Analytical dispersion trajectories tracking resonant mode migration across $\lambda_R$ and $\Delta\widetilde{\nu}$ in both Static Laser ($\mathcal{F}_L$) and Co-Moving Scattering ($\mathcal{F}_R$) frames.",
        ),
        (
            "dimensionless-dispersion-prototype",
            "Prototype · 2D",
            "Dimensionless Dispersion Prototype",
            "Prototype mapping of constant-particle-size (D̃_L, D̃_R) hyperbolas and Rayleigh-anomaly cutoffs (RA_L, RA_R = 2/√3) governing modal dispersion.",
            r"Prototype mapping of constant-particle-size ($\tilde{D}_L$, $\tilde{D}_R$) hyperbolas and Rayleigh-anomaly cutoffs ($\mathrm{RA}_L, \mathrm{RA}_R = 2/\sqrt{3}$) governing modal dispersion.",
        ),
    ]:
        rel_img, sz, fmt = render_web_image(stem, fig_out)
        rel_dark, sz_dark = render_dark_web_image(stem, fig_dark_out)
        fig_bytes += sz + sz_dark
        extra_visuals.append({
            "stem": stem,
            "tag": tag,
            "title": title,
            "caption": cap_p,
            "captionHtml": cap_h,
            "image": rel_img,
            **({"darkImage": rel_dark} if rel_dark else {}),
            "image": rel_img,
            "format": fmt,
            "sizeKb": round(sz / 1024, 1),
            "scriptPkg": "metric-landscapes-3d",
        })

    extra_by_stem = {e["stem"]: e for e in extra_visuals}
    total_2d = len(all_figs) + len(extra_visuals)
    print(f"      Synced {total_2d} 2D visuals ({len(all_figs)} manuscript + {len(extra_visuals)} extra, {fig_bytes / (1024 * 1024):.2f} MB)")

    print("[5/6] Building unified catalog.json (including 18-entry studio taxonomy) ...")
    models_manifest_path = DOCS_DIR / "data" / "models_manifest.json"
    if not models_manifest_path.exists():
        raise FileNotFoundError(f"Run compress_glbs.mjs first! Missing: {models_manifest_path}")
    models_manifest = json.loads(models_manifest_path.read_text(encoding="utf-8"))
    model_by_id = {m["id"]: m for m in models_manifest["models"]}

    nearfield_models = []
    for slug, label, m_order, note in BASIN_INFO:
        mid = f"nearfield-3d-{slug}"
        mm = model_by_id[mid]
        c = nf_coords.get(slug, {})
        nearfield_models.append({
            "id": mid,
            "slug": slug,
            "label": label,
            "diffractionOrder": m_order,
            "note": note,
            "file": mm["file"],
            "sizeMb": mm["dstMb"],
            "srcMb": mm["srcMb"],
            "savedPct": mm["savedPct"],
            "captionHtml": (
                rf"Refined-mesh COMSOL~6.4 3D volumetric near-field modal profile for basin <strong>{label}</strong> ({note}). "
                rf"Optimal laser-line geometry: $P = {c.get('periodNm')}\,\mathrm{{nm}}$, $D = {c.get('diameterNm')}\,\mathrm{{nm}}$, "
                rf"$\tilde{{P}}_L = {c.get('pTildeL')}$, $\phi = {c.get('phi')}$."
            ),
            "caption": f"Refined-mesh 3D near-field modal profile for basin {label} ({note}). P = {c.get('periodNm')} nm, D = {c.get('diameterNm')} nm, P̃_L = {c.get('pTildeL')}, φ = {c.get('phi')}.",
            **c,
        })

    landscape_labels = {
        "Abs": ("Abs(λ_R)", r"$\mathrm{Abs}(\lambda_R)$", "Single-frequency absorptance (%)", "Movie_S1"),
        "E4_max": ("E⁴_max(λ_R)", r"$E^4_{\max}(\lambda_R)$", "Single-frequency local hotspot peak", "Movie_S2"),
        "EE_V": ("EE_V(Δν̃)", r"$\mathrm{EE}_V(\Delta\widetilde{\nu})$", "Volumetric Spectral Enhancement Efficacy", "Movie_S3"),
        "EE_S": ("EE_S(Δν̃)", r"$\mathrm{EE}_S(\Delta\widetilde{\nu})$", "Surface Spectral Enhancement Efficacy", "Movie_S4"),
    }
    landscape_models = []
    for metric in ("Abs", "E4_max", "EE_V", "EE_S"):
        disp, disp_html, desc, mv_id = landscape_labels[metric]
        for frame in ("static", "comoving"):
            mid = f"{metric}_{frame}"
            mm = model_by_id[mid]
            flabel = "Static Laser Frame F_L" if frame == "static" else "Co-Moving Scattering Frame F_R"
            flabel_html = r"Static Laser Frame $\mathcal{F}_L = (\tilde{P}_L, \phi)$" if frame == "static" else r"Co-Moving Scattering Frame $\mathcal{F}_R = (\tilde{P}_R, \phi)$"
            landscape_models.append({
                "id": mid,
                "metric": metric,
                "frame": frame,
                "frameLabel": flabel,
                "frameLabelHtml": flabel_html,
                "displayMetric": disp,
                "displayMetricHtml": disp_html,
                "description": desc,
                "movieId": mv_id,
                "file": mm["file"],
                "sizeMb": mm["dstMb"],
                "srcMb": mm["srcMb"],
                "savedPct": mm["savedPct"],
                "caption": f"3D iso-value spectral-dispersion point cloud for {disp} in the {flabel}. {desc}. Switch coordinate frames to observe ridge stationarity with camera orientation preserved.",
                "captionHtml": rf"3D iso-value spectral-dispersion point cloud for {disp_html} plotted in the {flabel_html}. {desc}. Switching frames preserves your camera angle to reveal ridge stationarity vs.\ Stokes drift.",
            })

    # Helper to construct a 2D studio variation cleanly
    def v_from_fig(stem: str, var_id: str | None = None, label: str | None = None, var_group: str = "", links: list[dict] | None = None, extra_meta: list[str] | None = None) -> dict:
        f = fig_by_stem.get(stem) or extra_by_stem[stem]
        return {
            "id": var_id or stem,
            "label": label or f["tag"],
            "varGroup": var_group,
            "mediaType": "image",
            "format": f.get("format", "webp"),
            "src": f["image"],
            **({"darkSrc": f["darkImage"]} if f.get("darkImage") else {}),
            "tag": f["tag"],
            "title": f["title"],
            "caption": f["caption"],
            "captionHtml": f.get("captionHtml") or f["caption"],
            "scriptPkg": f["scriptPkg"],
            "meta": extra_meta or ([f"Format: {f.get('format','webp').upper()}"] if "sourceTex" not in f else []),
            "links": links or [],
        }

    # Build 18-entry Studio taxonomy across 4 sidebar groups
    basin_two_wl_slugs = {"11", "12m", "12p", "13m", "13p", "22", "23", "24", "25"}

    nf2d_vars = [
        v_from_fig("nearfield-2d-combined", label="S5 Combined", var_group="Overview",
                   links=[{"label": "Open 3D Basins", "entry": "series-nearfield-3d", "var": "nearfield-3d-23"}]),
        v_from_fig("nearfield-2d-4metric-comparison", label="4-Metric Comp.", var_group="Overview",
                   links=[{"label": "See Fig. 3 Proxies", "entry": "fig-3", "var": "metric-landscapes-proxies-dual-frame"}]),
        v_from_fig("nearfield-2d-23-reciprocity", label="2|3 Reciprocity", var_group="Overview",
                   links=[{"label": "Basin 2|3 in 3D", "entry": "series-nearfield-3d", "var": "nearfield-3d-23"},
                          {"label": "Two-WL 2|3 (S12)", "entry": "series-twowl", "var": "nearfield-2d-twowl-23"}]),
    ]
    for slug, label, m_order, _ in BASIN_INFO:
        c = nf_coords.get(slug, {})
        links = [{"label": f"Basin {label} in 3D", "entry": "series-nearfield-3d", "var": f"nearfield-3d-{slug}"}]
        if slug in basin_two_wl_slugs:
            links.append({"label": f"Two-WL {label}", "entry": "series-twowl", "var": f"nearfield-2d-twowl-{slug}"})
        links.append({"label": "Basin Optima Table", "href": "tables.html#table=basin-optima-summary"})
        nf2d_vars.append(v_from_fig(
            f"nearfield-2d-{slug}",
            label=label,
            var_group=f"m = {m_order}",
            links=links,
            extra_meta=[f"P = {c.get('periodNm')} nm", f"D = {c.get('diameterNm')} nm", f"P̃_L = {c.get('pTildeL')}", f"φ = {c.get('phi')}"],
        ))

    twowl_vars = []
    for slug, label, m_order, _ in BASIN_INFO:
        if slug not in basin_two_wl_slugs:
            continue
        stem = f"nearfield-2d-twowl-{slug}"
        twowl_vars.append(v_from_fig(
            stem,
            label=label,
            var_group=f"m = {m_order}",
            links=[
                {"label": f"Basin {label} in 3D", "entry": "series-nearfield-3d", "var": f"nearfield-3d-{slug}"},
                {"label": f"Laser-Line 2D ({label})", "entry": "series-nearfield-2d", "var": f"nearfield-2d-{slug}"},
            ],
        ))

    landscape_vars = [
        v_from_fig("metric-landscapes-combined", label="S16 Combined", var_group="Overview",
                   links=[{"label": "Movie S3 (EE_V)", "entry": "series-movies", "var": "Movie_S3"}]),
        v_from_fig("metric-landscapes-surface", label="S15 Surface EE_S", var_group="Overview",
                   links=[{"label": "Movie S4 (EE_S)", "entry": "series-movies", "var": "Movie_S4"}]),
        v_from_fig("metric-landscapes-abs-laser", label="S17 Absᴸ", var_group="Proxies & Broadband",
                   links=[{"label": "Movie S1 (Abs)", "entry": "series-movies", "var": "Movie_S1"}]),
        v_from_fig("metric-landscapes-ee-v-laser", label="S18 EE_Vᴸ", var_group="Proxies & Broadband",
                   links=[{"label": "Movie S3 (0 cm⁻¹)", "entry": "series-movies", "var": "Movie_S3", "shift": 0}]),
        v_from_fig("metric-landscapes-ee-v-broad", label="S19 EE_Vᵇʳᵒᵃᵈ", var_group="Proxies & Broadband",
                   links=[{"label": "Movie S3 (EE_V)", "entry": "series-movies", "var": "Movie_S3"},
                          {"label": "3D EE_V Volume", "entry": "series-landscapes-3d", "var": "EE_V_comoving"}]),
    ]
    for g in GASES:
        stem = f"metric-landscapes-ee-v-{g['slug']}"
        landscape_vars.append(v_from_fig(
            stem,
            label=f"{g['label']} ({g['shift']})",
            var_group="9 Gas Analytes (cm⁻¹)",
            links=[
                {"label": f"Jump Movie S3 → {g['label']} ({g['shift']} cm⁻¹)", "entry": "series-movies", "var": "Movie_S3", "shift": g["shift"]},
                {"label": f"{g['label']} Raman Spectrum", "entry": "series-analytes", "var": f"analyte-{g['slug']}-spectrum"},
            ],
        ))

    analyte_vars = [
        v_from_fig("analytes-spectra-combined", label="S2 All 9 Gases", var_group="Overview",
                   links=[{"label": "Fig. 4 Selected Analytes", "entry": "fig-4", "var": "metric-landscapes-analytes-selected"}]),
    ]
    for g in GASES:
        analyte_vars.append(v_from_fig(
            f"analyte-{g['slug']}-spectrum",
            label=f"{g['label']} ({g['shift']})",
            var_group="Individual Gases (cm⁻¹)",
            links=[
                {"label": f"EE_V^{g['label']} Landscape", "entry": "series-landscapes", "var": f"metric-landscapes-ee-v-{g['slug']}"},
                {"label": f"Jump Movie S3 → {g['shift']} cm⁻¹", "entry": "series-movies", "var": "Movie_S3", "shift": g["shift"]},
            ],
            extra_meta=[f"Dominant band: Δν̃_0 = {g['shift']} cm⁻¹", f"λ_R = {shift_to_movie_marker(g)['lambdaRNm']} nm"],
        ))

    nf3d_vars = []
    for m in nearfield_models:
        slug = m["slug"]
        links = [{"label": f"Laser-Line 2D ({m['label']})", "entry": "series-nearfield-2d", "var": f"nearfield-2d-{slug}"}]
        if slug in basin_two_wl_slugs:
            links.append({"label": f"Two-WL 2D ({m['label']})", "entry": "series-twowl", "var": f"nearfield-2d-twowl-{slug}"})
        links.append({"label": "165 Optima Table", "href": "tables.html#table=optima-165-explorer"})
        nf3d_vars.append({
            "id": m["id"],
            "label": m["label"],
            "varGroup": f"m = {m['diffractionOrder']}",
            "mediaType": "glb-nearfield",
            "src": m["file"],
            "tag": f"Basin {m['label']} · 3D",
            "title": f"3D Near-Field Modal Profile — Basin {m['label']}",
            "caption": m["caption"],
            "captionHtml": m["captionHtml"],
            "scriptPkg": "nearfield-3d",
            "sizeMb": m["sizeMb"],
            "srcMb": m["srcMb"],
            "savedPct": m["savedPct"],
            "basinSlug": slug,
            "meta": [f"P = {m.get('periodNm')} nm", f"D = {m.get('diameterNm')} nm", f"P̃_L = {m.get('pTildeL')}", f"φ = {m.get('phi')}"],
            "links": links,
        })

    ls3d_vars = []
    for m in landscape_models:
        ls3d_vars.append({
            "id": m["id"],
            "label": f"{m['displayMetric']} · {'F_L' if m['frame']=='static' else 'F_R'}",
            "metric": m["metric"],
            "frame": m["frame"],
            "mediaType": "glb-landscape",
            "src": m["file"],
            "tag": f"3D · {'Static F_L' if m['frame']=='static' else 'Co-Moving F_R'}",
            "title": f"{m['displayMetric']} — {m['frameLabel']}",
            "caption": m["caption"],
            "captionHtml": m["captionHtml"],
            "scriptPkg": "metric-landscapes-3d",
            "sizeMb": m["sizeMb"],
            "srcMb": m["srcMb"],
            "savedPct": m["savedPct"],
            "meta": [m["frameLabel"]],
            "links": [
                {"label": f"Watch {m['movieId'].replace('_', ' ')}", "entry": "series-movies", "var": m["movieId"]},
                {"label": "Dual-Frame Equations", "href": "theory.html#mod=dual-frame"},
            ],
        })
    # Append 2 analytical 2D dispersion reference figures
    ls3d_vars.append(v_from_fig("modal-dispersion-trajectories", label="Dispersion Curves (2D)", var_group="2D Analytical References",
                                links=[{"label": "Dual-Frame Kinematics", "href": "theory.html#mod=dual-frame"}]))
    ls3d_vars.append(v_from_fig("dimensionless-dispersion-prototype", label="Dimensionless Prototype (2D)", var_group="2D Analytical References",
                                links=[{"label": "Dual-Frame Kinematics", "href": "theory.html#mod=dual-frame"}]))

    movie_vars = []
    for mv in movies_catalog:
        movie_vars.append({
            "id": mv["id"],
            "label": f"{mv['num']}: {mv['metric']}",
            "metric": mv["metric"],
            "mediaType": "video",
            "src": mv["file"],
            "tag": f"{mv['num']} · MP4",
            "title": mv["title"],
            "caption": mv["description"],
            "captionHtml": mv["descriptionHtml"],
            "scriptPkg": "metric-landscape-slices",
            "sweep": mv["sweep"],
            "gasMarkers": mv["gasMarkers"],
            "meta": [f"Full-HD 1080p · {mv['sweep']['fps']} fps", f"λ_R = 785–1200 nm"],
            "links": [
                {"label": f"Open 3D {mv['metric']} Volume", "entry": "series-landscapes-3d", "var": f"{mv['metric']}_comoving"},
                {"label": "Dual-Frame Correlations Table", "href": "tables.html#table=spectral-frame-correlations"},
            ],
        })

    studio = [
        # Group 1: Main Manuscript Figures (7)
        {"id": "toc", "group": "main", "badge": "TOC", "title": "Table of Contents Graphic", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("toc-graphic", label="TOC Graphic")]},
        {"id": "fig-1", "group": "main", "badge": "Fig. 1", "title": "Unit Cell & Reciprocal EF", "modes": ["static"], "comparable": False,
         "variations": [
             v_from_fig("unitcell-nearfield-ef", label="Full Fig. 1 (Unit Cell + EF)", links=[{"label": "Spatial Integration Formulas", "href": "theory.html#mod=spatial-kappa"}]),
             v_from_fig("npom-unit-cell", label="Vector Schematic (SVG)", links=[{"label": "Spatial Integration Formulas", "href": "theory.html#mod=spatial-kappa"}]),
         ]},
        {"id": "fig-2", "group": "main", "badge": "Fig. 2", "title": "Metrology Distributions", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("metric-metrology-distributions", label="Fig. 2", links=[{"label": "Table 1 Summary", "href": "tables.html#table=manuscript-metrics-summary"}])]},
        {"id": "fig-3", "group": "main", "badge": "Fig. 3", "title": "Proxies Dual-Frame Atlas", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("metric-landscapes-proxies-dual-frame", label="Fig. 3", links=[{"label": "Dual-Frame Correlations Table", "href": "tables.html#table=spectral-frame-correlations"}, {"label": "Watch Movie S3 (EE_V)", "entry": "series-movies", "var": "Movie_S3"}])]},
        {"id": "fig-4", "group": "main", "badge": "Fig. 4", "title": "Selected Analyte Landscapes", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("metric-landscapes-analytes-selected", label="Fig. 4", links=[{"label": "All 9 Gas Portraits (S20–S28)", "entry": "series-landscapes", "var": "metric-landscapes-ee-v-sf6"}])]},
        {"id": "fig-5", "group": "main", "badge": "Fig. 5", "title": "Optima Spectra Summary", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("optima-spectra-summary", label="Fig. 5", links=[{"label": "165 Optima Explorer Table", "href": "tables.html#table=optima-165-explorer"}])]},
        {"id": "fig-6", "group": "main", "badge": "Fig. 6", "title": "Ranking & Regret Matrix", "modes": ["static"], "comparable": False,
         "variations": [v_from_fig("metric-ranking-matrix", label="Fig. 6", links=[{"label": "Global Proxy Regret Table", "href": "tables.html#table=global-cross-metric-regret"}, {"label": "Basin Optima Table", "href": "tables.html#table=basin-optima-summary"}])]},

        # Group 2: 2D Figure Series (4)
        {"id": "series-landscapes", "group": "series", "badge": "14", "title": "Metric Landscapes Atlas", "modes": ["static"], "comparable": True, "variations": landscape_vars},
        {"id": "series-nearfield-2d", "group": "series", "badge": "14", "title": "2D Near-Field Modal Atlas", "modes": ["static"], "comparable": True, "variations": nf2d_vars},
        {"id": "series-twowl", "group": "series", "badge": "9", "title": "Two-Wavelength Near-Fields", "modes": ["static"], "comparable": True, "variations": twowl_vars},
        {"id": "series-analytes", "group": "series", "badge": "10", "title": "Spontaneous Raman Gas Spectra", "modes": ["static"], "comparable": True, "variations": analyte_vars},

        # Group 3: 3D Models & Spectral Movies (3)
        {"id": "series-nearfield-3d", "group": "interactive3d", "badge": "11 GLB", "title": "3D Near-Field Basins", "modes": ["static"], "comparable": False, "variations": nf3d_vars},
        {"id": "series-landscapes-3d", "group": "interactive3d", "badge": "8 GLB + 2", "title": "3D Metric Landscapes", "modes": ["static"], "comparable": False, "variations": ls3d_vars},
        {"id": "series-movies", "group": "interactive3d", "badge": "4 MP4", "title": "Dual-Frame Spectral Movies", "modes": ["static"], "comparable": False, "variations": movie_vars},

        # Group 4: Methods & Verification Audits (4)
        {"id": "series-surrogate", "group": "audits", "badge": "S1,3,4", "title": "Surrogate & Sampling Pipeline", "modes": ["static"], "comparable": False,
         "variations": [
             v_from_fig("adaptive-sampling-vs-surrogate", label="S1 Adaptive Sampling"),
             v_from_fig("surrogate-architecture", label="S3 Architecture"),
             v_from_fig("surrogate-training-and-performance", label="S4 Training & Perf."),
         ]},
        {"id": "series-physics-audits", "group": "audits", "badge": "S29–31", "title": "Tolerance & Physics Audits", "modes": ["static"], "comparable": False,
         "variations": [
             v_from_fig("fabrication-tolerance-audit", label="S29 Fabrication Tolerance",
                        links=[{"label": "Fabrication Tolerance Table (S20)", "href": "tables.html#table=fabrication-tolerance-baseline"}]),
             v_from_fig("adaptive-spectral-fem-audit", label="S30 Adaptive Spectral FEM"),
             v_from_fig("field-physics-audit", label="S31 Field Physics Audit"),
         ]},
        {"id": "series-numerical", "group": "audits", "badge": "S32–34", "title": "Numerical & Reciprocity Audits", "modes": ["static"], "comparable": False,
         "variations": [
             v_from_fig("sim-repeatability", label="S32 Repeatability"),
             v_from_fig("comsol-convergence-audit", label="S33 COMSOL Convergence"),
             v_from_fig("pointwise-nonfactorizability-audit", label="S34 Non-Factorizability",
                        links=[{"label": "Non-Factorizability Table", "href": "tables.html#table=verification-audits"}]),
         ]},
        {"id": "series-realism", "group": "audits", "badge": "S35–39", "title": "Physical Realism & Optics Audits", "modes": ["static"], "comparable": False,
         "variations": [
             v_from_fig("ibc-film-and-au-dispersion-audit", label="S35 IBC & Au Dispersion",
                        links=[{"label": "IBC & Au Dispersion Table", "href": "tables.html#table=ibc-au-dispersion"}]),
             v_from_fig("gap-and-support-realism-audit", label="S36 Gap, Supports & Facets",
                        links=[{"label": "Gap & Supports Table", "href": "tables.html#table=gap-support-realism"}]),
             v_from_fig("oblique-finite-na-audit", label="S37 Oblique & Finite-NA",
                        links=[{"label": "Oblique & Finite-NA Table", "href": "tables.html#table=oblique-finite-na"}]),
             v_from_fig("mirrorless-and-axial-confocal-audit", label="S38 Mirrorless & Confocal",
                        links=[{"label": "Mirrorless & Confocal Table", "href": "tables.html#table=mirrorless-confocal"}]),
             v_from_fig("polarization-crosspol-anisotropic-audit", label="S39 C₆ Pol. & Anisotropic Tensors",
                        links=[{"label": "C₆ Pol. & Tensors Table", "href": "tables.html#table=polarization-anisotropic"}]),
         ]},
    ]

    catalog = {
        "paper": {
            "title": "Raman Enhancement Efficacy: A Spatially and Spectrally Aware Design Metric for Plasmonic SERS Metasurfaces",
            "authors": ["Maziar Moussavi", "Sigitas Tamulevičius"],
            "affiliations": [
                "Institute of Materials Science, Kaunas University of Technology, Kaunas LT-51423, Lithuania",
                "Department of Physics, Kaunas University of Technology, Kaunas LT-51368, Lithuania",
            ],
            "issuesUrl": "https://github.com/MahZadYar/REE-AuNPoM-Hex/issues",
            "journal": "ACS Nano (Gold Open Access, CC BY 4.0 — pending publication)",
            "links": {
                "assteroidGithub": "https://github.com/MahZadYar/ASSTEROID",
                "showcaseGithub": "https://github.com/MahZadYar/REE-AuNPoM-Hex",
                "zenodoSoftwareConceptDoi": "https://doi.org/10.5281/zenodo.25794419",
                "zenodoSoftwareVersionDoi": "https://doi.org/10.5281/zenodo.25870465",
                "zenodoSoftwareVersion": "8.0.0",
                "zenodoDataVersionDoi": "https://doi.org/10.5281/zenodo.25870476",
                "zenodoDataConceptDoi": "",
                "zenodoDataVersion": "1.0.0",
                "zenodoDataStatus": "prereserved",
                "paperDoi": "",
                "paperStatus": "in-submission",
            },
        },
        "studioGroups": [
            {"id": "main", "label": "Main Manuscript Figures"},
            {"id": "series", "label": "2D Figure Series"},
            {"id": "interactive3d", "label": "3D Models & Spectral Movies"},
            {"id": "audits", "label": "Methods & Verification Audits"},
        ],
        "studio": studio,
        "figures": all_figs,
        "movies": movies_catalog,
        "models": {
            "nearfield": nearfield_models,
            "landscapes": landscape_models,
            "compressionSummary": {
                "totalSrcMb": models_manifest["totalSrcMb"],
                "totalDstMb": models_manifest["totalDstMb"],
                "totalSavedPct": models_manifest["totalSavedPct"],
            },
        },
    }

    catalog_path = DOCS_DIR / "data" / "catalog.json"
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("[6/6] Parsing canonical tables into docs/data/tables.json ...")
    tables_payload = build_tables_json()
    tables_path = DOCS_DIR / "data" / "tables.json"
    tables_path.write_text(json.dumps(tables_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"      Wrote {len(tables_payload['tables'])} tables into tables.json")

    # Verify every asset path referenced in studio, figures, movies, models exists
    missing_assets = []
    for entry in studio:
        for v in entry["variations"]:
            if not (DOCS_DIR / v["src"]).exists():
                missing_assets.append(f"{entry['id']}/{v['id']}: {v['src']}")
            if v.get("darkSrc") and not (DOCS_DIR / v["darkSrc"]).exists():
                missing_assets.append(f"{entry['id']}/{v['id']} (dark): {v['darkSrc']}")
    for fig in all_figs:
        if not (DOCS_DIR / fig["image"]).exists():
            missing_assets.append(fig["image"])
    for mv in movies_catalog:
        if not (DOCS_DIR / mv["file"]).exists():
            missing_assets.append(mv["file"])
    for m in nearfield_models + landscape_models:
        if not (DOCS_DIR / m["file"]).exists():
            missing_assets.append(m["file"])

    if missing_assets:
        print("ERROR: Missing assets referenced in catalog.json:", file=sys.stderr)
        for ma in missing_assets:
            print(f"  - {ma}", file=sys.stderr)
        return 1

    docs_bytes = sum(p.stat().st_size for p in DOCS_DIR.rglob("*") if p.is_file())
    docs_mb = docs_bytes / (1024 * 1024)
    print(f"\nSync complete! Zero missing assets.")
    print(f"  2D visuals : {total_2d} ({len(all_figs)} manuscript + {len(extra_visuals)} extra, {fig_bytes / (1024 * 1024):.2f} MB)")
    print(f"  Movies     : {len(movies_catalog)} ({sum(m['sizeMb'] for m in movies_catalog):.2f} MB)")
    print(f"  3D Models  : {len(nearfield_models) + len(landscape_models)} ({models_manifest['totalDstMb']:.2f} MB)")
    print(f"  Studio     : {len(studio)} entries / {sum(len(e['variations']) for e in studio)} variations")
    print(f"  Tables     : {len(tables_payload['tables'])} tables")
    print(f"  Total docs/ size : {docs_mb:.2f} MB (GitHub Pages limit: 1024 MB)")
    if docs_mb > 900.0:
        print("WARNING: docs/ exceeds 900 MB safety threshold!", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
