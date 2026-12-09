---
name: roblox-lowpoly-3d
description: >-
  Turn a reference image (or raw 3D mesh) into a clean, low-poly (1,000–4,000 triangles),
  part-split, flat-colored Roblox Studio FBX model using local Hunyuan3D-2 (RTX 3060 12GB
  optimized) and headless Blender 4.2+/5.x scripts. Use whenever the user asks to create,
  convert, clean up, split into colorable parts, or retopologize a 3D model for Roblox
  (props, pets, creatures, UGC accessories, or NPCs/characters).
---

# Roblox Low-Poly 3D Pipeline (Hunyuan3D-2 + Headless Blender -> Roblox Studio)

Automated local workflow optimized for consumer NVIDIA GPUs (**8–12 GB VRAM**, e.g. RTX 3060 12GB + 24–32 GB RAM), running headless **Blender 4.2+/5.x** (zero Blender MCP server required) and **Hunyuan3D-2 WinPortable (`2mini-turbo`)**.

## Output Guarantees
- **Clean low-poly budget:** **1,000–4,000 triangles** total (hard cap `<= 4,000` tris for UGC accessories).
- **Flat-colored separate MeshParts:** One FBX with separate named meshes sharing world origin `(0, 0, 0)` so every part aligns identically and can be recolored natively in Roblox Studio.
- **Both topology modes:**
  - `--mode planar` (flat-shaded crisp low-poly) for **props, weapons, UGC accessories, stylized pets**.
  - `--mode quad` (QuadriFlow / smooth topology) for **riggable characters & NPCs**.

## Prerequisites & Paths

Set helper variables in PowerShell:
```powershell
$SKILL = "$HOME\.gemini\config\skills\roblox-lowpoly-3d\scripts"
$BLENDER = if ($env:BLENDER_EXE) { $env:BLENDER_EXE } elseif (Get-Command blender -ErrorAction SilentlyContinue) { (Get-Command blender).Source } else { "C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe" }
```

Verify local environment first:
```powershell
powershell -ExecutionPolicy Bypass -File "$SKILL\check_setup.ps1"
```

See [Roblox Limits & Presets](./references/roblox-limits-and-presets.md) for triangle budgets, stud heights, and recommended modes per asset category.

---

## Step-by-Step Workflow

Create a dedicated folder per asset (e.g., `.\assets\<AssetName>\`).

### Step 1: Generate Base 3D Shape (Skip if user already provided a `.glb`/`.obj`)
Feed **one clean view** (front or front-3/4 on a plain background; never a multi-view turnaround sheet) to `hy3d_shape.py`:
```powershell
python "$SKILL\hy3d_shape.py" `
  --image "<ref_single_view.png>" `
  --output "01_raw.glb" `
  --model mini `
  --octree 256 `
  --seed 42
```
- `--model mini` (`Hunyuan3D-2mini-turbo`, ~5–6 GB VRAM, ~5s per generation after weights are cached).
- If the silhouette looks broken after Step 2 renders, **change `--seed`** and regenerate instead of hand-fixing a broken mesh.

### Step 2: Clean, Orient, and Scale to Roblox Studs
```powershell
& $BLENDER --background --python "$SKILL\blender_cleanup.py" -- `
  --input "01_raw.glb" `
  --output "02_clean.blend" `
  --name "<AssetName>" `
  --height-studs 4.0 `
  --rot-z 0
```
- Front faces `-Y`, bottom sits on `Z = 0`, centered on `X/Y = 0`.
- Render the inspection sheet + XYZ coordinate grids:
```powershell
& $BLENDER --background "02_clean.blend" --python "$SKILL\render_views.py" -- `
  --out-dir "renders" --prefix "step2" --grid
```
- **Visually inspect** `renders/step2_sheet.png`, `renders/step2_grid_front.png`, and `renders/step2_grid_right.png`.
  - If the front is not facing `-Y`, re-run `blender_cleanup.py` with `--rot-z 90` / `180` / `-90`.
  - If any floating artifact remains in the side view, re-run with `--min-island-ratio 0.05`.

### Step 3: Split into Flat-Colored Roblox Parts
Read the exact XYZ stud coordinates from `step2_grid_front.png` and `step2_grid_right.png`, then write `parts.json`:
```json
{
  "name": "EmberFoxPet",
  "base_part": "Body",
  "base_color": "#F57C2B",
  "parts": [
    {
      "name": "Eyes",
      "color": "#161215",
      "mirror_x": true,
      "facing": "-Y",
      "region": { "type": "sphere", "center": [0.46, -1.44, 2.04], "radius": 0.22 }
    }
  ]
}
```
- Use `"mirror_x": true` for symmetric pairs (eyes, ears, horns, claws, wings).
- Use `"facing": "-Y"` (or `"+Y"`, `"+Z"`, etc.) on surface patches so cuts do not bleed through the back.
- Run `split_parts.py`:
```powershell
& $BLENDER --background "02_clean.blend" --python "$SKILL\split_parts.py" -- `
  --spec "parts.json" `
  --output "03_parts.blend"
```

### Step 4: Low-Poly Retopology (1,000–4,000 Triangles)
```powershell
& $BLENDER --background "03_parts.blend" --python "$SKILL\retopo_lowpoly.py" -- `
  --output "04_lowpoly.blend" `
  --mode planar `
  --target-tris 2400 `
  --min-tris 1000 `
  --max-tris 4000
```
- Render final color + wireframe check:
```powershell
& $BLENDER --background "04_lowpoly.blend" --python "$SKILL\render_views.py" -- `
  --out-dir "renders" --prefix "final_v2" --wireframe
```
- **Visually inspect `renders/final_v2_sheet.png`** before exporting. Verify clean part borders, silhouette fidelity, and triangle count between **1,000 and 4,000**.

### Step 5: Validate and Export Roblox FBX
```powershell
& $BLENDER --background "04_lowpoly.blend" --python "$SKILL\export_roblox_fbx.py" -- `
  --output "<AssetName>_Roblox.fbx" `
  --max-tris 4000 `
  --ugc
```
Import `<AssetName>_Roblox.fbx` via **Roblox Studio → Import** (leaving parts unmerged) and apply colors/materials with [roblox_apply_palette.luau](./scripts/roblox_apply_palette.luau).
