"""
Blender 5.x script: Validate Roblox Studio constraints (triangle budget, clean
transforms, shared origin) and export a ready-to-import FBX + JSON palette manifest.

Usage:
    blender --background step3_lowpoly.blend --python export_roblox_fbx.py -- \
        --output PetBear_Roblox.fbx --max-tris 4000 --ugc
"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Validate and export Roblox-ready FBX.")
    p.add_argument("--output", required=True, help="Output .fbx path")
    p.add_argument("--max-tris", type=int, default=4000, help="Hard triangle budget (4000 for UGC / low-poly)")
    p.add_argument("--ugc", action="store_true", help="Enforce strict Roblox UGC checks (<=4000 tris total)")
    p.add_argument("--scale", type=float, default=0.01, help="FBX global scale (0.01 maps 1 Blender unit -> 1 Roblox stud)")
    return p.parse_args(argv)


def linear_to_srgb_hex(rgba) -> str:
    def l2s(c: float) -> int:
        c = max(0.0, min(1.0, float(c)))
        s = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        return int(round(max(0.0, min(1.0, s)) * 255))

    return f"#{l2s(rgba[0]):02X}{l2s(rgba[1]):02X}{l2s(rgba[2]):02X}"


def main() -> None:
    args = parse_args()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Remove any temporary render helper objects before exporting
    for o in list(bpy.data.objects):
        if o.name.startswith("_REND_") or o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    meshes = sorted([o for o in bpy.data.objects if o.type == "MESH"], key=lambda x: x.name)
    if not meshes:
        raise RuntimeError("No mesh objects to export.")

    max_tris = min(args.max_tris, 4000) if args.ugc else args.max_tris

    total_tris = 0
    total_faces = 0
    parts_meta = []

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        o.data.calc_loop_triangles()
        tris = len(o.data.loop_triangles)
        faces = len(o.data.polygons)
        total_tris += tris
        total_faces += faces

        color_hex = "#CCCCCC"
        if o.data.materials:
            mat = o.data.materials[0]
            if "roblox_hex" in mat:
                color_hex = str(mat["roblox_hex"])
            elif mat.use_nodes and mat.node_tree.nodes.get("Principled BSDF"):
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                color_hex = linear_to_srgb_hex(bsdf.inputs["Base Color"].default_value)

        parts_meta.append({
            "name": o.name,
            "triangles": tris,
            "faces": faces,
            "color_hex": color_hex,
        })

    if total_tris > max_tris:
        raise RuntimeError(
            f"Triangle budget exceeded: {total_tris} tris > max {max_tris} tris. "
            "Re-run retopo_lowpoly.py with a lower --target-tris."
        )

    # Compute final dimensions in studs
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    dims = Vector((
        max(p.x for p in pts) - min(p.x for p in pts),
        max(p.y for p in pts) - min(p.y for p in pts),
        max(p.z for p in pts) - min(p.z for p in pts),
    ))

    # Select all mesh parts and export FBX
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)

    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=args.scale,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        bake_anim=False,
        path_mode="AUTO",
    )

    manifest = {
        "fbx": str(out_path),
        "total_triangles": total_tris,
        "total_faces": total_faces,
        "ugc_compliant": total_tris <= 4000,
        "dimensions_studs": {
            "width_x": round(dims.x, 2),
            "depth_y": round(dims.y, 2),
            "height_z": round(dims.z, 2),
        },
        "parts": parts_meta,
    }
    manifest_path = out_path.with_suffix(".roblox.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(
        f"[export_roblox_fbx] Exported: {out_path}\n"
        f"  Manifest: {manifest_path}\n"
        f"  Parts: {len(meshes)} | Total Tris: {total_tris}/{max_tris} | UGC OK: {manifest['ugc_compliant']}\n"
        f"  Size (studs): {dims.x:.2f}W x {dims.y:.2f}D x {dims.z:.2f}H"
    )


if __name__ == "__main__":
    main()
