# Roblox Low-Poly 3D Studio

> **[Leer en Español (README.es.md)](README.es.md)**

Turn a single 2D reference image into a **clean, low-poly (1,000–4,000 triangles), part-split, flat-colored Roblox Studio `.fbx`** — 100% locally on an **8–12 GB NVIDIA GPU** (built and tested on an **RTX 3060 12 GB + Blender 5.3**).

Includes:
- **Automated 5-Step Pipeline** (`Hunyuan3D-2mini-turbo` → headless **Blender 4.2+/5.x** → **Roblox Studio**). No Blender MCP server required!
- **Interactive Local Web Panel (`http://127.0.0.1:8765`)** with a live **Three.js 3D Before/After viewer**, wireframe toggle, per-part visibility chips, XYZ stud coordinate grids, live `parts.json` editor, and 1-click **Luau** palette generator.
- **Global Agent Skill** (`skills/roblox-lowpoly-3d/SKILL.md`) ready for **Google Antigravity** (and adaptable to Claude Code).
- **3 Complete Ready-to-Import Examples** included in [`examples/`](examples/) (`CrystalBlade`, `EmberFoxPet`, `FrostBotNPC`).

![Real Pipeline Results: CrystalBlade, EmberFoxPet, FrostBotNPC](docs/img/hero_showcase.png)

---

## Real Showcase Results (Included in `examples/`)

Every model below was generated locally on an **RTX 3060 12 GB** (~5 seconds per shape after weights are cached) and processed automatically through Blender 5.3:

| Example | Category | Retopo Mode | Raw AI Mesh | Final Roblox FBX | Separate Parts | Size (Studs) | UGC Compliant (`<= 4,000` tris) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| [`CrystalBlade`](examples/CrystalBlade) | Weapon / Prop | `planar` (flat) | 60,620 tris | **1,738 tris** | 4 (`Blade`, `Crossguard`, `Grip`, `PommelGem`) | `1.84 × 4.80 × 0.54` | Yes |
| [`EmberFoxPet`](examples/EmberFoxPet) | Stylized Pet | `planar` (flat) | 416,280 tris | **2,304 tris** | 6 (`Body`, `CreamFur`, `DarkAccents`, `TailFlame`, `Eyes`, `Nose`) | `2.61 × 3.51 × 3.48` | Yes |
| [`FrostBotNPC`](examples/FrostBotNPC) | A-Pose NPC | `quad` (smooth) | 294,925 tris | **3,200 tris** | 5 (`Armor`, `Joints`, `Crest`, `Visor`, `Core`) | `4.90 × 5.99 × 1.78` | Yes |

### Interactive Local Web Panel

Launch `panel\start_panel.bat` to inspect every step of the pipeline in 3D, toggle individual parts, tweak `parts.json` and re-run Blender in ~7 seconds, or drop in a brand-new reference image:

![Local 3D Web Panel Preview](docs/img/panel_preview.png)

---

## How the 5-Step Pipeline Works

```text
2D Reference Image
   │
   ▼  [1] hy3d_shape.py          Local Hunyuan3D-2mini-turbo (~5-6 GB VRAM, ~5s) -> 01_raw.glb
   │
   ▼  [2] blender_cleanup.py     Remove floaters, orient front -Y, ground Z=0, scale to studs -> 02_clean.blend
   │      render_views.py        Render 6-view sheet + labelled XYZ stud coordinate grids
   │
   ▼  [3] split_parts.py         Cut clean flat-colored Roblox parts from parts.json (with mirror_x) -> 03_parts.blend
   │
   ▼  [4] retopo_lowpoly.py      Planar (props/pets/UGC) or Quad (characters), strict 1,000–4,000 tris -> 04_lowpoly.blend
   │
   ▼  [5] export_roblox_fbx.py   Validate UGC/budget, export 1:1 stud FBX + .roblox.json + Luau palette script
```

**Why flat-colored parts instead of AI textures?**
1. Skips Hunyuan3D's heaviest VRAM step (texture painting needs 16–24 GB VRAM), keeping runs fast and rock-solid on **8–12 GB GPUs**.
2. Matches the crisp stylized Roblox aesthetic (`SmoothPlastic`, `Neon`, `Metal`) and lets you recolor shiny/gold/rainbow variants natively inside Roblox Studio with zero UV seams.

---

## Requirements

