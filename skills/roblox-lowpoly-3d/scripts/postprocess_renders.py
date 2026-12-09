"""
Standalone Pillow post-processor called by render_views.py (via system Python)
to draw labelled XYZ stud coordinate grids onto orthographic renders and build
the 3x2 multi-angle contact sheet.
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def draw_grid_overlay(
    img_path: Path,
    h_axis: str,
    h_min: float,
    h_max: float,
    v_axis: str,
    v_min: float,
    v_max: float,
    title: str,
) -> None:
    if not img_path.exists():
        return
    img = Image.open(img_path).convert("RGBA")
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    span = max(abs(h_max - h_min), abs(v_max - v_min))
    step = 0.25 if span <= 2.5 else (0.5 if span <= 6.0 else (1.0 if span <= 14.0 else 2.0))

    def to_px_x(val: float) -> float:
        return (val - h_min) / (h_max - h_min) * w

    def to_px_y(val: float) -> float:
        return (1.0 - (val - v_min) / (v_max - v_min)) * h

    lo_h, hi_h = min(h_min, h_max), max(h_min, h_max)
    v = math.ceil(lo_h / step) * step
    while v <= hi_h + 1e-6:
        px = to_px_x(v)
        is_zero = abs(v) < 1e-5
        color = (255, 95, 95, 190) if is_zero else (255, 255, 255, 85)
        draw.line([(px, 0), (px, h)], fill=color, width=2 if is_zero else 1)
        draw.text((px + 3, h - 16), f"{v:+.2g}", fill=(255, 240, 120, 240))
        v += step

    lo_v, hi_v = min(v_min, v_max), max(v_min, v_max)
    v = math.ceil(lo_v / step) * step
    while v <= hi_v + 1e-6:
        py = to_px_y(v)
        is_zero = abs(v) < 1e-5
        color = (95, 255, 145, 190) if is_zero else (255, 255, 255, 85)
        draw.line([(0, py), (w, py)], fill=color, width=2 if is_zero else 1)
        draw.text((4, py - 12), f"{v:.2g}", fill=(140, 255, 190, 240))
        v += step

    draw.rectangle([(0, 0), (w, 22)], fill=(0, 0, 0, 180))
    draw.text((8, 4), f"{title} | horiz={h_axis}, vert={v_axis} (studs)", fill=(255, 255, 255, 255))

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(img_path)


def make_contact_sheet(entries: list[dict], out_path: Path) -> None:
    imgs = []
    for item in entries:
        p = Path(item["path"])
        if p.exists():
            imgs.append((item["label"], Image.open(p).convert("RGB")))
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
    job_path = Path(sys.argv[1])
    job = json.loads(job_path.read_text(encoding="utf-8"))

    for g in job.get("grids", []):
        draw_grid_overlay(
            Path(g["path"]),
            g["h_axis"],
            g["h_min"],
            g["h_max"],
            g["v_axis"],
            g["v_min"],
            g["v_max"],
            g["title"],
        )

    if job.get("sheet"):
        make_contact_sheet(job["sheet"]["entries"], Path(job["sheet"]["output"]))

    try:
        job_path.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    main()
