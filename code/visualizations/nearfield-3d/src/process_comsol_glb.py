"""
Post-process COMSOL-exported glTF/GLB 3D near-field visualizations.

Applies:
  - Opaque particle & mirror materials (default: mat[0], mat[1] in 4-material exports).
  - Color-linked transparency (alphaMode: "BLEND") on air tetrahedra and streamline
    colormap textures, mapping colormap coordinate t in [0, 1] to an opacity ramp.
  - Color-linked emission (emissiveTexture + emissiveFactor + KHR_materials_emissive_strength).
  - Optional stripping of any embedded KHR_lights_punctual lights.

Usage:
  python process_comsol_glb.py path/to/test-3D.glb
  python process_comsol_glb.py path/to/drafts/ --air-transparency 95 100 --stream-transparency 25 75
"""

from __future__ import annotations

import argparse
import io
import json
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image


def reencode_png_with_alpha(
    png_bytes: bytes,
    alpha_min: float,
    alpha_max: float,
    gamma: float,
    u_low: float = 0.0,
    u_high: float = 1.0,
) -> bytes:
    """Encode an alpha ramp [alpha_min, alpha_max] normalized to [u_low, u_high] across a colormap PNG."""
    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    arr = np.array(img)
    height, width, _ = arr.shape
    u = np.linspace(0.0, 1.0, width)[None, :]
    span = max(u_high - u_low, 1e-6)
    t = np.clip((u - u_low) / span, 0.0, 1.0)
    alpha_f = alpha_min + (alpha_max - alpha_min) * (t ** gamma)
    alpha_u8 = np.clip(np.round(alpha_f * 255.0), 0, 255).astype(np.uint8)
    arr[:, :, 3] = np.repeat(alpha_u8, height, axis=0)
    out = io.BytesIO()
    Image.fromarray(arr, mode="RGBA").save(out, format="PNG", optimize=True)
    return out.getvalue()


def get_material_u_range(
    data: dict,
    bin_data: bytearray,
    mat_idx: int,
    percentiles: tuple[float, float],
) -> tuple[float, float]:
    """Compute [u_low, u_high] from TEXCOORD_0 u-values of all primitives using mat_idx."""
    accs = data.get("accessors", [])
    bvs = data.get("bufferViews", [])
    us: list[np.ndarray] = []
    for mesh in data.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if prim.get("material") == mat_idx and "TEXCOORD_0" in prim.get("attributes", {}):
                acc = accs[prim["attributes"]["TEXCOORD_0"]]
                bv = bvs[acc["bufferView"]]
                off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                cnt = acc["count"]
                uv = np.frombuffer(bin_data, dtype=np.float32, count=cnt * 2, offset=off).reshape(-1, 2)
                us.append(uv[:, 0])
    if not us:
        return 0.0, 1.0
    all_u = np.concatenate(us)
    p_low, p_high = sorted(percentiles)
    u_low, u_high = np.percentile(all_u, [p_low, p_high])
    return float(u_low), float(u_high)


def resolve_material_indices(
    materials: list[dict],
    air_mat: int | None,
    stream_mat: int | None,
) -> tuple[int, int]:
    """Resolve air and streamline material indices for 3- or 4-material COMSOL exports."""
    n = len(materials)
    if air_mat is not None and stream_mat is not None:
        return air_mat, stream_mat
    if n == 4:
        return (
            (2 if air_mat is None else air_mat),
            (3 if stream_mat is None else stream_mat),
        )
    if n == 3:
        return (
            (1 if air_mat is None else air_mat),
            (2 if stream_mat is None else stream_mat),
        )
    raise ValueError(
        f"Expected 3 or 4 materials for auto-detection, found {n}. "
        "Pass --air-mat and --stream-mat explicitly."
    )


def apply_uniform_transparency(
    data: dict,
    mat_idx: int,
    transparency_pct: float,
) -> None:
    """Set uniform BLEND transparency on an untextured/solid material via baseColorFactor[3]."""
    materials = data.get("materials", [])
    if not (0 <= mat_idx < len(materials)):
        raise IndexError(f"Material index {mat_idx} out of range (0..{len(materials) - 1}).")

    mat = materials[mat_idx]
    alpha = max(0.0, min(1.0, 1.0 - transparency_pct / 100.0))
    pbr = mat.setdefault("pbrMetallicRoughness", {})
    bcf = list(pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0]))
    bcf[3] = alpha
    pbr["baseColorFactor"] = bcf
    mat["alphaMode"] = "BLEND"


