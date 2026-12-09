"""
Blender 5.x script: Render multi-angle preview sheet (front-3/4, front, back,
right, left, wireframe) AND orthographic coordinate-grid views (front, side, back)
so Antigravity can inspect the model and measure exact XYZ positions for part splitting.

Usage:
    blender --background step1_clean.blend --python render_views.py -- \
        --out-dir renders --prefix step1 --grid
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Render inspection sheet and coordinate-grid orthographic views.")
    p.add_argument("--out-dir", required=True, help="Directory for output PNG images")
    p.add_argument("--prefix", default="check", help="Filename prefix")
    p.add_argument("--size", type=int, default=640, help="Per-view render resolution (square)")
    p.add_argument("--grid", action="store_true", help="Also render front/right/back ortho views with XYZ coordinate grid")
    p.add_argument("--wireframe", action="store_true", help="Include wireframe overlay render")
    return p.parse_args(argv)


def get_scene_mesh_bounds() -> tuple[list[bpy.types.Object], Vector, Vector]:
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    if not meshes:
        raise RuntimeError("No visible mesh objects in scene.")
    pts = []
    for o in meshes:
        pts.extend(o.matrix_world @ Vector(c) for c in o.bound_box)
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return meshes, min_v, max_v


def setup_lighting_and_render(size: int) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False

    # Neutral light-gray background for high contrast
    if scene.world is None:
        scene.world = bpy.data.worlds.new("RenderWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.17, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.8

    # Clean old helper lights/cameras
    for o in list(bpy.data.objects):
        if o.name.startswith("_REND_"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Three-point sun rig
    def add_sun(name: str, energy: float, rot_deg: tuple[float, float, float]) -> None:
        ld = bpy.data.lights.new(name=name, type="SUN")
        ld.energy = energy
        lo = bpy.data.objects.new(name=name, object_data=ld)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)

    add_sun("_REND_Key", 2.8, (55, 0, -35))
    add_sun("_REND_Fill", 1.2, (40, 0, 130))
    add_sun("_REND_Rim", 1.0, (120, 0, 180))

    cam_data = bpy.data.cameras.new("_REND_Cam")
    cam_obj = bpy.data.objects.new("_REND_Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def aim_camera(cam: bpy.types.Object, pos: Vector, target: Vector) -> None:
    cam.location = pos
    direction = target - pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_view(cam: bpy.types.Object, pos: Vector, target: Vector, out_path: Path, ortho_scale: float | None = None) -> None:
    if ortho_scale is not None:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho_scale
    else:
        cam.data.type = "PERSP"
        cam.data.lens = 50.0
    aim_camera(cam, pos, target)
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_wireframe_copy(meshes: list[bpy.types.Object], cam: bpy.types.Object, pos: Vector, target: Vector, out_path: Path) -> None:
    """Create temporary wireframe overlay copies to clearly inspect low-poly topology."""
    wire_mat = bpy.data.materials.new("_REND_WireMat")
    wire_mat.use_nodes = True
    bsdf = wire_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.04, 0.04, 0.06, 1.0)
        bsdf.inputs["Roughness"].default_value = 1.0

    temps = []
    for o in meshes:
        dup = o.copy()
        dup.data = o.data.copy()
        dup.name = f"_REND_WIRE_{o.name}"
        dup.data.materials.clear()
        dup.data.materials.append(wire_mat)
        mod = dup.modifiers.new("Wire", "WIREFRAME")
        mod.thickness = max(0.004, max(o.dimensions) * 0.0035)
        mod.offset = 0.002
        mod.use_replace = True
        bpy.context.scene.collection.objects.link(dup)
        temps.append(dup)

    render_view(cam, pos, target, out_path, ortho_scale=None)

    for dup in temps:
        me = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    bpy.data.materials.remove(wire_mat, do_unlink=True)


def draw_grid_overlay(img_path: Path, h_axis: str, h_min: float, h_max: float, v_axis: str, v_min: float, v_max: float, title: str) -> None:
    """Overlay crisp labelled stud coordinates onto an orthographic render using Pillow."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return

    img = Image.open(img_path).convert("RGBA")
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Choose clean step in studs (0.25, 0.5, 1.0, 2.0)
    span = max(abs(h_max - h_min), abs(v_max - v_min))
    step = 0.25 if span <= 2.5 else (0.5 if span <= 6.0 else (1.0 if span <= 14.0 else 2.0))

    def to_px_x(val: float) -> float:
        return (val - h_min) / (h_max - h_min) * w

    def to_px_y(val: float) -> float:
        return (1.0 - (val - v_min) / (v_max - v_min)) * h

    # Vertical lines (h_axis)
    lo_h, hi_h = min(h_min, h_max), max(h_min, h_max)
    v = math.ceil(lo_h / step) * step
    while v <= hi_h + 1e-6:
        px = to_px_x(v)
        is_zero = abs(v) < 1e-5
        color = (255, 100, 100, 170) if is_zero else (255, 255, 255, 70)
        draw.line([(px, 0), (px, h)], fill=color, width=2 if is_zero else 1)
        draw.text((px + 3, h - 16), f"{v:+.2g}", fill=(255, 240, 120, 230))
        v += step

    # Horizontal lines (v_axis)
    lo_v, hi_v = min(v_min, v_max), max(v_min, v_max)
    v = math.ceil(lo_v / step) * step
    while v <= hi_v + 1e-6:
        py = to_px_y(v)
        is_zero = abs(v) < 1e-5
        color = (100, 255, 140, 170) if is_zero else (255, 255, 255, 70)
        draw.line([(0, py), (w, py)], fill=color, width=2 if is_zero else 1)
        draw.text((4, py - 12), f"{v:.2g}", fill=(140, 255, 190, 230))
        v += step

    # Title banner
    draw.rectangle([(0, 0), (w, 22)], fill=(0, 0, 0, 165))
    draw.text((8, 4), f"{title} | horiz={h_axis}, vert={v_axis} (1 unit = 1 stud)", fill=(255, 255, 255, 255))

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(img_path)


