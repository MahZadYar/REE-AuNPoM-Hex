# Paper Figure & Table Generation Scripts

This folder mirrors the active MATLAB and Python source code used to generate every manuscript and Supporting Information figure (`visualizations/`) and table (`tables/`).

## Prerequisites

1. **Software (Zenodo DOI #1):** Clone [MahZadYar/ASSTEROID](https://github.com/MahZadYar/ASSTEROID) and run `setup_project`.
2. **Data (Zenodo DOI #2):** Download `REE-AuNPoM-Hex_database.mat` (or `REE-AuNPoM-Hex_dataset.h5`; and `Params/` from `REE-AuNPoM-Hex_raw_comsol_sweeps.zip` where applicable) from the companion Zenodo archive.
3. Place `database.mat` in a `Database/` folder alongside `Deliverables/`, or pass the path directly to the respective generator script.

Shared publication styling helpers (`getPubStyle.m`, `applyPubStyle.m`, `getMetricStyle.m`, `getLogColorbarTicks.m`, `pubMath.m`, `exportPubFigure.m`, and `AssteroidColormap.txt`) live in `visualizations/_shared/`.
