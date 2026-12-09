# Roblox Studio Low-Poly Limits & Presets

## Recommended Presets by Asset Type

| Asset Type | Retopo Mode | Target Tris | Hard Max Tris | Suggested Height / Size (Studs) | Shading | Roblox `CollisionFidelity` |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| **Small Prop / Item / Sword** | `planar` | 1,200 – 2,200 | 4,000 | 2.0 – 5.0 (use `--max-dim-studs`) | `flat` | `Box` or `Hull` |
| **Environment Prop (Tree, Rock, Furniture)** | `planar` | 1,500 – 3,000 | 4,000 | 6.0 – 16.0 (`--height-studs`) | `flat` | `Hull` (or `Box` for simple props) |
| **Pet / Stylized Creature (Static / Bobbing)** | `planar` | 1,800 – 3,000 | 4,000 | 2.5 – 4.0 (`--height-studs`) | `flat` | `Box` |
| **UGC Accessory (Hat, Backpack, Wings)** | `planar` or `hybrid` | 1,500 – 3,500 | **4,000 (Strict UGC limit)** | 1.5 – 4.0 | `flat` or `smooth` | `Box` (`CanCollide = false`) |
| **Riggable Character / NPC / Monster** | `quad` | 2,500 – 3,800 | 4,000 | 5.5 – 7.0 (`--height-studs`) | `smooth` | `Box` / Humanoid hitbox |

## Roblox Studio Rules to Keep in Mind
- **Triangles vs. Faces:** Roblox always triangulates meshes on import. A quad counts as **2 triangles**. Always validate `Triangles`, never just `Faces`.
- **UGC Accessory Limits:** Max **4,000 triangles** and **1,200 vertices** per accessory mesh (check `export_roblox_fbx.py --ugc`).
- **MeshPart General Limit:** Max 20,000 triangles per `MeshPart`, though keeping gameplay assets in the **1,000–4,000** range ensures smooth FPS on mobile and low-end devices.
- **Materials in Roblox:** When exporting flat-colored parts without image textures, set `Material = SmoothPlastic` and `UsePartColor = true` on each imported `MeshPart` so you can recolor variants (shiny, golden, rainbow, neon) directly in Roblox Studio.
- **Importing FBX:** Use **Import 3D** (`Home → Import 3D`) in Roblox Studio. Keep `Import as Single Mesh` **unchecked** so each separated part arrives as its own colorable `MeshPart` inside a `Model`.

## Hunyuan3D-2 WinPortable Setup (RTX 3060 12GB)
1. Download both parts of `v4-cu129` from:
   `https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/tag/v4-cu129`
   - `Hunyuan3D2_WinPortable_cu129.7z.001`
   - `Hunyuan3D2_WinPortable_cu129.7z.002`
2. Put both files in the same folder and extract `.001` with **7-Zip** to a short path, e.g.:
   `D:\AI\Hunyuan3D2_WinPortable` (plenty of space) or `C:\AI\Hunyuan3D2_WinPortable` (faster SSD load).
3. Set the user environment variable once in PowerShell:
   ```powershell
   [Environment]::SetEnvironmentVariable("HY3D_ROOT", "D:\AI\Hunyuan3D2_WinPortable", "User")
   ```
4. First run of `hy3d_shape.py --model mini` will automatically download `tencent/Hunyuan3D-2mini` (~1.6 GB) into `HuggingFaceHub` inside the WinPortable folder.
