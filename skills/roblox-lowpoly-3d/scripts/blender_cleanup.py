"""
Blender 5.x script: Import raw 3D mesh (.glb/.obj/.fbx), clean floating chips,
orient front toward -Y, place bottom on Z=0, center X/Y at 0, scale to target
Roblox height/size in studs (1 Blender unit = 1 stud), recalculate normals,
and save a clean working .blend file.

Usage:
    blender --background --python blender_cleanup.py -- \
        --input raw_shape.glb --output step1_clean.blend --name PetBear \
        --height-studs 4.0 --rot-z 0
"""
import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Clean and normalize raw mesh for Roblox in Blender.")
    p.add_argument("--input", required=True, help="Input mesh (.glb, .gltf, .obj, .fbx, .stl)")
    p.add_argument("--output", required=True, help="Output .blend path")
    p.add_argument("--name", default="RobloxAsset", help="Asset / collection name")
    p.add_argument("--height-studs", type=float, default=4.0, help="Target Z height in Roblox studs (1 unit = 1 stud)")
    p.add_argument("--max-dim-studs", type=float, default=0.0, help="If >0, scale largest dimension instead of Z height")
    p.add_argument("--rot-x", type=float, default=0.0, help="Extra X rotation in degrees before normalizing")
    p.add_argument("--rot-y", type=float, default=0.0, help="Extra Y rotation in degrees before normalizing")
    p.add_argument("--rot-z", type=float, default=0.0, help="Extra Z rotation in degrees so front faces -Y")
    p.add_argument("--min-island-ratio", type=float, default=0.008, help="Drop loose islands smaller than this fraction of main island")
    p.add_argument("--merge-dist", type=float, default=0.0005, help="Merge-by-distance threshold")
    return p.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_mesh(path: Path) -> list[bpy.types.Object]:
    ext = path.suffix.lower()
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported input format: {ext}")
    return [obj for obj in bpy.data.objects if obj not in before and obj.type == "MESH"]


def remove_small_islands(obj: bpy.types.Object, min_ratio: float) -> int:
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Merge close vertices first
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)

    visited = set()
    islands = []
    for f in bm.faces:
        if f in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        islands.append(comp)

    removed = 0
    if len(islands) > 1:
        islands.sort(key=len, reverse=True)
        main_size = len(islands[0])
        threshold = max(12, int(main_size * min_ratio))
        faces_to_delete = []
        for isl in islands[1:]:
            if len(isl) < threshold:
                faces_to_delete.extend(isl)
                removed += 1
        if faces_to_delete:
            bmesh.ops.delete(bm, geom=faces_to_delete, context="FACES")

    # Delete loose verts/edges
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    return removed


def compute_world_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    min_v = Vector((min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)))
    max_v = Vector((max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)))
    return min_v, max_v


def count_tris(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def main() -> None:
    args = parse_args()
    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    clear_scene()

    # Create target collection
    col = bpy.data.collections.new(f"COL_{args.name}")
    bpy.context.scene.collection.children.link(col)

    meshes = import_mesh(in_path)
    if not meshes:
        raise RuntimeError(f"No mesh objects found in {in_path}")

    # Clear parent transforms while keeping world transforms, then join into single working mesh
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        world_mat = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world_mat
        obj.select_set(True)

    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()

    obj = bpy.context.view_layer.objects.active
    obj.name = f"{args.name}_Base"

    # Remove non-mesh leftover empties/armatures
    for other in list(bpy.data.objects):
        if other != obj:
            bpy.data.objects.remove(other, do_unlink=True)

    # Link solely to COL_<Name>
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)

    # Apply existing transforms
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Strip imported AI materials/textures so we work cleanly with flat part colors
    obj.data.materials.clear()
    base_mat = bpy.data.materials.new(name="Mat_Body")
    base_mat.use_nodes = True
    bsdf = base_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.72, 0.74, 0.78, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.65
    obj.data.materials.append(base_mat)

    # Optional user rotation to make front face -Y
    if any((args.rot_x, args.rot_y, args.rot_z)):
        obj.rotation_euler = (
            math.radians(args.rot_x),
            math.radians(args.rot_y),
            math.radians(args.rot_z),
        )
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # Remove loose floating chips & fix normals
    removed_islands = remove_small_islands(obj, args.min_island_ratio)

    # Scale to target Roblox studs (1 Blender unit = 1 stud)
    min_v, max_v = compute_world_bounds(obj)
    dims = max_v - min_v
    if args.max_dim_studs > 0:
        cur = max(dims.x, dims.y, dims.z)
        target = args.max_dim_studs
    else:
        cur = dims.z
        target = args.height_studs

    if cur > 1e-6:
        scale_factor = target / cur
        obj.scale = (scale_factor, scale_factor, scale_factor)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Center X/Y on 0, sit bottom on Z = 0
    min_v, max_v = compute_world_bounds(obj)
    cx = (min_v.x + max_v.x) * 0.5
    cy = (min_v.y + max_v.y) * 0.5
    obj.location = (-cx, -cy, -min_v.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Final bounds & stats
    min_v, max_v = compute_world_bounds(obj)
    dims = max_v - min_v
    tris = count_tris(obj)
    faces = len(obj.data.polygons)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    print(
        f"[blender_cleanup] Saved {out_path}\n"
        f"  Object: {obj.name} | Removed floaters: {removed_islands}\n"
        f"  Faces: {faces} | Triangles: {tris}\n"
        f"  Bounds (studs): X=[{min_v.x:.2f}, {max_v.x:.2f}], "
        f"Y=[{min_v.y:.2f}, {max_v.y:.2f}], Z=[{min_v.z:.2f}, {max_v.z:.2f}]\n"
        f"  Dimensions (studs): {dims.x:.2f} W x {dims.y:.2f} D x {dims.z:.2f} H"
    )


if __name__ == "__main__":
    main()
