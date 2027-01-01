"""
Systematic OKHSL dark-theme transformer for Matplotlib publication figures.

Targets neutral dark backgrounds (K #000000, G10 #030303, G15 #0b0b0b, G20 #161616):
  - Protects sequential/diverging colormaps, #000000 near-field interiors,
    QuadMesh / TriContourSet / AxesImage data, and interior badges/halos.
  - Remaps outer spines, ticks, labels, titles, colorbars, legends, and
    line/scatter/patch traces via exact OKHSL swatch lightness lifting.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib.colors as mcolors
from matplotlib.collections import PathCollection, PolyCollection, QuadMesh
from matplotlib.image import AxesImage
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import numpy as np

SHARED_DIR = Path(__file__).resolve().parent
PALETTE_JSON = SHARED_DIR / "palette.json"


def _load_swatch_table() -> tuple[dict[str, str], list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]]:
    raw = json.loads(PALETTE_JSON.read_text(encoding="utf-8"))
    flat: dict[str, tuple[float, float, float]] = {
        "W": tuple(c / 255.0 for c in raw["base"]["W"]["rgb"]),
        "K": tuple(c / 255.0 for c in raw["base"]["K"]["rgb"]),
    }
    hexes: dict[str, str] = {
        "W": raw["base"]["W"]["hex"],
        "K": raw["base"]["K"]["hex"],
    }
    for s_key, s_obj in raw["series"].items():
        for sh_key, sh_obj in s_obj["shades"].items():
            flat[sh_key] = tuple(c / 255.0 for c in sh_obj["rgb"])
            hexes[sh_key] = sh_obj["hex"]

    # (src, trace_dst, fill_dst, edge_dst)
    pairs = [
        ("K", "G95", "G10", "G30"),
        ("G10", "G95", "G10", "G30"),
        ("G12", "G95", "G10", "G30"),
        ("G15", "G95", "G10", "G30"),
        ("G20", "G90", "G20", "G30"),
        ("G30", "G80", "G20", "G40"),
        ("G40", "G70", "G20", "G40"),
        ("G50", "G60", "G20", "G50"),
        ("G60", "G60", "G20", "G50"),
        ("G70", "G50", "G20", "G40"),
        ("G80", "G40", "G20", "G30"),
        ("G90", "G30", "G10", "G30"),
        ("G95", "G30", "G10", "G30"),
        ("G98", "G30", "G10", "G30"),
        ("W", "W", "G10", "G30"),
        # A (Blue)
        ("A10", "A60", "A30", "A60"), ("A15", "A60", "A30", "A60"),
        ("A20", "A60", "A30", "A60"), ("A30", "A60", "A30", "A60"),
        ("A40", "A70", "A30", "A60"), ("A50", "A70", "A30", "A60"),
        ("A60", "A70", "A30", "A70"), ("A70", "A80", "A30", "A70"),
        ("A80", "A80", "A30", "A70"), ("A90", "A90", "A30", "A60"),
        # B (Purple)
        ("B10", "B60", "B30", "B60"), ("B15", "B60", "B30", "B60"),
        ("B20", "B60", "B30", "B60"), ("B30", "B60", "B30", "B60"),
        ("B40", "B70", "B30", "B60"), ("B50", "B70", "B30", "B60"),
        ("B60", "B70", "B30", "B70"), ("B70", "B80", "B30", "B70"),
        ("B80", "B80", "B30", "B70"), ("B90", "B90", "B30", "B60"),
        ("B95", "B95", "B30", "B60"),
        # C (Teal)
        ("C12", "C60", "C30", "C60"), ("C15", "C60", "C30", "C60"),
        ("C20", "C60", "C30", "C60"), ("C30", "C60", "C30", "C60"),
        ("C40", "C70", "C30", "C60"), ("C50", "C70", "C30", "C60"),
        ("C60", "C70", "C30", "C70"), ("C70", "C70", "C30", "C70"),
        ("C80", "C80", "C30", "C70"), ("C90", "C90", "C30", "C60"),
        ("C95", "C95", "C30", "C60"), ("C98", "C98", "C30", "C60"),
        # D (Gold)
        ("D15", "D70", "D30", "D70"), ("D20", "D70", "D30", "D70"),
        ("D30", "D70", "D30", "D70"), ("D40", "D70", "D30", "D70"),
        ("D50", "D80", "D30", "D70"), ("D60", "D80", "D30", "D70"),
        ("D70", "D70", "D30", "D70"), ("D80", "D80", "D30", "D70"),
        ("D90", "D90", "D30", "D70"), ("D95", "D95", "D30", "D70"),
        ("D98", "D98", "D30", "D70"),
    ]
    rows = []
    for s, t, f, e in pairs:
        if s in flat and t in flat and f in flat and e in flat:
            rows.append((np.array(flat[s]), np.array(flat[t]), np.array(flat[f]), np.array(flat[e])))
    return hexes, rows


_HEXES, _SWATCH_ROWS = _load_swatch_table()


def _is_none(c: Any) -> bool:
    if c is None:
        return True
    if isinstance(c, str):
        return c.lower() == "none"
    try:
        arr = np.asarray(c, dtype=float)
        if arr.ndim == 1 and arr.size == 4 and arr[3] == 0.0:
            return True
    except Exception:
        pass
    return False


def _remap_rgba(color: Any, role: str = "trace") -> Any:
    if _is_none(color):
        return color
    try:
        rgba = mcolors.to_rgba(color)
    except Exception:
        return color
    rgb = np.array(rgba[:3], dtype=float)
    alpha = rgba[3]

    achrom = (rgb.max() - rgb.min()) < 0.05
    if role in ("ink", "title") and achrom and rgb.mean() > 0.72:
        return color
    if achrom and rgb.mean() < 0.25:
        if role == "title":
            target = _HEXES["W"]
        elif role == "edge":
            target = _HEXES["G30"]
        elif role == "fill":
            target = _HEXES["G10"]
        else:
            target = _HEXES["G95"]
        out_rgb = mcolors.to_rgb(target)
        return (*out_rgb, alpha)

    best_d = 999.0
    best_row = None
    for row in _SWATCH_ROWS:
        d = float(np.linalg.norm(row[0] - rgb))
        if d < best_d:
            best_d = d
            best_row = row

    if best_row is not None and best_d <= 0.11:
        if role == "fill":
            mapped = best_row[2]
        elif role == "edge":
            mapped = best_row[3]
        elif role == "title":
            mapped = best_row[1]
            if achrom and rgb.mean() < 0.35:
                mapped = np.array(mcolors.to_rgb(_HEXES["W"]))
        else:
            mapped = best_row[1]
        return (float(mapped[0]), float(mapped[1]), float(mapped[2]), alpha)

    if achrom and rgb.mean() < 0.55:
        out_rgb = mcolors.to_rgb(_HEXES["G80"])
        return (*out_rgb, alpha)
    return color


def _is_field_or_heatmap_axes(ax: plt.Axes) -> bool:
    """Detect intentionally dark near-field panels or heatmap/colorbar axes."""
    if len(ax.images) > 0:
        return True
    for coll in ax.collections:
        if isinstance(coll, (QuadMesh, PolyCollection)) and coll.get_array() is not None:
            return True
        # Catch tripcolor(..., shading="gouraud") TriMesh & any other colormapped mesh collection
        if not isinstance(coll, PathCollection) and hasattr(coll, "get_array") and coll.get_array() is not None:
            return True
    fc = ax.get_facecolor()
    try:
        rgba = mcolors.to_rgba(fc)
        if rgba[3] > 0.5 and max(rgba[:3]) < 0.15:
            return True
    except Exception:
        pass
    return False


def _is_chromatic(color: Any) -> bool:
    if _is_none(color):
        return False
    try:
        rgba = mcolors.to_rgba(color)
        return rgba[3] > 0.05 and (max(rgba[:3]) - min(rgba[:3])) >= 0.08
    except Exception:
        return False


def apply_dark_theme_to_figure(fig: plt.Figure) -> plt.Figure:
    """Transform a styled Matplotlib figure in-place to the neutral OKHSL dark theme."""
    ink = _HEXES["G95"]
    title_col = _HEXES["W"]
    g10 = _HEXES["G10"]
    g30 = _HEXES["G30"]

    fig.patch.set_facecolor("none")
    fig.patch.set_edgecolor("none")

    if fig._suptitle is not None:
        fig._suptitle.set_color(_remap_rgba(fig._suptitle.get_color(), "title"))

    for t in fig.texts:
        t.set_color(_remap_rgba(t.get_color(), "ink"))

    for ax in fig.axes:
        is_field = _is_field_or_heatmap_axes(ax)
        is_cbar = ax.get_label() == "<colorbar>"

        if not is_field and not is_cbar and not _is_none(ax.get_facecolor()):
            ax.set_facecolor((0.0, 0.0, 0.0, 0.10))

        # Spines & ticks (preserve chromatic secondary axes such as teal twiny/twinx)
        xl_orig = ax.xaxis.label.get_color()
        yl_orig = ax.yaxis.label.get_color()
        x_tick_col = _remap_rgba(xl_orig, "trace") if _is_chromatic(xl_orig) else ink
        y_tick_col = _remap_rgba(yl_orig, "trace") if _is_chromatic(yl_orig) else ink
        for sp in ax.spines.values():
            if sp.get_visible():
                sp_ec = sp.get_edgecolor()
                sp.set_edgecolor(_remap_rgba(sp_ec, "trace" if _is_chromatic(sp_ec) else "ink"))
        ax.tick_params(axis="x", which="both", colors=x_tick_col, labelcolor=x_tick_col)
        ax.tick_params(axis="y", which="both", colors=y_tick_col, labelcolor=y_tick_col)
        ax.xaxis.label.set_color(_remap_rgba(xl_orig, "trace" if _is_chromatic(xl_orig) else "ink"))
        ax.yaxis.label.set_color(_remap_rgba(yl_orig, "trace" if _is_chromatic(yl_orig) else "ink"))
        ax.title.set_color(_remap_rgba(ax.title.get_color(), "title"))
        for attr in ("_left_title", "_right_title"):
            tobj = getattr(ax, attr, None)
            if tobj is not None:
                tobj.set_color(_remap_rgba(tobj.get_color(), "title"))

        if is_cbar:
            for sp in ax.spines.values():
                sp.set_edgecolor(ink)
            continue

        if is_field:
            # Protect interior heatmap, streamlines, and badges; only remap dimension/outer text & white bboxes
            xl, yl = ax.get_xlim(), ax.get_ylim()
            for tx in ax.texts:
                bbox = tx.get_bbox_patch()
                if bbox is not None:
                    bf = bbox.get_facecolor()
                    try:
                        brgba = mcolors.to_rgba(bf)
                        if brgba[3] > 0.5 and min(brgba[:3]) > 0.90:
                            # White pill box on dimension arrows / outer callouts -> transparent
                            bbox.set_facecolor((0.043, 0.043, 0.043, 0.0))
                    except Exception:
                        pass
                # Remap dark text positioned outside the data box (e.g. φ = ..., P̃_L = ...)
                try:
                    pos = tx.get_position()
                    trans = tx.get_transform()
                    is_outside = False
                    if trans == ax.transData:
                        is_outside = not (min(xl) <= pos[0] <= max(xl) and min(yl) <= pos[1] <= max(yl))
                    elif trans == ax.transAxes:
                        is_outside = not (0.0 <= pos[0] <= 1.0 and 0.0 <= pos[1] <= 1.0)
                    else:
                        # Blended transform (x data, y axes): check y
                        is_outside = (pos[1] < 0.0 or pos[1] > 1.0)
                    if is_outside:
                        tx.set_color(_remap_rgba(tx.get_color(), "ink"))
                except Exception:
                    pass
            # Also remap outer dimension-arrow annotations (black arrows outside axes box)
            for child in ax.get_children():
                if isinstance(child, Line2D) and not child.get_clip_on():
                    c = child.get_color()
                    if not _is_none(c):
                        try:
                            rgb = mcolors.to_rgb(c)
                            if max(rgb) < 0.20:
                                child.set_color(ink)
                        except Exception:
                            pass
            for an in ax.texts:
                ap = getattr(an, "arrow_patch", None)
                if ap is not None:
                    ann_clip = an.get_annotation_clip() if hasattr(an, "get_annotation_clip") else True
                    if (not an.get_clip_on()) or (ann_clip is False):
                        try:
                            ec = mcolors.to_rgba(ap.get_edgecolor())
                            if max(ec[:3]) < 0.20:
                                ap.set_edgecolor(ink)
                                ap.set_facecolor(ink)
                        except Exception:
                            pass
            continue

        # Standard line/scatter/audit axes: remap grid (preserve chromatic grids), lines, scatter, patches, texts, legends
        for gl in ax.get_xgridlines() + ax.get_ygridlines():
            gl_col = gl.get_color()
            if _is_chromatic(gl_col):
                gl_alpha = gl.get_alpha()
                gl.set_color(_remap_rgba(gl_col, "trace"))
                if gl_alpha is not None:
                    gl.set_alpha(max(float(gl_alpha), 0.22))
            else:
                gl.set_color((1.0, 1.0, 1.0, 0.15))

        for ln in ax.lines:
            ln.set_color(_remap_rgba(ln.get_color(), "trace"))
            mec = ln.get_markeredgecolor()
            has_mec = not _is_none(mec)
            ln.set_markeredgecolor(_remap_rgba(mec, "trace"))
            ln.set_markerfacecolor(_remap_rgba(ln.get_markerfacecolor(), "fill" if has_mec else "trace"))

        for coll in ax.collections:
            if isinstance(coll, PathCollection):
                fc = coll.get_facecolors()
                ec = coll.get_edgecolors()
                has_visible_edge = (len(ec) == 1 and ec[0][3] > 0.05)
                if len(fc) == 1:
                    coll.set_facecolors([_remap_rgba(fc[0], "fill" if has_visible_edge else "trace")])
                if len(ec) == 1:
                    coll.set_edgecolors([_remap_rgba(ec[0], "trace")])
            elif isinstance(coll, PolyCollection) and coll.get_array() is None:
                fc = coll.get_facecolors()
                ec = coll.get_edgecolors()
                if len(fc) == 1:
                    frgba = mcolors.to_rgba(fc[0])
                    if max(frgba[:3]) < 0.08 and 0.02 < frgba[3] <= 0.25:
                        coll.set_facecolors([(1.0, 1.0, 1.0, frgba[3])])
                    else:
                        coll.set_facecolors([_remap_rgba(fc[0], "fill")])
                if len(ec) == 1:
                    coll.set_edgecolors([_remap_rgba(ec[0], "trace")])

        for pt in ax.patches:
            if isinstance(pt, Patch):
                fc_orig = pt.get_facecolor()
                fc_role = "fill"
                handled_partial = False
                if not _is_none(fc_orig):
                    try:
                        frgba = mcolors.to_rgba(fc_orig)
                        frgb = np.array(frgba[:3], dtype=float)
                        # Partial plot background fills (e.g., axvspan/axhspan):
                        # 90% transparent black in light theme -> 90% transparent white in dark theme
                        if frgb.max() < 0.08 and 0.02 < frgba[3] <= 0.25:
                            pt.set_facecolor((1.0, 1.0, 1.0, frgba[3]))
                            handled_partial = True
                        elif frgba[3] > 0.05 and not (frgb.mean() > 0.82 or frgb.min() > 0.72):
                            fc_role = "trace"
                    except Exception:
                        pass
                if not handled_partial:
                    pt.set_facecolor(_remap_rgba(fc_orig, fc_role))
                pt.set_edgecolor(_remap_rgba(pt.get_edgecolor(), "edge"))

        for tx in ax.texts:
            tx.set_color(_remap_rgba(tx.get_color(), "ink"))
            bbox = tx.get_bbox_patch()
            if bbox is not None:
                bf = bbox.get_facecolor()
                be = bbox.get_edgecolor()
                try:
                    brgba = mcolors.to_rgba(bf)
                    if brgba[3] > 0.05 and min(brgba[:3]) > 0.85:
                        if _is_none(be) or bbox.get_linewidth() == 0:
                            bbox.set_facecolor((0.0, 0.0, 0.0, brgba[3] if brgba[3] <= 0.75 else 0.50))
                            bbox.set_edgecolor("none")
                        else:
                            bbox.set_facecolor((*mcolors.to_rgb(g10), min(brgba[3], 0.75)))
                            bbox.set_edgecolor(_remap_rgba(be, "edge"))
                    else:
                        bbox.set_facecolor(_remap_rgba(bf, "fill"))
                        bbox.set_edgecolor(_remap_rgba(be, "edge"))
                except Exception:
                    pass
            ap = getattr(tx, "arrow_patch", None)
            if ap is not None:
                ap.set_edgecolor(_remap_rgba(ap.get_edgecolor(), "trace"))
                ap.set_facecolor(_remap_rgba(ap.get_facecolor(), "trace"))

        seen_legs: set[int] = set()
        leg = ax.get_legend()
        if leg is not None:
            seen_legs.add(id(leg))
            _style_legend_dark(leg, ink, title_col, g10, g30)
        for art in ax.artists:
            if isinstance(art, Legend) and id(art) not in seen_legs:
                seen_legs.add(id(art))
                _style_legend_dark(art, ink, title_col, g10, g30)

    for leg in fig.legends:
        _style_legend_dark(leg, ink, title_col, g10, g30)

    return fig


def _style_legend_dark(leg: Any, ink: str, title_col: str, g10: str, g30: str) -> None:
    frame = leg.get_frame()
    orig_fc = frame.get_facecolor()
    orig_ec = frame.get_edgecolor()
    try:
        rgba = mcolors.to_rgba(orig_fc)
        rgb = np.array(rgba[:3], dtype=float)
        is_light_card = (rgba[3] > 0.05) and (min(rgb) > 0.82)
        orig_alpha = float(rgba[3])
    except Exception:
        is_light_card = True
        orig_alpha = 0.50

    if is_light_card:
        if _is_none(orig_ec) or frame.get_linewidth() == 0:
            frame.set_facecolor((0.0, 0.0, 0.0, orig_alpha if orig_alpha <= 0.75 else 0.50))
            frame.set_edgecolor("none")
        else:
            frame.set_facecolor((*mcolors.to_rgb(g10), min(orig_alpha, 0.75)))
            frame.set_edgecolor(g30)
        for ltxt in leg.get_texts():
            ltxt.set_color(ink)
        if leg.get_title() is not None:
            leg.get_title().set_color(title_col)
    else:
        # Preserve intentionally colored/gray legends (e.g. white/black streamline pills)
        # while enforcing 25% transparency.
        frame.set_alpha(0.75)

    handles = getattr(leg, "legend_handles", None)
    if handles is None:
        handles = getattr(leg, "legendHandles", [])
    for h in handles or []:
        if isinstance(h, Line2D):
            if is_light_card:
                h.set_color(_remap_rgba(h.get_color(), "trace"))
                mec = h.get_markeredgecolor()
                has_mec = not _is_none(mec)
                h.set_markeredgecolor(_remap_rgba(mec, "trace"))
                h.set_markerfacecolor(_remap_rgba(h.get_markerfacecolor(), "fill" if has_mec else "trace"))
        elif isinstance(h, PathCollection):
            if is_light_card:
                fc = h.get_facecolors()
                ec = h.get_edgecolors()
                has_visible_edge = (len(ec) == 1 and ec[0][3] > 0.05)
                if len(fc) == 1:
                    h.set_facecolors([_remap_rgba(fc[0], "fill" if has_visible_edge else "trace")])
                if len(ec) == 1:
                    h.set_edgecolors([_remap_rgba(ec[0], "trace")])
        elif isinstance(h, Patch):
            if is_light_card:
                fc_orig = h.get_facecolor()
                fc_role = "fill"
                handled_partial = False
                if not _is_none(fc_orig):
                    try:
                        frgba = mcolors.to_rgba(fc_orig)
                        frgb = np.array(frgba[:3], dtype=float)
                        if frgb.max() < 0.08 and 0.02 < frgba[3] <= 0.25:
                            h.set_facecolor((1.0, 1.0, 1.0, frgba[3]))
                            handled_partial = True
                        elif frgba[3] > 0.05 and not (frgb.mean() > 0.82 or frgb.min() > 0.72):
                            fc_role = "trace"
                    except Exception:
                        pass
                if not handled_partial:
                    h.set_facecolor(_remap_rgba(fc_orig, fc_role))
                h.set_edgecolor(_remap_rgba(h.get_edgecolor(), "edge"))


def export_dark_variant(fig: plt.Figure, out_dir: Path, base_name: str, dpi: int = 300, **savefig_kwargs: Any) -> tuple[Path, Path]:
    """Apply dark theme in-place and export transparent PDF + 300 DPI RGBA PNG into out_dir/dark/."""
    dark_dir = out_dir / "dark"
    dark_dir.mkdir(parents=True, exist_ok=True)
    apply_dark_theme_to_figure(fig)
    pdf_path = dark_dir / f"{base_name}.pdf"
    png_path = dark_dir / f"{base_name}.png"
    fig.savefig(pdf_path, format="pdf", facecolor="none", edgecolor="none", **savefig_kwargs)
    fig.savefig(png_path, format="png", dpi=dpi, facecolor="none", edgecolor="none", **savefig_kwargs)
    return pdf_path, png_path