- **OS:** Windows 10/11 (Blender scripts also work on macOS/Linux; `Hunyuan3D-2-WinPortable` is Windows-only).
- **GPU:** NVIDIA GPU with **8 GB+ VRAM** (12 GB recommended, e.g. RTX 3060 12 GB) + **16–32 GB System RAM**.
- **Software:**
  - [Blender 4.2 or newer](https://www.blender.org/) (tested on **Blender 5.3.x**, Steam or standalone).
  - [Python 3.10+](https://www.python.org/) with **Pillow** (`pip install pillow`).
  - [Git](https://git-scm.com/).
  - [Roblox Studio](https://create.roblox.com/).

---

## Step-by-Step Installation

### Step 1: Clone the repository
```powershell
git clone https://github.com/Eminolol/roblox-lowpoly-3d-studio.git
cd roblox-lowpoly-3d-studio
pip install pillow
```

### Step 2: Try the Local 3D Panel immediately (Optional — works before installing Hunyuan3D!)
All 3 showcase models are pre-bundled in `examples/`, so you can explore them in 3D right away:
```powershell
.\panel\start_panel.bat
```
Open **`http://127.0.0.1:8765`** in your browser.

### Step 3: Install Hunyuan3D-2 WinPortable (for generating new models from images)

**Option A — Automatic 1-Command Installer (Recommended):**
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_hy3d.ps1
```
*(Downloads portable `7zr.exe` + `YanWenKun/Hunyuan3D-2-WinPortable` `v4-cu129` (~3.3 GB), extracts to `D:\AI\Hunyuan3D2_WinPortable` or `C:\AI\...`, sets `HY3D_ROOT`, and cleans up temporary `.7z` files. For RTX 20 / GTX 16/10 GPUs, pass `-CudaPack cu126`.)*

**Option B — Manual:**
1. Download both `.7z.001` and `.7z.002` from [YanWenKun/Hunyuan3D-2-WinPortable (`v4-cu129`)](https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/tag/v4-cu129).
2. Extract `.001` with 7-Zip to a short path like `D:\AI\Hunyuan3D2_WinPortable`.
3. Set the user environment variable:
   ```powershell
   [Environment]::SetEnvironmentVariable("HY3D_ROOT", "D:\AI\Hunyuan3D2_WinPortable", "User")
   ```

*(The first time you generate a new 3D model, `tencent/Hunyuan3D-2mini` weights (~1.6 GB) will download automatically into `HuggingFaceHub` inside your WinPortable folder. Every subsequent model takes **~5 seconds** on an RTX 3060.)*

### Step 4: Install the Global AI Agent Skill (Antigravity / Claude Code)
```powershell
powershell -ExecutionPolicy Bypass -File .\install_skill.ps1
```
*(Add `-AlsoClaude` if you also use Claude Code.)*
This installs `skills/roblox-lowpoly-3d` to `~/.gemini/config/skills/roblox-lowpoly-3d` and runs `check_setup.ps1` to verify Blender, Python+Pillow, GPU, and `HY3D_ROOT`.

---

## Usage

### Option 1: Using the Local Web Panel
1. Run `.\panel\start_panel.bat` and open `http://127.0.0.1:8765`.
2. Click **`+ Nuevo Modelo`**, drop a single clean reference image (plain background, front or 3/4 view), pick a preset (`Prop/Arma`, `Pet`, `UGC`, or `Personaje/NPC`), and click **Generar Modelo 3D**.
3. Watch the live progress & console logs as Hunyuan3D + Blender build the model.
4. Open the **`Partes & Retopo`** tab, read exact stud coordinates from the XYZ grids in **`Cómo se Armó`**, edit `parts.json`, and click **Re-ejecutar Blender + Exportar** (~7 seconds).
5. Open **`Roblox Studio`** tab to download/copy the `.fbx` path and copy your 1-click **Luau** material script.

### Option 2: Using the Antigravity Skill
Drop any reference image in an Antigravity chat and ask:
> *"Convert this image into a low-poly Roblox pet (~2,400 tris, planar mode) with separate colorable parts for body, eyes, ears, and tail, and export the FBX."*

Antigravity automatically runs `hy3d_shape.py`, inspects the orthographic stud grids, authors `parts.json`, retopologizes to 1,000–4,000 tris, verifies the wireframe render visually, and exports `<Name>_Roblox.fbx`.

---

## Importing into Roblox Studio

1. In Roblox Studio's top toolbar, click **Import** (cube with arrow icon).
2. Select `<AssetName>_Roblox.fbx` (for example [`examples/EmberFoxPet/EmberFoxPet_Roblox.fbx`](examples/EmberFoxPet/EmberFoxPet_Roblox.fbx)).
3. Leave **"Import as Single Mesh" unchecked** so all parts import as separate `MeshPart`s inside one `Model` at **exact 1:1 stud scale**.
4. Select the imported `Model` in Explorer and paste the Luau snippet from the panel's **Roblox Studio** tab (or [`roblox_apply_palette.luau`](skills/roblox-lowpoly-3d/scripts/roblox_apply_palette.luau)) into the **Command Bar** to apply `SmoothPlastic` / `Neon` / `Metal`, `CollisionFidelity = Box`, and exact hex colors in one click.

---

## Repository Structure

```text
roblox-lowpoly-3d-studio/
├── README.md                              # English documentation
├── README.es.md                           # Spanish documentation
├── LICENSE                                # MIT License
├── install_skill.ps1                      # 1-click Antigravity / Claude skill installer
├── setup_hy3d.ps1                         # 1-click Hunyuan3D-2 WinPortable installer
├── docs/img/                              # Showcase banner & panel screenshot
├── panel/                                 # Local 3D Web Panel (Python stdlib + Three.js)
│   ├── server.py
│   ├── start_panel.bat
│   └── static/ (index.html, styles.css, app.js)
├── skills/roblox-lowpoly-3d/              # Portable Agent Skill + Headless Blender scripts
│   ├── SKILL.md
│   ├── references/roblox-limits-and-presets.md
│   └── scripts/
│       ├── check_setup.ps1
│       ├── hy3d_shape.py
│       ├── blender_cleanup.py
│       ├── render_views.py
│       ├── postprocess_renders.py
│       ├── split_parts.py
│       ├── retopo_lowpoly.py
│       ├── export_roblox_fbx.py
│       └── roblox_apply_palette.luau
└── examples/                              # 3 original copyright-free ready-to-import models
    ├── CrystalBlade/
    ├── EmberFoxPet/
    └── FrostBotNPC/
```

---

## Credits & Licenses

- **This repository (scripts, local panel, skill, and original showcase assets):** [MIT License](LICENSE) — created by **Emiliano Tovar Bastidas ([Eminolol](https://github.com/Eminolol))**.
- **Image-to-3D engine:** [Tencent Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) (subject to the **Tencent Hunyuan Community License** — please review it before large-scale commercial use).
- **Windows Portable Build:** [YanWenKun/Hunyuan3D-2-WinPortable](https://github.com/YanWenKun/Hunyuan3D-2-WinPortable).
- **3D Processing:** [Blender](https://www.blender.org/) (GPL) and [Three.js](https://threejs.org/) (MIT).
