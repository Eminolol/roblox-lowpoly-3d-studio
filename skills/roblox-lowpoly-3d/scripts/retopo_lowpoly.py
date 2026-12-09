"""
Blender 5.x script: Convert high-poly mesh/parts into clean Roblox low-poly
within a strict triangle budget (default: 1,000 - 4,000 triangles!).

Modes:
  - planar : Planar dissolve + Collapse Decimate preserving sharp/material boundaries,
             flat-shaded crisp low-poly look (ideal for props, pets, blocky/stylized assets, UGC).
  - quad   : QuadriFlow remesh for clean deformable quad topology (ideal for characters/NPCs
             that will be rigged/animated), preserving part colors via nearest-face transfer
             and enforcing the exact triangle budget.
  - hybrid : Pure Collapse Decimate preserving boundaries + optional smooth shading.

Usage:
    blender --background step2_parts.blend --python retopo_lowpoly.py -- \
        --output step3_lowpoly.blend --mode planar --target-tris 2500 --max-tris 4000
"""
import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils.bvhtree import BVHTree


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Low-poly retopology/decimation for Roblox (1k-4k tris).")
    p.add_argument("--output", required=True, help="Output .blend path")
    p.add_argument("--mode", choices=["planar", "quad", "hybrid"], default="planar", help="Retopo mode")
    p.add_argument("--target-tris", type=int, default=2500, help="Target total triangle count (default 2500)")
    p.add_argument("--min-tris", type=int, default=1000, help="Minimum desired total triangles")
    p.add_argument("--max-tris", type=int, default=4000, help="Hard maximum total triangles (4000 for Roblox UGC)")
    p.add_argument("--planar-angle", type=float, default=6.0, help="Planar dissolve angle in degrees (planar mode)")
    p.add_argument("--shade", choices=["auto", "flat", "smooth"], default="auto", help="Shading mode")
    p.add_argument("--preserve-split", action="store_true", default=True, help="Keep separate part objects after retopo")
    return p.parse_args(argv)