def apply_emissive_to_material(
    data: dict,
    mat_idx: int,
    emissive_strength: float | None,
) -> None:
    """Link emissiveTexture to baseColorTexture on a material without altering opacity."""
    if emissive_strength is None or emissive_strength <= 0:
        return
    materials = data.get("materials", [])
    if not (0 <= mat_idx < len(materials)):
        raise IndexError(f"Material index {mat_idx} out of range (0..{len(materials) - 1}).")

    mat = materials[mat_idx]
    tex_info = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if tex_info is None:
        return

    mat["emissiveTexture"] = {
        "index": tex_info["index"],
        "texCoord": tex_info.get("texCoord", 0),
    }
    mat["emissiveFactor"] = [1.0, 1.0, 1.0]
    mat.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {
        "emissiveStrength": float(emissive_strength)
    }
    ext_used = data.setdefault("extensionsUsed", [])
    if "KHR_materials_emissive_strength" not in ext_used:
        ext_used.append("KHR_materials_emissive_strength")


def apply_transparent_emissive_material(
    data: dict,
    bin_data: bytearray,
    mat_idx: int,
    transparency_pct: tuple[float, float],
    gamma: float,
    emissive_strength: float | None,
    normalize_pct: tuple[float, float] | None = (2.0, 98.0),
    matte: bool = True,
) -> tuple[float, float]:
    """Set BLEND alpha ramp on a material's baseColorTexture and link emissiveTexture."""
    materials = data.get("materials", [])
    if not (0 <= mat_idx < len(materials)):
        raise IndexError(f"Material index {mat_idx} out of range (0..{len(materials) - 1}).")

    mat = materials[mat_idx]
    pbr = mat.get("pbrMetallicRoughness", {})
    tex_info = pbr.get("baseColorTexture")
    if tex_info is None:
        raise ValueError(f"Material[{mat_idx}] has no baseColorTexture to map transparency/emission onto.")

    tex_idx = tex_info["index"]
    img_idx = data["textures"][tex_idx]["source"]
    bv_idx = data["images"][img_idx]["bufferView"]
    bv = data["bufferViews"][bv_idx]

    u_low, u_high = (
        get_material_u_range(data, bin_data, mat_idx, normalize_pct)
        if normalize_pct is not None
        else (0.0, 1.0)
    )

    # Transparency % -> opacity alpha (higher field t => less transparent / more opaque)
    t_low_pct, t_high_pct = sorted(transparency_pct)
    alpha_min = max(0.0, min(1.0, 1.0 - t_high_pct / 100.0))
    alpha_max = max(0.0, min(1.0, 1.0 - t_low_pct / 100.0))

    old_off = bv.get("byteOffset", 0)
    old_len = bv["byteLength"]
    new_png = reencode_png_with_alpha(
        bytes(bin_data[old_off : old_off + old_len]),
        alpha_min=alpha_min,
        alpha_max=alpha_max,
        gamma=gamma,
        u_low=u_low,
        u_high=u_high,
    )

    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    new_off = len(bin_data)
    bin_data.extend(new_png)
    bv["byteOffset"] = new_off
    bv["byteLength"] = len(new_png)

    if matte:
        pbr.pop("metallicRoughnessTexture", None)
        pbr["metallicFactor"] = 0.0
        pbr["roughnessFactor"] = 1.0

    mat["alphaMode"] = "BLEND"
    apply_emissive_to_material(data, mat_idx, emissive_strength)
    return u_low, u_high


def strip_punctual_lights(data: dict) -> None:
    """Remove any KHR_lights_punctual lights from the glTF scene."""
    if "extensions" in data and "KHR_lights_punctual" in data["extensions"]:
        del data["extensions"]["KHR_lights_punctual"]
        if not data["extensions"]:
            del data["extensions"]
    for node in data.get("nodes", []):
        ext = node.get("extensions")
        if ext and "KHR_lights_punctual" in ext:
            del ext["KHR_lights_punctual"]
            if not ext:
                del node["extensions"]
    for key in ("extensionsUsed", "extensionsRequired"):
        if key in data and "KHR_lights_punctual" in data[key]:
            data[key] = [e for e in data[key] if e != "KHR_lights_punctual"]
            if not data[key]:
                del data[key]


