"""
Blender 5.x script: Assign flat Roblox-style colorable parts from a JSON spec
and split into separate named Mesh objects (or keep as multi-material mesh).

Supports region primitives:
  - "box":    {"min": [x0,y0,z0], "max": [x1,y1,z1]}
  - "sphere": {"center": [x,y,z], "radius": r}
  - "ellipsoid": {"center": [x,y,z], "radii": [rx,ry,rz]}
  - "plane":  {"axis": "X"|"Y"|"Z", "op": ">" | "<", "value": v}
Each part can include "mirror_x": true to automatically mirror left/right features
(eyes, ears, claws, wings, horns) and optional "facing": "-Y"|"+Y"|"+X"|"-X"|"+Z"|"-Z"
so cuts only paint faces pointing toward that side!

Usage:
    blender --background step1_clean.blend --python split_parts.py -- \
        --spec parts.json --output step2_parts.blend
"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


FACING_VECTORS = {
    "-Y": Vector((0, -1, 0)),
    "+Y": Vector((0, 1, 0)),
    "+X": Vector((1, 0, 0)),
    "-X": Vector((-1, 0, 0)),
    "+Z": Vector((0, 0, 1)),
    "-Z": Vector((0, 0, -1)),
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Split Roblox mesh into colorable parts from JSON spec.")
    p.add_argument("--spec", required=True, help="JSON file describing base_color and parts list")
    p.add_argument("--output", required=True, help="Output .blend path")
    p.add_argument("--no-split", action="store_true", help="Assign materials only without separating into objects yet")
    return p.parse_args(argv)


def hex_to_rgba(hex_color: str) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return (0.75, 0.75, 0.75, 1.0)
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    # Convert sRGB to linear for Blender Principled BSDF
    def s2l(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (s2l(r), s2l(g), s2l(b), 1.0)


def make_flat_material(name: str, hex_color: str, roughness: float = 0.65, metallic: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_to_rgba(hex_color)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    # Store original sRGB hex for Roblox Luau palette export
    mat["roblox_hex"] = hex_color
    return mat


def point_in_region(pt: Vector, reg: dict, mirror_x: bool = False) -> bool:
    p = Vector((-pt.x if mirror_x else pt.x, pt.y, pt.z))
    rtype = reg.get("type", "box")
    if rtype == "box":
        lo = reg["min"]
        hi = reg["max"]
        return lo[0] <= p.x <= hi[0] and lo[1] <= p.y <= hi[1] and lo[2] <= p.z <= hi[2]
    if rtype == "sphere":
        c = Vector(reg["center"])
        return (p - c).length <= float(reg["radius"])
    if rtype == "ellipsoid":
        c = Vector(reg["center"])
        rx, ry, rz = (max(1e-5, float(v)) for v in reg["radii"])
        d = p - c
        return (d.x / rx) ** 2 + (d.y / ry) ** 2 + (d.z / rz) ** 2 <= 1.0
    if rtype == "plane":
        axis = reg["axis"].upper()
        val = float(reg["value"])
        coord = {"X": p.x, "Y": p.y, "Z": p.z}[axis]
        return coord >= val if reg.get("op", ">") in (">", ">=") else coord <= val
    return False


def matches_part(face_center: Vector, face_normal: Vector, part: dict) -> bool:
    facing = part.get("facing")
    if facing and facing in FACING_VECTORS:
        min_dot = float(part.get("facing_min_dot", 0.25))
        if face_normal.dot(FACING_VECTORS[facing]) < min_dot:
            return False

    regions = part.get("regions") or ([part["region"]] if "region" in part else [])
    if not regions:
        return False

    mirror = bool(part.get("mirror_x", False))
    mode = part.get("combine", "or")  # "or" = any region, "and" = all regions

    def check_one(do_mirror: bool) -> bool:
        if mode == "and":
            return all(point_in_region(face_center, r, do_mirror) for r in regions)
        return any(point_in_region(face_center, r, do_mirror) for r in regions)

    if check_one(False):
        return True
    if mirror and check_one(True):
        return True
    return False


def main() -> None:
    args = parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Find base mesh (join if multiple exist from an earlier run)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects found in scene.")

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()

    obj = bpy.context.view_layer.objects.active
    col = obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection

    asset_name = spec.get("name", "Asset")
    base_name = spec.get("base_part", "Body")
    base_color = spec.get("base_color", "#B8BDC7")
    base_rough = float(spec.get("base_roughness", 0.65))
    base_metal = float(spec.get("base_metallic", 0.0))

    obj.data.materials.clear()
    base_mat = make_flat_material(f"Part_{base_name}", base_color, base_rough, base_metal)
    obj.data.materials.append(base_mat)

    parts = spec.get("parts", [])
    part_names = [base_name]
    for p in parts:
        pname = p["name"]
        part_names.append(pname)
        mat = make_flat_material(
            f"Part_{pname}",
            p.get("color", "#FFFFFF"),
            float(p.get("roughness", 0.6)),
            float(p.get("metallic", 0.0)),
        )
        obj.data.materials.append(mat)

    # Assign material indices (later parts override earlier ones, like paint layers)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    mat_world = obj.matrix_world
    normal_mat = mat_world.to_3x3().inverted_safe().transposed()

    counts = {name: 0 for name in part_names}
    for f in bm.faces:
        f.material_index = 0
        wc = mat_world @ f.calc_center_median()
        wn = (normal_mat @ f.normal).normalized()
        for idx, p in enumerate(parts, start=1):
            if matches_part(wc, wn, p):
                f.material_index = idx
        counts[part_names[f.material_index]] += 1

    # Smooth out tiny 1-face isolated specks if requested
    if spec.get("denoise_islands", True):
        for _ in range(1):
            updates = []
            for f in bm.faces:
                neighbors = [nf.material_index for e in f.edges for nf in e.link_faces if nf != f]
                if neighbors and f.material_index not in neighbors:
                    most_common = max(set(neighbors), key=neighbors.count)
                    updates.append((f, most_common))
            for f, m_idx in updates:
                f.material_index = m_idx

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Recompute exact face counts after cleanup
    counts = {name: 0 for name in part_names}
    for poly in obj.data.polygons:
        counts[part_names[poly.material_index]] += 1

    if not args.no_split and len(parts) > 0:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")

        # Rename each separated object cleanly to <Asset>_<PartName> and keep only its own material
        for o in list(col.objects):
            if o.type != "MESH":
                continue
            if len(o.data.polygons) == 0:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            m_idx = o.data.polygons[0].material_index
            mat = o.data.materials[m_idx] if m_idx < len(o.data.materials) else base_mat
            short_part = mat.name.replace("Part_", "")
            o.name = f"{asset_name}_{short_part}"
            o.data.materials.clear()
            o.data.materials.append(mat)
            for poly in o.data.polygons:
                poly.material_index = 0
            # Keep every part's origin at world (0,0,0) so Roblox aligns all parts identically!
            bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    print(f"[split_parts] Saved {out_path}")
    for k, v in counts.items():
        print(f"  Part '{k}': {v} faces")


if __name__ == "__main__":
    main()