def count_tris(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def total_scene_tris(objs: list[bpy.types.Object]) -> int:
    return sum(count_tris(o) for o in objs)


def set_shading(obj: bpy.types.Object, smooth: bool) -> None:
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    obj.data.update()


def apply_collapse_decimate(obj: bpy.types.Object, target_tris: int) -> None:
    cur = count_tris(obj)
    if cur <= max(target_tris, 12):
        return
    ratio = max(0.005, min(0.99, target_tris / float(cur)))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("Decimate_Roblox", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    bpy.ops.object.modifier_apply(modifier=mod.name)


def clean_mesh_geometry(obj: bpy.types.Object) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def retopo_planar_or_hybrid(objs: list[bpy.types.Object], mode: str, target_tris: int, max_tris: int, planar_angle: float) -> list[bpy.types.Object]:
    """
    Join temporarily into one mesh with material slots so part boundaries stay
    watertight (zero cracks between Body and Eyes/Teeth!), decimate/dissolve
    preserving material borders, then split cleanly back into separate part objects!
    """
    col = objs[0].users_collection[0] if objs[0].users_collection else bpy.context.scene.collection
    was_split = len(objs) > 1
    name_by_mat = {}
    for o in objs:
        if o.data.materials:
            name_by_mat[o.data.materials[0].name] = o.name

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()

    merged = bpy.context.view_layer.objects.active
    clean_mesh_geometry(merged)

    if mode == "planar":
        # First collapse down close to target_tris (slightly above so planar dissolve cleans flat areas)
        pre_target = int(target_tris * 1.15)
        if count_tris(merged) > pre_target:
            mod = merged.modifiers.new("Decimate_Pre", "DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = max(0.005, min(0.99, pre_target / float(count_tris(merged))))
            mod.delimit = {"MATERIAL", "SHARP"}
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Gentle planar dissolve preserving material borders
        mod_p = merged.modifiers.new("Decimate_Planar", "DECIMATE")
        mod_p.decimate_type = "DISSOLVE"
        mod_p.angle_limit = math.radians(planar_angle)
        mod_p.delimit = {"MATERIAL", "SHARP"}
        bpy.ops.object.modifier_apply(modifier=mod_p.name)

    # Enforce target / hard cap strictly with Collapse Decimate preserving material borders
    for _ in range(3):
        cur = count_tris(merged)
        if cur <= max_tris and (cur <= int(target_tris * 1.08)):
            break
        desired = min(target_tris, max_tris)
        mod = merged.modifiers.new("Decimate_Budget", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(0.005, min(0.98, (desired * 0.96) / float(cur)))
        mod.delimit = {"MATERIAL"}
        bpy.ops.object.modifier_apply(modifier=mod.name)

    clean_mesh_geometry(merged)

    result_objs = [merged]
    if was_split and len(merged.data.materials) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        merged.select_set(True)
        bpy.context.view_layer.objects.active = merged
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")

        result_objs = []
        for o in list(col.objects):
            if o.type != "MESH":
                continue
            if len(o.data.polygons) == 0:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            m_idx = o.data.polygons[0].material_index
            mat = o.data.materials[m_idx]
            o.name = name_by_mat.get(mat.name, mat.name.replace("Part_", ""))
            o.data.materials.clear()
            o.data.materials.append(mat)
            for poly in o.data.polygons:
                poly.material_index = 0
            bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
            result_objs.append(o)

    return result_objs


def retopo_quad(objs: list[bpy.types.Object], target_tris: int, max_tris: int) -> list[bpy.types.Object]:
    """
    QuadriFlow remesh for clean deformable quad topology (characters / NPCs),
    then transfer part materials back from the original mesh via BVH nearest-face
    and split cleanly into separate colorable parts!
    """
    col = objs[0].users_collection[0] if objs[0].users_collection else bpy.context.scene.collection
    was_split = len(objs) > 1
    name_by_mat = {}
    for o in objs:
        if o.data.materials:
            name_by_mat[o.data.materials[0].name] = o.name

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()

    src = bpy.context.view_layer.objects.active
    clean_mesh_geometry(src)

    # Duplicate source as reference for material transfer
    ref = src.copy()
    ref.data = src.data.copy()
    ref.name = "_RETOPO_REF"
    col.objects.link(ref)

    # QuadriFlow expects target_faces in QUADS (1 quad = 2 tris!)
    target_quads = max(250, min(target_tris // 2, (max_tris // 2) - 50))
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    bpy.context.view_layer.objects.active = src

    qflow_ok = False
    for attempt in range(2):
        try:
            if attempt == 1:
                # Make raw AI meshes strictly manifold via fine Voxel Remesh before QuadriFlow
                max_dim = max(src.dimensions.x, src.dimensions.y, src.dimensions.z, 1.0)
                rm = src.modifiers.new("Manifold_Voxel", "REMESH")
                rm.mode = "VOXEL"
                rm.voxel_size = max(0.015, max_dim / 140.0)
                bpy.ops.object.modifier_apply(modifier=rm.name)
            res = bpy.ops.object.quadriflow_remesh(
                use_mesh_symmetry=True,
                use_preserve_sharp=True,
                use_preserve_boundary=True,
                smooth_normals=True,
                mode="FACES",
                target_faces=target_quads,
            )
            qflow_ok = ("FINISHED" in res) and count_tris(src) > 50 and len(src.data.polygons) < count_tris(src)
            if qflow_ok:
                break
        except Exception as exc:
            print(f"[retopo_lowpoly] QuadriFlow attempt {attempt + 1} notice: {exc}")

    if not qflow_ok:
        print("[retopo_lowpoly] Using Collapse Decimate fallback for non-manifold input.")
        apply_collapse_decimate(src, target_tris)

    # Enforce hard triangle cap if QuadriFlow overshot slightly
    if count_tris(src) > max_tris:
        apply_collapse_decimate(src, int(max_tris * 0.95))

    # Transfer part materials back from reference mesh via BVHTree
    if len(ref.data.materials) > 1:
        src.data.materials.clear()
        for m in ref.data.materials:
            src.data.materials.append(m)

        bm_ref = bmesh.new()
        bm_ref.from_mesh(ref.data)
        bm_ref.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(bm_ref)

        bm_src = bmesh.new()
        bm_src.from_mesh(src.data)
        for f in bm_src.faces:
            _, _, face_idx, _ = bvh.find_nearest(f.calc_center_median())
            if face_idx is not None:
                f.material_index = bm_ref.faces[face_idx].material_index
        bm_src.to_mesh(src.data)
        bm_src.free()
        bm_ref.free()
        src.data.update()

    # Delete reference mesh
    ref_me = ref.data
    bpy.data.objects.remove(ref, do_unlink=True)
    bpy.data.meshes.remove(ref_me, do_unlink=True)

    result_objs = [src]
    if was_split and len(src.data.materials) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        src.select_set(True)
        bpy.context.view_layer.objects.active = src
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="MATERIAL")
        bpy.ops.object.mode_set(mode="OBJECT")

        result_objs = []
        for o in list(col.objects):
            if o.type != "MESH":
                continue
            if len(o.data.polygons) == 0:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            m_idx = o.data.polygons[0].material_index
            mat = o.data.materials[m_idx]
            o.name = name_by_mat.get(mat.name, mat.name.replace("Part_", ""))
            o.data.materials.clear()
            o.data.materials.append(mat)
            for poly in o.data.polygons:
                poly.material_index = 0
            bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
            result_objs.append(o)

    return result_objs


def main() -> None:
    args = parse_args()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    if not objs:
        raise RuntimeError("No mesh objects in scene.")

    before_tris = total_scene_tris(objs)

    if args.mode == "quad":
        result_objs = retopo_quad(objs, args.target_tris, args.max_tris)
    else:
        result_objs = retopo_planar_or_hybrid(objs, args.mode, args.target_tris, args.max_tris, args.planar_angle)

    smooth = (args.shade == "smooth") or (args.shade == "auto" and args.mode == "quad")
    for o in result_objs:
        set_shading(o, smooth)

    after_tris = total_scene_tris(result_objs)
    after_faces = sum(len(o.data.polygons) for o in result_objs)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    status = "OK" if args.min_tris <= after_tris <= args.max_tris else "WARNING_OUT_OF_RANGE"
    print(
        f"[retopo_lowpoly] Saved {out_path} ({status})\n"
        f"  Mode: {args.mode} | Shading: {'smooth' if smooth else 'flat'}\n"
        f"  Before: {before_tris} tris -> After: {after_tris} tris ({after_faces} faces)\n"
        f"  Budget: [{args.min_tris}, {args.max_tris}] tris"
    )
    for o in sorted(result_objs, key=lambda x: x.name):
        print(f"    - {o.name}: {count_tris(o)} tris ({len(o.data.polygons)} faces)")


if __name__ == "__main__":
    main()
