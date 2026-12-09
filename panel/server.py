"""
Local Web Panel Server for Roblox Low-Poly 3D Studio
(Hunyuan3D-2 + Headless Blender 5.x -> Roblox Studio).

Zero third-party Python dependencies beyond stdlib + Pillow.
Auto-detects Blender, Hunyuan3D-2 WinPortable, repo skill scripts, and examples/.
"""
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parent
STATIC_DIR = APP_DIR / "static"


def detect_blender() -> str:
    env_b = os.environ.get("BLENDER_EXE")
    if env_b and Path(env_b).exists():
        return env_b
    which_b = shutil.which("blender")
    if which_b:
        return which_b
    candidates = [
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe"),
        Path(r"D:\SteamLibrary\steamapps\common\Blender\blender.exe"),
        Path("/Applications/Blender.app/Contents/MacOS/Blender"),
    ]
    bf_root = Path(r"C:\Program Files\Blender Foundation")
    if bf_root.exists():
        candidates.extend(sorted(bf_root.glob("Blender*/blender.exe"), reverse=True))
    for c in candidates:
        if c.exists():
            return str(c)
    return "blender"


def detect_hy3d_root() -> str:
    candidates = [
        os.environ.get("HY3D_ROOT"),
        r"D:\AI\Hunyuan3D2_WinPortable",
        r"C:\AI\Hunyuan3D2_WinPortable",
        r"D:\Hunyuan3D2_WinPortable",
        r"C:\Hunyuan3D2_WinPortable",
        str(REPO_ROOT / "Hunyuan3D2_WinPortable"),
    ]
    for c in candidates:
        if c and (Path(c) / "python_standalone" / "python.exe").exists():
            return c
    return os.environ.get("HY3D_ROOT", "")


def detect_skill_scripts() -> Path:
    repo_scripts = REPO_ROOT / "skills" / "roblox-lowpoly-3d" / "scripts"
    if repo_scripts.exists():
        return repo_scripts
    global_scripts = Path.home() / ".gemini" / "config" / "skills" / "roblox-lowpoly-3d" / "scripts"
    return global_scripts


BLENDER_EXE = detect_blender()
HY3D_ROOT = detect_hy3d_root()
SKILL_SCRIPTS = detect_skill_scripts()
ASSETS_ROOT = Path(os.environ.get("ROBLOX_ASSETS_ROOT", str(REPO_ROOT / "examples"))).resolve()
ASSETS_ROOT.mkdir(parents=True, exist_ok=True)

JOB_LOCK = threading.Lock()
JOB_STATE = {
    "running": False,
    "project": None,
    "step": "idle",
    "step_index": 0,
    "total_steps": 5,
    "status": "idle",
    "error": None,
    "started_at": None,
    "finished_at": None,
    "logs": [],
}


def append_log(line: str) -> None:
    ts = time.strftime("%H:%M:%S")
    with JOB_LOCK:
        JOB_STATE["logs"].append(f"[{ts}] {line}")
        if len(JOB_STATE["logs"]) > 600:
            JOB_STATE["logs"] = JOB_STATE["logs"][-600:]


def set_job_step(step: str, idx: int) -> None:
    with JOB_LOCK:
        JOB_STATE["step"] = step
        JOB_STATE["step_index"] = idx


