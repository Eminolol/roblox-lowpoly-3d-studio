"""
Generate a raw 3D shape (.glb) locally from a single reference image using
Hunyuan3D-2 WinPortable (default: tencent/Hunyuan3D-2mini for fast 12GB VRAM runs).

Usage (run with WinPortable's python_standalone/python.exe, or let this script auto-relaunch):
    python hy3d_shape.py --image ref.png --output raw_shape.glb --model mini --seed 42
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path


def find_winportable_root(explicit_root: str | None = None) -> Path | None:
    candidates = [
        explicit_root,
        os.environ.get("HY3D_ROOT"),
        r"D:\AI\Hunyuan3D2_WinPortable",
        r"D:\Hunyuan3D2_WinPortable",
        r"C:\AI\Hunyuan3D2_WinPortable",
        r"C:\Hunyuan3D2_WinPortable",
        r"C:\Hunyuan3D",
        r"D:\Hunyuan3D",
    ]
    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if (p / "python_standalone" / "python.exe").exists():
            return p
    return None


def find_hy3d_code_dir(root: Path) -> Path | None:
    for name in ("Hunyuan3D-2GP", "Hunyuan3D-2", "Hunyuan3D-2.1", "app"):
        cand = root / name
        if (cand / "hy3dgen").exists() or (cand / "hy3dshape").exists():
            return cand
    # Shallow search fallback
    for p in root.glob("*/hy3dgen"):
        return p.parent
    for p in root.glob("*/hy3dshape"):
        return p.parent
    return None


def relaunch_if_needed(args: argparse.Namespace) -> None:
    """If called from system Python, automatically relaunch using WinPortable's embedded Python."""
    if os.environ.get("HY3D_RELAUNCHED") == "1":
        return
    try:
        import torch  # noqa: F401
        import hy3dgen  # noqa: F401
        return
    except ImportError:
        pass

    root = find_winportable_root(args.hy3d_root)
    if root is None:
        print(
            "[ERROR] Hunyuan3D-2 WinPortable not found.\n"
            "Download v4-cu129 from https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/tag/v4-cu129\n"
            "Extract to D:\\AI\\Hunyuan3D2_WinPortable and set HY3D_ROOT.",
            file=sys.stderr,
        )
        sys.exit(2)

    py_exe = root / "python_standalone" / "python.exe"
    env = os.environ.copy()
    env["HY3D_RELAUNCHED"] = "1"
    env["HY3D_ROOT"] = str(root)
    env["HF_HUB_CACHE"] = str(root / "HuggingFaceHub")
    env["HY3DGEN_MODELS"] = str(root / "HuggingFaceHub")
    env["PYTHONUTF8"] = "1"

    cmd = [str(py_exe), "-s", str(Path(__file__).resolve()), *sys.argv[1:]]
    print(f"[hy3d_shape] Launching WinPortable Python: {py_exe}")
    res = subprocess.run(cmd, env=env)
    sys.exit(res.returncode)


MODEL_PRESETS = {
    "mini": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini-turbo", 5),
    "mini-std": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini", 30),
    "v2-turbo": ("tencent/Hunyuan3D-2", "hunyuan3d-dit-v2-0-turbo", 5),
    "v2": ("tencent/Hunyuan3D-2", "hunyuan3d-dit-v2-0", 30),
    "mv": ("tencent/Hunyuan3D-2mv", "hunyuan3d-dit-v2-mv-turbo", 5),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate base 3D mesh with local Hunyuan3D-2.")
    parser.add_argument("--image", required=True, help="Input reference image path (single clean view).")
    parser.add_argument("--output", required=True, help="Output .glb path.")
    parser.add_argument(
        "--model",
        choices=list(MODEL_PRESETS.keys()),
        default="mini",
        help="Model preset (default: mini = Hunyuan3D-2mini-turbo, fast on RTX 3060 12GB).",
    )
    parser.add_argument("--steps", type=int, default=None, help="Inference steps (override preset default).")
    parser.add_argument("--octree", type=int, default=256, help="Octree resolution (192, 256, 384). 256 is ideal for low-poly.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--no-rembg", action="store_true", help="Skip automatic background removal.")
    parser.add_argument("--hy3d-root", default=None, help="Path to Hunyuan3D2_WinPortable.")
    args = parser.parse_args()

    relaunch_if_needed(args)

    root = find_winportable_root(args.hy3d_root)
    if root:
        code_dir = find_hy3d_code_dir(root)
        if code_dir and str(code_dir) not in sys.path:
            sys.path.insert(0, str(code_dir))

    import torch
    from PIL import Image

    try:
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        from hy3dgen.rembg import BackgroundRemover
    except ImportError as exc:
        print(f"[ERROR] Could not import hy3dgen from {root}: {exc}", file=sys.stderr)
        sys.exit(1)

    repo_id, subfolder, default_steps = MODEL_PRESETS[args.model]
    steps = args.steps or default_steps

    img_path = Path(args.image).resolve()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    image = Image.open(img_path).convert("RGBA")
    if not args.no_rembg:
        # Only run rembg if image isn't already transparent around edges
        alpha = image.getchannel("A")
        if alpha.getextrema()[0] > 245:
            print("[hy3d_shape] Removing background...")
            rembg = BackgroundRemover()
            image = rembg(image.convert("RGB"))

    print(f"[hy3d_shape] Loading {repo_id} ({subfolder})...")
    use_turbo = "turbo" in subfolder
    try:
        pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            repo_id,
            subfolder=subfolder,
            use_safetensors=True,
            variant="fp16",
            device="cuda",
        )
    except Exception:
        pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            repo_id,
            subfolder=subfolder,
            device="cuda",
        )

    if use_turbo and hasattr(pipeline, "enable_flashvdm"):
        try:
            pipeline.enable_flashvdm()
        except Exception:
            pass

    generator = torch.Generator(device="cuda").manual_seed(args.seed)
    print(f"[hy3d_shape] Generating shape (steps={steps}, octree={args.octree}, seed={args.seed})...")
    mesh = pipeline(
        image=image,
        num_inference_steps=steps,
        octree_resolution=args.octree,
        num_chunks=20000,
        generator=generator,
        output_type="trimesh",
    )[0]

    # Basic floater cleanup in trimesh if available
    try:
        components = mesh.split(only_watertight=False)
        if len(components) > 1:
            components.sort(key=lambda m: len(m.faces), reverse=True)
            largest = len(components[0].faces)
            kept = [c for c in components if len(c.faces) >= max(20, int(largest * 0.01))]
            if len(kept) < len(components):
                import trimesh
                print(f"[hy3d_shape] Removed {len(components) - len(kept)} tiny floating fragments.")
                mesh = trimesh.util.concatenate(kept)
    except Exception:
        pass

    mesh.export(str(out_path))
    print(f"[hy3d_shape] Saved raw mesh: {out_path} ({len(mesh.faces)} faces)")


if __name__ == "__main__":
    main()
