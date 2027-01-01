# Visual Companion: Raman Enhancement Efficacy

[![Visual Companion](https://img.shields.io/badge/Visual_Companion-GitHub_Pages-27928d.svg)](https://mahzadyar.github.io/REE-AuNPoM-Hex/)
[![ACS Nano](https://img.shields.io/badge/Paper-ACS_Nano_Gold_OA_(CC_BY_4.0)-c9942c.svg)](#citation)
[![ASSTEROID](https://img.shields.io/badge/Software-ASSTEROID_v8.0.0-241ec3.svg)](https://github.com/MahZadYar/ASSTEROID)
[![ASSTEROID DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25794419.svg)](https://doi.org/10.5281/zenodo.25794419)
[![Lean 4](https://img.shields.io/badge/Formal_Proofs-84_Theorems_(0_sorry)-7f00e0.svg)](https://mahzadyar.github.io/REE-AuNPoM-Hex/theory.html)

Interactive companion web suite and paper-specific visualization/table generation code for:

> **Raman Enhancement Efficacy: A Spatially and Spectrally Aware Design Metric for Plasmonic SERS Metasurfaces**  
> Maziar Moussavi and Sigitas Tamulevičius  
> Institute of Materials Science & Department of Physics, Kaunas University of Technology, Lithuania

---

## What Lives Here (3-Pillar Open-Science Architecture)

| Pillar | Host | Contents |
| :--- | :--- | :--- |
| **1. Research-Agnostic Software** | [GitHub `MahZadYar/ASSTEROID`](https://github.com/MahZadYar/ASSTEROID) · Concept DOI [`10.5281/zenodo.25794419`](https://doi.org/10.5281/zenodo.25794419) (`v8.0.0`: [`10.5281/zenodo.25870465`](https://doi.org/10.5281/zenodo.25870465)) | General-purpose MATLAB simulation, adaptive sampling, physics-guided dual-frame neural surrogate (`ray_tensor`), watershed optimization, and GUI visualization engine. |
| **2. Canonical Data & Formal Proofs** | Pre-reserved `v1.0.0` DOI `10.5281/zenodo.25870476` *(opens publicly upon ACS Nano publication)* | `REE-AuNPoM-Hex_database.mat`, hierarchical `REE-AuNPoM-Hex_dataset.h5`, CSV/JSON exports, COMSOL `.mph`, clean raw FEM sweeps, audits, and Lean 4 formal proof suite (84 theorems, zero `sorry`). |
| **3. Visual Companion & Plot Code** | **This Repository** (`REE-AuNPoM-Hex`) · [GitHub Pages](https://mahzadyar.github.io/REE-AuNPoM-Hex/) | 4-page Light/Dark Visual Companion: **Visual Studio** (71 transparent 2D visuals in both light & dark themes, 4 Full-HD dual-frame movies with a 9-gas Raman scrubber, 19 interactive 3D WebGL models), **Formulas & Theory** (9 modules), **Canonical Data Tables** (18 curated tables), and all figure/table generation scripts. |

---

## Companion Suite Highlights

- **Overview (`index.html`)**: Abstract, study metrics, Light/Dark TOC graphic, 3-pillar open-science links, and one-click BibTeX copy.
- **Visual Studio (`studio.html`)**: Opens onto a 4-group card directory (`18` entries / `94` items) before launching any interactive item:
  - **71 2D visuals & schematics** (70 transparent vector PDFs rendered directly via `PDF.js` + scalable SVG unit cell), each with a matched OKHSL dark-theme twin, Pan/Zoom, and full-width **Compare A|B** split-curtain.
  - **4 Dual-Frame Spectral Movies (`Movies S1–S4`)**: Full-HD `faststart` MP4 slice-shows with a custom Play/Pause & 9-gas Raman-shift bookmark scrubber (`SF₆` 774 cm⁻¹ → `H₂O` 3657 cm⁻¹).
  - **19 Interactive 3D WebGL Models**: 11 modal near-field basins (with unlit OKHSL streamlines) + 8 dual-frame 3D metric landscape point clouds (`EXT_meshopt_compression` + `KHR_mesh_quantization`).
- **Formulas & Theory (`theory.html`)**: Opens onto a 9-module directory with live KaTeX preview equations, clickable symbol inspection chips, cross-pillar MATLAB ↔ Lean 4 dictionary, and theorem provenance.
- **Data Tables (`tables.html`)**: Opens onto a 3-category directory of 18 sortable, filterable canonical manuscript & SI tables (including literature positioning, 9-gas library, 165-optima explorer, physical realism audits, and validation synthesis) with clickable basin pills linking directly to 3D Visual Studio.

---

## Repository Layout

```text
├── docs/                           # GitHub Pages publishing root (zero build step)
│   ├── index.html                  # Overview, TOC graphic, 3-pillar portal & BibTeX
│   ├── studio.html                 # Unified Visual Studio (PDF.js + MP4 + Three.js WebGL)
│   ├── theory.html                 # Interactive KaTeX Formulas & Lean 4 Formal Theory
│   ├── tables.html                 # Sortable/filterable Canonical Data Tables Explorer
│   ├── favicon.svg                 # OKHSL hexagonal Au NPoM icon
│   ├── styles/                     # OKHSL palette.css + Light/Dark (G20/G10/G30) main.css
│   ├── js/                         # theme.js, studio.js, theory.js, tables.js
│   ├── data/                       # catalog.json, tables.json, models_manifest.json
│   └── assets/
│       ├── figures/                # 69 transparent vector PDFs + npom-unit-cell.svg (+ dark/ twins)
│       ├── movies/                 # 4 Full-HD faststart dual-frame MP4s (Movies S1–S4)
│       └── models/                 # 19 Meshopt-compressed .glb models (11 near-fields + 8 landscapes)
├── code/
│   ├── visualizations/             # Paper-specific MATLAB/Python/TikZ figure generation scripts
│   └── tables/                     # Paper-specific LaTeX table generation scripts
└── scripts/
    ├── compress_glbs.mjs           # Meshopt GLB compression pipeline
    └── sync_showcase_assets.py     # Syncs light/dark figures, movies, code, catalog.json & tables.json
```

---

## Local Preview

GitHub Pages serves `docs/` directly. To preview locally:

```powershell
python -m http.server 8000 --directory docs
# Open http://localhost:8000
```

## Re-running the GLB Compression Pipeline

```powershell
npm install
node scripts/compress_glbs.mjs
```

All 19 `.glb` models use `KHR_mesh_quantization` + `EXT_meshopt_compression`, preserving `POINTS`, `LINES`, `TRIANGLES`, `COLOR_0`, `KHR_materials_unlit`, and `KHR_materials_emissive_strength` without destructive decimation.

## Citation

Visual/3D assets and captions are licensed under **CC BY 4.0**; web application and plotting scripts are licensed under **MIT**. Companion software is archived under Zenodo Concept DOI [`10.5281/zenodo.25794419`](https://doi.org/10.5281/zenodo.25794419) (`v8.0.0`: `10.5281/zenodo.25870465`), and the canonical dataset is staged under pre-reserved `v1.0.0` DOI `10.5281/zenodo.25870476` (opening publicly alongside the *ACS Nano* Version of Record).