def run_cmd_stream(cmd: list[str], cwd: Path | None = None) -> int:
    append_log("$ " + " ".join(str(c) for c in cmd))
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if HY3D_ROOT:
        env["HY3D_ROOT"] = HY3D_ROOT
    proc = subprocess.Popen(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.rstrip()
        if line:
            append_log(line)
    return proc.wait()


def export_preview_glb(blend_path: Path, glb_path: Path) -> None:
    expr = (
        f"import bpy; "
        f"bpy.ops.export_scene.gltf(filepath=r'{glb_path}', export_format='GLB', "
        f"export_materials='EXPORT', export_yup=True)"
    )
    run_cmd_stream([BLENDER_EXE, "--background", str(blend_path), "--python-expr", expr])


def inspect_project(proj_dir: Path) -> dict:
    name = proj_dir.name
    renders_dir = proj_dir / "renders"

    def rel_if_exists(p: Path) -> str | None:
        return f"/files/{urllib.parse.quote(name)}/{urllib.parse.quote(p.relative_to(proj_dir).as_posix())}" if p.exists() else None

    final_sheet = None
    for cand in ("final_v2_sheet.png", "final_sheet.png"):
        if (renders_dir / cand).exists():
            final_sheet = rel_if_exists(renders_dir / cand)
            break

    manifest_data = None
    fbx_url = None
    fbx_path = None
    for mf in sorted(proj_dir.glob("*.roblox.json")):
        try:
            manifest_data = json.loads(mf.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    for fbx in sorted(proj_dir.glob("*_Roblox.fbx")):
        fbx_url = rel_if_exists(fbx)
        fbx_path = str(fbx)
        break

    parts_spec = None
    parts_file = proj_dir / "parts.json"
    if parts_file.exists():
        try:
            parts_spec = json.loads(parts_file.read_text(encoding="utf-8-sig"))
        except Exception:
            pass

    ref_img = None
    for cand in ("ref_padded.png", "ref.png", "ref.jpg", "reference.png"):
        if (proj_dir / cand).exists():
            ref_img = rel_if_exists(proj_dir / cand)
            break

    steps_done = {
        "step1_raw": (proj_dir / "01_raw.glb").exists() or (proj_dir / "ref_padded.png").exists(),
        "step2_clean": (proj_dir / "02_clean.blend").exists() or (renders_dir / "step2_grid_front.png").exists(),
        "step3_parts": (proj_dir / "03_parts.blend").exists() or parts_file.exists(),
        "step4_lowpoly": (proj_dir / "04_lowpoly.blend").exists() or (proj_dir / "04_lowpoly_preview.glb").exists(),
        "step5_fbx": fbx_url is not None,
    }

    renders = {
        "step2_sheet": rel_if_exists(renders_dir / "step2_sheet.png"),
        "grid_front": rel_if_exists(renders_dir / "step2_grid_front.png"),
        "grid_right": rel_if_exists(renders_dir / "step2_grid_right.png"),
        "grid_back": rel_if_exists(renders_dir / "step2_grid_back.png"),
        "final_sheet": final_sheet,
        "final_wireframe": rel_if_exists(renders_dir / "final_v2_wireframe.png") or rel_if_exists(renders_dir / "final_wireframe.png"),
    }

    return {
        "name": name,
        "path": str(proj_dir),
        "ref_image": ref_img,
        "raw_glb": rel_if_exists(proj_dir / "01_raw.glb"),
        "lowpoly_glb": rel_if_exists(proj_dir / "04_lowpoly_preview.glb"),
        "fbx_url": fbx_url,
        "fbx_path": fbx_path,
        "blend_path": str(proj_dir / "04_lowpoly.blend") if (proj_dir / "04_lowpoly.blend").exists() else None,
        "manifest": manifest_data,
        "parts_spec": parts_spec,
        "renders": renders,
        "steps_done": steps_done,
        "updated_at": proj_dir.stat().st_mtime,
    }


def list_projects() -> list[dict]:
    items = []
    if ASSETS_ROOT.exists():
        for d in sorted(ASSETS_ROOT.iterdir(), key=lambda p: p.name.lower()):
            if d.is_dir() and not d.name.startswith("_"):
                items.append(inspect_project(d))
    return items


def run_full_pipeline_thread(params: dict) -> None:
    proj_name = params["name"]
    proj_dir = ASSETS_ROOT / proj_name
    proj_dir.mkdir(parents=True, exist_ok=True)
    renders_dir = proj_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    try:
        model_preset = params.get("model", "mini")
        seed = int(params.get("seed", 42))
        octree = int(params.get("octree", 256))
        height_studs = float(params.get("height_studs", 4.0))
        rot_z = float(params.get("rot_z", 0.0))
        mode = params.get("mode", "planar")
        target_tris = int(params.get("target_tris", 2200))
        max_tris = int(params.get("max_tris", 4000))
        ugc = bool(params.get("ugc", False))
        skip_hy3d = bool(params.get("skip_hy3d", False))

        if not skip_hy3d:
            set_job_step("Step 1/5: Generating base 3D mesh with Hunyuan3D-2...", 1)
            ref_path = proj_dir / "ref_padded.png"
            code = run_cmd_stream([
                sys.executable,
                SKILL_SCRIPTS / "hy3d_shape.py",
                "--image", ref_path,
                "--output", proj_dir / "01_raw.glb",
                "--model", model_preset,
                "--octree", str(octree),
                "--seed", str(seed),
            ])
            if code != 0:
                raise RuntimeError(f"hy3d_shape.py failed with exit code {code}")

        set_job_step("Step 2/5: Cleaning mesh, orienting -Y, and scaling to studs...", 2)
        in_mesh = proj_dir / "01_raw.glb"
        if not in_mesh.exists():
            in_mesh = proj_dir / "04_lowpoly_preview.glb"
        code = run_cmd_stream([
            BLENDER_EXE, "--background",
            "--python", SKILL_SCRIPTS / "blender_cleanup.py",
            "--",
            "--input", in_mesh,
            "--output", proj_dir / "02_clean.blend",
            "--name", proj_name,
            "--height-studs", str(height_studs),
            "--rot-z", str(rot_z),
        ])
        if code != 0:
            raise RuntimeError(f"blender_cleanup.py failed ({code})")

        code = run_cmd_stream([
            BLENDER_EXE, "--background", proj_dir / "02_clean.blend",
            "--python", SKILL_SCRIPTS / "render_views.py",
            "--",
            "--out-dir", renders_dir,
            "--prefix", "step2",
            "--grid", "--size", "512",
        ])
        if code != 0:
            raise RuntimeError(f"render_views.py (step2) failed ({code})")

        parts_file = proj_dir / "parts.json"
        if parts_file.exists():
            set_job_step("Step 3/5: Splitting colorable parts from parts.json...", 3)
            code = run_cmd_stream([
                BLENDER_EXE, "--background", proj_dir / "02_clean.blend",
                "--python", SKILL_SCRIPTS / "split_parts.py",
                "--",
                "--spec", parts_file,
                "--output", proj_dir / "03_parts.blend",
            ])
            if code != 0:
                raise RuntimeError(f"split_parts.py failed ({code})")
            retopo_in = proj_dir / "03_parts.blend"
        else:
            set_job_step("Step 3/5: Skipping split (no parts.json yet)...", 3)
            retopo_in = proj_dir / "02_clean.blend"

        set_job_step(f"Step 4/5: Low-Poly retopo ({mode}, target {target_tris} tris)...", 4)
        code = run_cmd_stream([
            BLENDER_EXE, "--background", retopo_in,
            "--python", SKILL_SCRIPTS / "retopo_lowpoly.py",
            "--",
            "--output", proj_dir / "04_lowpoly.blend",
            "--mode", mode,
            "--target-tris", str(target_tris),
            "--min-tris", "1000",
            "--max-tris", str(max_tris),
        ])
        if code != 0:
            raise RuntimeError(f"retopo_lowpoly.py failed ({code})")

        set_job_step("Step 5/5: Exporting Roblox FBX + preview GLB + wireframe sheet...", 5)
        fbx_cmd = [
            BLENDER_EXE, "--background", proj_dir / "04_lowpoly.blend",
            "--python", SKILL_SCRIPTS / "export_roblox_fbx.py",
            "--",
            "--output", proj_dir / f"{proj_name}_Roblox.fbx",
            "--max-tris", str(max_tris),
        ]
        if ugc:
            fbx_cmd.append("--ugc")
        code = run_cmd_stream(fbx_cmd)
        if code != 0:
            raise RuntimeError(f"export_roblox_fbx.py failed ({code})")

        export_preview_glb(proj_dir / "04_lowpoly.blend", proj_dir / "04_lowpoly_preview.glb")

        code = run_cmd_stream([
            BLENDER_EXE, "--background", proj_dir / "04_lowpoly.blend",
            "--python", SKILL_SCRIPTS / "render_views.py",
            "--",
            "--out-dir", renders_dir,
            "--prefix", "final_v2",
            "--wireframe", "--size", "512",
        ])
        if code != 0:
            raise RuntimeError(f"render_views.py (final) failed ({code})")

        append_log("[DONE] Pipeline finished successfully.")
        with JOB_LOCK:
            JOB_STATE["running"] = False
            JOB_STATE["status"] = "done"
            JOB_STATE["step"] = "Completed"
            JOB_STATE["finished_at"] = time.time()
    except Exception as exc:
        append_log(f"[ERROR] {exc}")
        with JOB_LOCK:
            JOB_STATE["running"] = False
            JOB_STATE["status"] = "error"
            JOB_STATE["error"] = str(exc)
            JOB_STATE["finished_at"] = time.time()


class PanelHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def send_json(self, data: dict | list, status: int = 200) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def serve_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404, "File not found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix.lower() == ".glb":
            ctype = "model/gltf-binary"
        elif not ctype:
            ctype = "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            return self.serve_file(STATIC_DIR / "index.html")
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            target = (STATIC_DIR / rel).resolve()
            if STATIC_DIR.resolve() in target.parents or target == STATIC_DIR.resolve():
                return self.serve_file(target)
            return self.send_error(403)
        if path.startswith("/files/"):
            rel = urllib.parse.unquote(path[len("/files/"):])
            target = (ASSETS_ROOT / rel).resolve()
            if ASSETS_ROOT.resolve() in target.parents:
                return self.serve_file(target)
            return self.send_error(403)

        if path == "/api/status":
            return self.send_json({
                "blender_ok": Path(BLENDER_EXE).exists() or shutil.which(BLENDER_EXE) is not None,
                "blender_path": BLENDER_EXE,
                "hy3d_ok": bool(HY3D_ROOT) and (Path(HY3D_ROOT) / "python_standalone" / "python.exe").exists(),
                "hy3d_root": HY3D_ROOT,
                "assets_root": str(ASSETS_ROOT),
            })

        if path == "/api/projects":
            return self.send_json({"projects": list_projects()})

        if path == "/api/job":
            with JOB_LOCK:
                return self.send_json(dict(JOB_STATE))

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"

        if path == "/api/open-folder":
            data = json.loads(body.decode("utf-8"))
            proj = data.get("project", "")
            target = (ASSETS_ROOT / proj).resolve() if proj else ASSETS_ROOT.resolve()
            if target.exists() and (target == ASSETS_ROOT.resolve() or ASSETS_ROOT.resolve() in target.parents):
                if sys.platform == "win32":
                    subprocess.Popen(["explorer", str(target)])
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(target)])
                else:
                    subprocess.Popen(["xdg-open", str(target)])
                return self.send_json({"ok": True})
            return self.send_json({"ok": False, "error": "Folder not found"}, 404)

        if path == "/api/save-parts":
            data = json.loads(body.decode("utf-8"))
            proj = data.get("project", "")
            spec = data.get("spec")
            proj_dir = (ASSETS_ROOT / proj).resolve()
            if not proj_dir.exists() or ASSETS_ROOT.resolve() not in proj_dir.parents:
                return self.send_json({"ok": False, "error": "Invalid project"}, 400)
            (proj_dir / "parts.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
            return self.send_json({"ok": True})

        if path == "/api/run":
            with JOB_LOCK:
                if JOB_STATE["running"]:
                    return self.send_json({"ok": False, "error": "A pipeline job is already running."}, 409)

            data = json.loads(body.decode("utf-8"))
            raw_name = "".join(c for c in data.get("name", "RobloxAsset") if c.isalnum() or c in ("_", "-")).strip()
            if not raw_name:
                return self.send_json({"ok": False, "error": "Invalid project name."}, 400)

            proj_dir = ASSETS_ROOT / raw_name
            proj_dir.mkdir(parents=True, exist_ok=True)

            img_b64 = data.get("image_base64")
            if img_b64:
                import base64
                import io
                from PIL import Image

                if "," in img_b64:
                    img_b64 = img_b64.split(",", 1)[1]
                raw_bytes = base64.b64decode(img_b64)
                im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
                bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
                comp = Image.alpha_composite(bg, im).convert("RGB")
                s = int(max(comp.size) * 1.15)
                canvas = Image.new("RGB", (s, s), (255, 255, 255))
                canvas.paste(comp, ((s - comp.width) // 2, (s - comp.height) // 2))
                canvas.save(proj_dir / "ref_padded.png")

            data["name"] = raw_name
            with JOB_LOCK:
                JOB_STATE.update({
                    "running": True,
                    "project": raw_name,
                    "step": "Starting pipeline...",
                    "step_index": 0,
                    "total_steps": 5,
                    "status": "running",
                    "error": None,
                    "started_at": time.time(),
                    "finished_at": None,
                    "logs": [],
                })

            t = threading.Thread(target=run_full_pipeline_thread, args=(data,), daemon=True)
            t.start()
            return self.send_json({"ok": True, "project": raw_name})

        self.send_error(404)


def main() -> None:
    port = int(os.environ.get("PANEL_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), PanelHandler)
    print(f"[Roblox Low-Poly 3D Studio] Running at http://127.0.0.1:{port}")
    print(f"  Assets root: {ASSETS_ROOT}")
    print(f"  Blender:     {BLENDER_EXE}")
    print(f"  Hunyuan3D:   {HY3D_ROOT or '(not detected - set HY3D_ROOT)'}")
    sys.stdout.flush()
    server.serve_forever()


if __name__ == "__main__":
    main()