_COMP_DTYPE = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
_TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _read_accessor(data: dict, bin_data: bytearray, acc_idx: int) -> np.ndarray:
    acc = data["accessors"][acc_idx]
    bv = data["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    n_comp = _TYPE_COUNT[acc["type"]]
    dtype = np.dtype(_COMP_DTYPE[acc["componentType"]])
    arr = np.frombuffer(bin_data, dtype=dtype, count=acc["count"] * n_comp, offset=off)
    return arr.reshape(-1, n_comp) if n_comp > 1 else arr.copy()


def merge_meshes_by_material(data: dict, bin_data: bytearray) -> bytearray:
    """Merge flat mesh primitives sharing the same material into one mesh per material and repack BIN."""
    nodes = data.get("nodes", [])
    if any(
        any(k in n for k in ("children", "matrix", "translation", "rotation", "scale"))
        for n in nodes
    ):
        raise ValueError("Cannot merge meshes when nodes have transforms or children.")

    old_bvs = data["bufferViews"]
    new_bin = bytearray()
    new_bvs: list[dict] = []
    new_accs: list[dict] = []

    def append_bytes(raw: bytes, target: int | None = None) -> int:
        while len(new_bin) % 4 != 0:
            new_bin.append(0)
        off = len(new_bin)
        new_bin.extend(raw)
        bv: dict = {"buffer": 0, "byteOffset": off, "byteLength": len(raw)}
        if target is not None:
            bv["target"] = target
        new_bvs.append(bv)
        return len(new_bvs) - 1

    # Repack images cleanly
    for im in data.get("images", []):
        bv = old_bvs[im["bufferView"]]
        off = bv.get("byteOffset", 0)
        raw = bytes(bin_data[off : off + bv["byteLength"]])
        im["bufferView"] = append_bytes(raw)

    # Group primitives by (material, mode) preserving material order
    groups: dict[tuple[int | None, int], list[dict]] = {}
    for mesh in data.get("meshes", []):
        for prim in mesh.get("primitives", []):
            key = (prim.get("material"), prim.get("mode", 4))
            groups.setdefault(key, []).append(prim)

    new_meshes: list[dict] = []
    new_nodes: list[dict] = []
    for (mat_idx, mode), prims in groups.items():
        attr_names = sorted(prims[0]["attributes"].keys())
        merged_attrs: dict[str, list[np.ndarray]] = {a: [] for a in attr_names}
        merged_indices: list[np.ndarray] = []
        v_offset = 0

        for prim in prims:
            pos = _read_accessor(data, bin_data, prim["attributes"]["POSITION"])
            v_count = pos.shape[0]
            for a in attr_names:
                merged_attrs[a].append(_read_accessor(data, bin_data, prim["attributes"][a]))
            if "indices" in prim:
                idx_arr = _read_accessor(data, bin_data, prim["indices"]).astype(np.uint32) + v_offset
                merged_indices.append(idx_arr)
            v_offset += v_count

        prim_attrs: dict[str, int] = {}
        for a in attr_names:
            cat = np.concatenate(merged_attrs[a], axis=0).astype(np.float32)
            bv_idx = append_bytes(cat.tobytes(), target=34962)  # ARRAY_BUFFER
            acc_type = "VEC3" if cat.shape[1] == 3 else "VEC2"
            acc_dict: dict = {
                "bufferView": bv_idx,
                "componentType": 5126,
                "count": int(cat.shape[0]),
                "type": acc_type,
            }
            if a == "POSITION":
                acc_dict["min"] = [float(x) for x in cat.min(axis=0)]
                acc_dict["max"] = [float(x) for x in cat.max(axis=0)]
            new_accs.append(acc_dict)
            prim_attrs[a] = len(new_accs) - 1

        new_prim: dict = {"attributes": prim_attrs, "mode": mode}
        if mat_idx is not None:
            new_prim["material"] = mat_idx
        if merged_indices:
            cat_idx = np.concatenate(merged_indices, axis=0).astype(np.uint32)
            bv_idx = append_bytes(cat_idx.tobytes(), target=34963)  # ELEMENT_ARRAY_BUFFER
            new_accs.append(
                {
                    "bufferView": bv_idx,
                    "componentType": 5125,
                    "count": int(cat_idx.shape[0]),
                    "type": "SCALAR",
                }
            )
            new_prim["indices"] = len(new_accs) - 1

        mesh_idx = len(new_meshes)
        new_meshes.append({"name": f"material_{mat_idx}", "primitives": [new_prim]})
        new_nodes.append({"name": f"material_{mat_idx}", "mesh": mesh_idx})

    data["bufferViews"] = new_bvs
    data["accessors"] = new_accs
    data["meshes"] = new_meshes
    data["nodes"] = new_nodes
    if data.get("scenes"):
        data["scenes"][data.get("scene", 0)]["nodes"] = list(range(len(new_nodes)))

    return new_bin


def process_glb(
    src: Path,
    dst: Path,
    air_mat: int | None,
    stream_mat: int | None,
    meshlines_mat: int | None,
    air_transparency: tuple[float, float],
    stream_transparency: tuple[float, float],
    meshlines_transparency: float,
    air_gamma: float,
    stream_gamma: float,
    emissive_strength: float | None,
    strip_lights: bool,
    normalize_pct: tuple[float, float] | None,
    matte: bool = True,
    merge: bool = True,
    draco: bool = False,
) -> None:
    """Read a GLB file, apply transparency + emission settings, and write output GLB."""
    with src.open("rb") as f:
        magic, version, _ = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF" or version != 2:
            raise ValueError(f"{src} is not a valid glTF 2.0 binary (.glb) file.")
        json_len, json_type = struct.unpack("<I4s", f.read(8))
        if json_type != b"JSON":
            raise ValueError(f"{src}: expected JSON chunk, got {json_type!r}.")
        data = json.loads(f.read(json_len).decode("utf-8"))
        bin_len, bin_type = struct.unpack("<I4s", f.read(8))
        if bin_type != b"BIN\x00":
            raise ValueError(f"{src}: expected BIN chunk, got {bin_type!r}.")
        bin_data = bytearray(f.read(bin_len))

    materials = data.get("materials", [])
    air_idx, stream_idx = resolve_material_indices(materials, air_mat, stream_mat)

    # Auto-detect untextured meshlines material (mat[0] in 4-material exports)
    ml_idx = meshlines_mat
    if ml_idx is None and len(materials) == 4:
        if "baseColorTexture" not in materials[0].get("pbrMetallicRoughness", {}):
            ml_idx = 0

    if ml_idx is not None:
        apply_uniform_transparency(data, ml_idx, meshlines_transparency)

    # Make any opaque surface colormap material (e.g. mat[1] in 4-material export) emissive too
    for idx in range(len(materials)):
        if idx not in (air_idx, stream_idx, ml_idx):
            apply_emissive_to_material(data, idx, emissive_strength)

    air_u = apply_transparent_emissive_material(
        data, bin_data, air_idx, air_transparency, air_gamma, emissive_strength, normalize_pct, matte
    )
    stream_u = apply_transparent_emissive_material(
        data, bin_data, stream_idx, stream_transparency, stream_gamma, emissive_strength, normalize_pct, matte
    )

    if strip_lights:
        strip_punctual_lights(data)

    if merge:
        n_before = len(data.get("meshes", []))
        bin_data = merge_meshes_by_material(data, bin_data)
        n_after = len(data.get("meshes", []))
    else:
        n_before = n_after = len(data.get("meshes", []))

    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    data["buffers"][0]["byteLength"] = len(bin_data)

    json_bytes = json.dumps(data, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_data), b"BIN\x00"))
        f.write(bin_data)

    if draco:
        npx_exe = shutil.which("npx") or shutil.which("npx.cmd") or shutil.which("npx.ps1")
        if npx_exe is None:
            raise RuntimeError("--draco requested, but npx was not found on PATH.")
        tmp_dst = dst.with_suffix(".pre-draco.glb")
        dst.replace(tmp_dst)
        cmd = [npx_exe, "--yes", "@gltf-transform/cli", "draco", str(tmp_dst), str(dst)]
        subprocess.run(cmd, check=True)
        tmp_dst.unlink(missing_ok=True)

    final_mb = dst.stat().st_size / (1024 * 1024)
    print(
        f"Processed {src.name} -> {dst.name} ({final_mb:.2f} MB, meshes {n_before}->{n_after}) "
        f"[air=mat[{air_idx}] {air_transparency[0]:.0f}-{air_transparency[1]:.0f}% transp u=[{air_u[0]:.3f},{air_u[1]:.3f}], "
        f"stream=mat[{stream_idx}] {stream_transparency[0]:.0f}-{stream_transparency[1]:.0f}% transp u=[{stream_u[0]:.3f},{stream_u[1]:.3f}], "
        f"emissiveStrength={emissive_strength}]"
    )


