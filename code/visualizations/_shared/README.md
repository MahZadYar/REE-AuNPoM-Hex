# Visualization Shared Assets (`Deliverables/Visualizations/_shared/`)

Reusable MATLAB styling, OKHSL palette, sequential colormap, math font formatting, and publication export helpers shared by all visualization packages under `Deliverables/Visualizations/<codename>/src/`.

## Global Visual & Typography Standard
The authoritative rules live in the workspace-root [`STYLE.md`](../../../STYLE.md) (§1 palette, §2 metric encoding, §3 typography, §4 figure geometry & export). Summary:
- **Colors**: Strictly OKHSL swatches (`getAssteroidPalette()`, `AssteroidColormap.txt`, `getMetricStyle()`).
- **Fonts**: `Fira Sans` for all text; `Fira Math` via `pubMath()` only for dense formulas.
- **Sizes (strict `6–9 pt`)**: ticks 7 pt, notes/tags 7 pt, legends 8 pt, axis & colorbar labels 8 pt (all Regular); subplot titles 8 pt Bold; figure titles 9 pt Bold.
- **Geometry**: 16.2 cm canvas included at `width=\textwidth`; 0.5 pt axes/guides, 1.0 pt data lines.

## Files
- `palette.json` & `AssteroidColormap.txt`: Self-contained synced copies of the canonical OKHSL color specification (`Codebase/ASSTEROID/docs/palette.json` and `src/vis/AssteroidColormap.txt`).
- `findWorkspaceRoot.m`: Resolves the `WP01 Design` workspace root cleanly regardless of `pwd`.
- `getAssteroidPalette.m`: Returns normalized `[0, 1]` RGB vectors (`A40`, `B50`, `C60`, `D70`, series `A`–`D` & `G`, `W`, `K`, and 13 colormap stop nodes).
- `getMetricStyle.m`: Canonical 8-metric visual encoding (`D60` $\to \mathrm{Abs}^L$, `C60` $\to \mathrm{EF}_{\max}^L$, `B60` $\to \mathrm{EE}_V^*$, `A60` $\to \mathrm{EE}_S^*$; markers `^`/`o`/`s` and line styles for laser/broadband/analyte).
- `getAssteroidColormap.m`: Interpolates the 13-node sequential colormap (`A10` $\to$ `D98`) to any resolution (`256` or `25` contour levels).
- `getLogColorbarTicks.m`: Computes $\le 6$ clean interior decade / `1–3–10` logarithmic colorbar ticks without cramped fractional endpoint bound labels (`STYLE.md` §4.5).
- `pubMath.m`: Wraps math expressions cleanly in `Fira Math` (`\rm\fontname{Fira Math}` for regular, `\bf\fontname{Fira Math}` for bold) with Unicode symbol normalization.
- `getPubStyle.m`: Defines standard ACS figure widths (`single`: `8.4 cm`, `oneHalf`: `14.0 cm`, `double`: `16.2 cm`, `si`: `16.2 cm`), canonical `6–9 pt` `Fira Sans` / `Fira Math` typography, boxed axes, and inward ticks.
- `applyPubStyle.m`: Enforces print-ready light canvas (`Theme = "light"`, white background), OKHSL ink, `6–9 pt` typography hierarchy, TeX `{}` guards for PNG/PDF Regular-weight fidelity, and `Fira Sans` across all `tiledlayout`, `axes`, `colorbar`, `legend`, `text`, and `textboxshape` objects.
- `exportPubFigure.m`: Exports vector `.pdf`, high-resolution `300 DPI` `.png` previews, and optional `.fig` masters.