def make_contact_sheet(paths: list[tuple[str, Path]], out_path: Path) -> None:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return

    imgs = [(label, Image.open(p).convert("RGB")) for label, p in paths if p.exists()]
    if not imgs:
        return
    w, h = imgs[0][1].size
    cols = 3
    rows = math.ceil(len(imgs) / cols)
    sheet = Image.new("RGB", (cols * w, rows * h), (25, 27, 32))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, im) in enumerate(imgs):
        r, c = divmod(idx, cols)
        x0, y0 = c * w, r * h
        sheet.paste(im, (x0, y0))
        draw.rectangle([(x0, y0), (x0 + 180, y0 + 22)], fill=(0, 0, 0))
        draw.text((x0 + 8, y0 + 5), label, fill=(255, 255, 255))

    sheet.save(out_path)


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    meshes, min_v, max_v = get_scene_mesh_bounds()
    center = (min_v + max_v) * 0.5
    dims = max_v - min_v
    radius = max(dims.x, dims.y, dims.z) * 0.5
    dist = max(radius * 3.2, 2.0)

    cam = setup_lighting_and_render(args.size)

    # Multi-angle sheet (Roblox front = -Y)
    views = [
        ("3/4 Front", center + Vector((dist * 0.72, -dist * 0.85, dist * 0.35))),
        ("Front (-Y)", center + Vector((0, -dist, 0))),
        ("Back (+Y)", center + Vector((0, dist, 0))),
        ("Right (+X)", center + Vector((dist, 0, 0))),
        ("Left (-X)", center + Vector((-dist, 0, 0))),
    ]

    rendered = []
    for label, pos in views:
        slug = label.lower().replace("/", "").replace(" ", "_").replace("(", "").replace(")", "")
        p = out_dir / f"{args.prefix}_{slug}.png"
        render_view(cam, pos, center, p)
        rendered.append((label, p))

    if args.wireframe:
        wp = out_dir / f"{args.prefix}_wireframe.png"
        render_wireframe_copy(meshes, cam, views[0][1], center, wp)
        rendered.append(("Wireframe", wp))

    sheet_path = out_dir / f"{args.prefix}_sheet.png"
    job = {
        "sheet": {
            "output": str(sheet_path),
            "entries": [{"label": label, "path": str(p)} for label, p in rendered],
        },
        "grids": [],
    }

    # Orthographic coordinate grids for measuring exact part cut coordinates
    if args.grid:
        ortho_scale = max(dims.x, dims.y, dims.z) * 1.25
        half = ortho_scale * 0.5

        p_front = out_dir / f"{args.prefix}_grid_front.png"
        render_view(cam, center + Vector((0, -dist, 0)), center, p_front, ortho_scale=ortho_scale)
        job["grids"].append({
            "path": str(p_front), "h_axis": "X", "h_min": center.x - half, "h_max": center.x + half,
            "v_axis": "Z", "v_min": center.z - half, "v_max": center.z + half, "title": "FRONT (-Y)",
        })

        p_side = out_dir / f"{args.prefix}_grid_right.png"
        render_view(cam, center + Vector((dist, 0, 0)), center, p_side, ortho_scale=ortho_scale)
        job["grids"].append({
            "path": str(p_side), "h_axis": "Y", "h_min": center.y - half, "h_max": center.y + half,
            "v_axis": "Z", "v_min": center.z - half, "v_max": center.z + half, "title": "RIGHT (+X)",
        })

        p_back = out_dir / f"{args.prefix}_grid_back.png"
        render_view(cam, center + Vector((0, dist, 0)), center, p_back, ortho_scale=ortho_scale)
        job["grids"].append({
            "path": str(p_back), "h_axis": "-X", "h_min": center.x + half, "h_max": center.x - half,
            "v_axis": "Z", "v_min": center.z - half, "v_max": center.z + half, "title": "BACK (+Y)",
        })

        print(f"[render_views] Grids saved: {p_front.name}, {p_side.name}, {p_back.name}")

    # Run Pillow post-processing via system Python (Blender's bundled Python lacks PIL)
    job_path = out_dir / f"_{args.prefix}_postjob.json"
    job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
    helper = Path(__file__).resolve().parent / "postprocess_renders.py"
    try:
        subprocess.run(["python", str(helper), str(job_path)], check=True)
    except Exception as exc:
        print(f"[render_views] Pillow post-process warning: {exc}")

    # Report triangle stats
    total_tris = 0
    for o in meshes:
        o.data.calc_loop_triangles()
        total_tris += len(o.data.loop_triangles)
    print(f"[render_views] Contact sheet: {sheet_path} | Meshes: {len(meshes)} | Total Tris: {total_tris}")


if __name__ == "__main__":
    main()