def iter_glb_inputs(paths: Iterable[str], suffix: str) -> list[Path]:
    """Expand file/directory arguments into a list of source .glb files."""
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.glob("*.glb")):
                if suffix and child.stem.endswith(suffix):
                    continue
                files.append(child)
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"Input path not found: {p}")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Post-process COMSOL GLB exports with color-linked transparency and emission."
    )
    parser.add_argument("inputs", nargs="+", help="Input .glb file(s) or directories containing .glb files.")
    parser.add_argument("--suffix", default="-transparent", help="Output filename suffix (default: -transparent).")
    parser.add_argument("--in-place", action="store_true", help="Overwrite input .glb files in place.")
    parser.add_argument("--air-mat", type=int, default=None, help="Material index for air mesh (auto if omitted).")
    parser.add_argument("--stream-mat", type=int, default=None, help="Material index for streamlines (auto if omitted).")
    parser.add_argument("--meshlines-mat", type=int, default=None, help="Material index for surface meshlines (auto if omitted).")
    parser.add_argument(
        "--meshlines-transparency",
        type=float,
        default=90.0,
        help="Uniform transparency %% for surface meshlines (default: 90).",
    )
    parser.add_argument(
        "--air-transparency",
        type=float,
        nargs=2,
        default=(95.0, 100.0),
        metavar=("MIN_PCT", "MAX_PCT"),
        help="Transparency %% range for air mesh (default: 95 100).",
    )
    parser.add_argument(
        "--stream-transparency",
        type=float,
        nargs=2,
        default=(25.0, 75.0),
        metavar=("MIN_PCT", "MAX_PCT"),
        help="Transparency %% range for streamlines (default: 25 75).",
    )
    parser.add_argument("--air-gamma", type=float, default=1.6, help="Alpha ramp gamma for air (default: 1.6).")
    parser.add_argument("--stream-gamma", type=float, default=1.2, help="Alpha ramp gamma for streamlines (default: 1.2).")
    parser.add_argument(
        "--emissive-strength",
        type=float,
        default=2.5,
        help="KHR_materials_emissive_strength value; set 0 to disable emission (default: 2.5).",
    )
    parser.add_argument(
        "--keep-lights",
        action="store_true",
        help="Keep any KHR_lights_punctual lights instead of stripping them.",
    )
    parser.add_argument(
        "--normalize-pct",
        type=float,
        nargs=2,
        default=(2.0, 98.0),
        metavar=("LOW_PCT", "HIGH_PCT"),
        help="Normalize alpha ramp to [LOW_PCT, HIGH_PCT] percentiles of TEXCOORD_0 u (default: 2 98).",
    )
    parser.add_argument(
        "--no-normalize",
        action="store_true",
        help="Disable percentile normalization and map alpha across full u in [0, 1].",
    )
    parser.add_argument(
        "--keep-metallic",
        action="store_true",
        help="Keep COMSOL metallicRoughnessTexture on air/streamlines instead of forcing matte.",
    )
    parser.add_argument(
        "--no-merge",
        action="store_true",
        help="Do not merge mesh primitives sharing the same material.",
    )
    parser.add_argument(
        "--draco",
        action="store_true",
        help="Apply Draco mesh compression via npx @gltf-transform/cli draco.",
    )

    args = parser.parse_args()
    suffix = "" if args.in_place else args.suffix
    emissive = None if args.emissive_strength <= 0 else args.emissive_strength
    normalize_pct = None if args.no_normalize else tuple(args.normalize_pct)

    for src in iter_glb_inputs(args.inputs, suffix=args.suffix):
        dst = src if args.in_place else src.with_stem(f"{src.stem}{suffix}")
        process_glb(
            src=src,
            dst=dst,
            air_mat=args.air_mat,
            stream_mat=args.stream_mat,
            meshlines_mat=args.meshlines_mat,
            air_transparency=tuple(args.air_transparency),
            stream_transparency=tuple(args.stream_transparency),
            meshlines_transparency=args.meshlines_transparency,
            air_gamma=args.air_gamma,
            stream_gamma=args.stream_gamma,
            emissive_strength=emissive,
            strip_lights=not args.keep_lights,
            normalize_pct=normalize_pct,
            matte=not args.keep_metallic,
            merge=not args.no_merge,
            draco=args.draco,
        )


if __name__ == "__main__":
    main()
