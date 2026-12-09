# Roblox Low-Poly 3D Studio

> **[Read in English (README.md)](README.md)**

Convierte una sola imagen 2D de referencia en un modelo **`.fbx` low-poly limpio (1,000–4,000 triángulos), dividido en partes coloreables y listo para Roblox Studio** — corriendo **100% en local** en una GPU NVIDIA de **8–12 GB de VRAM** (construido y probado en una **RTX 3060 12 GB + Blender 5.3**).

Incluye:
- **Pipeline automatizado de 5 pasos** (`Hunyuan3D-2mini-turbo` → **Blender 4.2+/5.x** en modo headless → **Roblox Studio**). ¡No requiere instalar ningún servidor MCP de Blender!
- **Panel Web Local interactivo (`http://127.0.0.1:8765`)** con **visor 3D Antes/Después (Three.js)**, botón de wireframe, chips para ocultar/mostrar partes individuales, cuadrículas ortográficas en studs XYZ, editor de `parts.json` y generador en 1 clic del script **Luau**.
- **Skill global para Agentes IA** (`skills/roblox-lowpoly-3d/SKILL.md`) lista para **Google Antigravity** (y adaptable a Claude Code).
- **3 Modelos Originales completos listos para importar** dentro de [`examples/`](examples/) (`CrystalBlade`, `EmberFoxPet`, `FrostBotNPC`).

![Resultados reales del pipeline: CrystalBlade, EmberFoxPet, FrostBotNPC](docs/img/hero_showcase.png)

---

## Resultados Reales (incluidos en `examples/`)

Todos estos modelos fueron generados localmente en una **RTX 3060 12 GB** (~5 segundos por forma una vez descargados los pesos) y procesados automáticamente con Blender 5.3:

| Ejemplo | Categoría | Modo Retopo | Malla IA Cruda | FBX Final Roblox | Partes Separadas | Tamaño (Studs) | Apto UGC (`<= 4,000` tris) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| [`CrystalBlade`](examples/CrystalBlade) | Arma / Prop | `planar` (plano) | 60,620 tris | **1,738 tris** | 4 (`Blade`, `Crossguard`, `Grip`, `PommelGem`) | `1.84 × 4.80 × 0.54` | Sí |
| [`EmberFoxPet`](examples/EmberFoxPet) | Mascota (Pet) | `planar` (plano) | 416,280 tris | **2,304 tris** | 6 (`Body`, `CreamFur`, `DarkAccents`, `TailFlame`, `Eyes`, `Nose`) | `2.61 × 3.51 × 3.48` | Sí |
| [`FrostBotNPC`](examples/FrostBotNPC) | Personaje A-Pose | `quad` (suave) | 294,925 tris | **3,200 tris** | 5 (`Armor`, `Joints`, `Crest`, `Visor`, `Core`) | `4.90 × 5.99 × 1.78` | Sí |

### Panel Web Local Interactivo

Ejecuta `panel\start_panel.bat` para inspeccionar cómo se arma cada paso en 3D, encender/apagar partes, ajustar `parts.json` y re-procesar en Blender en ~7 segundos, o subir una imagen nueva:

![Vista previa del Panel Web Local 3D](docs/img/panel_preview.png)

---

## Cómo funciona el flujo de 5 pasos

```text
Imagen de Referencia 2D
   │
   ▼  [1] hy3d_shape.py          Hunyuan3D-2mini-turbo en local (~5-6 GB VRAM, ~5s) -> 01_raw.glb
   │
   ▼  [2] blender_cleanup.py     Elimina flotantes, orienta frente a -Y, apoya Z=0, escala a studs -> 02_clean.blend
   │      render_views.py        Renderiza hoja de 6 vistas + cuadrículas ortográficas XYZ en studs
   │
   ▼  [3] split_parts.py         Corta partes coloreables desde parts.json (con simetría mirror_x) -> 03_parts.blend
   │
   ▼  [4] retopo_lowpoly.py      Modo planar (props/pets/UGC) o quad (personajes), presupuesto 1,000–4,000 tris -> 04_lowpoly.blend
   │
   ▼  [5] export_roblox_fbx.py   Valida límite UGC, exporta FBX a escala 1:1 en studs + .roblox.json + script Luau
```

**¿Por qué partes con colores planos en vez de texturas generadas por IA?**
1. Evita el paso más pesado en VRAM de Hunyuan3D (las texturas IA piden 16–24 GB de VRAM), logrando generaciones rapidísimas y sin errores en GPUs de **8–12 GB**.
2. Encaja perfecto con la estética low-poly de Roblox (`SmoothPlastic`, `Neon`, `Metal`) y te deja crear variantes (dorado, shiny, arcoíris, neón) directo en Roblox Studio sin pelearse con UV maps.

---

## Requisitos

- **Sistema operativo:** Windows 10/11 *(los scripts de Blender también funcionan en macOS/Linux; el paquete portable de Hunyuan3D es para Windows)*.
- **GPU:** NVIDIA con **8 GB+ de VRAM** (12 GB recomendado, ej. RTX 3060 12 GB) + **16–32 GB de RAM**.
- **Programas:**
  - [Blender 4.2 o superior](https://www.blender.org/) (probado en **Blender 5.3.x**, versión Steam o instalador oficial).
  - [Python 3.10+](https://www.python.org/) con **Pillow** (`pip install pillow`).
  - [Git](https://git-scm.com/).
  - [Roblox Studio](https://create.roblox.com/).

---

## Instalación Paso a Paso

### Paso 1: Clonar el repositorio
```powershell
git clone https://github.com/Eminolol/roblox-lowpoly-3d-studio.git
cd roblox-lowpoly-3d-studio
pip install pillow
```

### Paso 2: Probar el Panel 3D Local de inmediato *(Opcional — funciona antes de instalar Hunyuan3D)*
Los 3 modelos de ejemplo ya vienen incluidos en `examples/`, así que puedes abrir el panel y rotarlos en 3D ahora mismo:
```powershell
.\panel\start_panel.bat
```
Abre **`http://127.0.0.1:8765`** en tu navegador.

### Paso 3: Instalar Hunyuan3D-2 WinPortable *(para generar modelos nuevos desde imágenes)*

**Opción A — Instalador automático en 1 comando (Recomendado):**
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_hy3d.ps1
```
*(Descarga `7zr.exe` portable + `YanWenKun/Hunyuan3D-2-WinPortable` `v4-cu129` (~3.3 GB), descomprime en `D:\AI\Hunyuan3D2_WinPortable` o `C:\AI\...`, configura la variable `HY3D_ROOT` y borra los `.7z` temporales. Para GPUs RTX 20 / GTX 16/10 usa `-CudaPack cu126`.)*

**Opción B — Manual:**
1. Descarga ambos archivos (`.7z.001` y `.7z.002`) de [YanWenKun/Hunyuan3D-2-WinPortable (`v4-cu129`)](https://github.com/YanWenKun/Hunyuan3D-2-WinPortable/releases/tag/v4-cu129).
2. Descomprime `.001` con 7-Zip en una ruta corta, ej. `D:\AI\Hunyuan3D2_WinPortable`.
3. Configura la variable de entorno de usuario:
   ```powershell
   [Environment]::SetEnvironmentVariable("HY3D_ROOT", "D:\AI\Hunyuan3D2_WinPortable", "User")
   ```

*(La primera vez que generes un modelo, se descargarán automáticamente los pesos de `tencent/Hunyuan3D-2mini` (~1.6 GB) dentro de `HuggingFaceHub`. A partir de ahí, cada modelo tarda **~5 segundos** en una RTX 3060).*

### Paso 4: Instalar la Skill global (Antigravity / Claude Code)
```powershell
powershell -ExecutionPolicy Bypass -File .\install_skill.ps1
```
*(Añade `-AlsoClaude` si también usas Claude Code.)*
Esto instala `skills/roblox-lowpoly-3d` en `~/.gemini/config/skills/roblox-lowpoly-3d` y ejecuta `check_setup.ps1` para verificar Blender, Python+Pillow, GPU y `HY3D_ROOT`.

---

## Cómo Usarlo

### Opción 1: Desde el Panel Web Local
1. Ejecuta `.\panel\start_panel.bat` y entra a `http://127.0.0.1:8765`.
2. Haz clic en **`+ Nuevo Modelo`**, sube una sola vista limpia (fondo liso, frente o 3/4), elige un preset (`Prop/Arma`, `Pet`, `UGC` o `Personaje/NPC`) y pulsa **Generar Modelo 3D**.
3. Observa el progreso y los logs en vivo mientras Hunyuan3D y Blender arman el modelo.
4. En **`Partes & Retopo`**, consulta las cuadrículas XYZ de **`Cómo se Armó`**, ajusta `parts.json` y pulsa **Re-ejecutar Blender + Exportar** (~7 segundos).
5. En la pestaña **`Roblox Studio`** descarga/copia la ruta del `.fbx` y copia el script **Luau** con 1 clic.

### Opción 2: Desde Antigravity (con la Skill)
Pega una imagen de referencia en un chat de Antigravity y pide:
> *"Convierte esta imagen en un pet low-poly para Roblox (~2,400 tris, modo planar) con partes separadas para cuerpo, ojos, orejas y cola, y exporta el FBX."*

Antigravity correrá `hy3d_shape.py`, medirá las coordenadas en las cuadrículas, escribirá `parts.json`, aplicará retopología (1,000–4,000 tris), comprobará el wireframe visualmente y exportará `<Nombre>_Roblox.fbx`.

---

## Cómo Importar en Roblox Studio

1. En la barra superior de Roblox Studio haz clic en **Import** (el ícono del cubo con flecha).
2. Selecciona `<Nombre>_Roblox.fbx` (por ejemplo [`examples/EmberFoxPet/EmberFoxPet_Roblox.fbx`](examples/EmberFoxPet/EmberFoxPet_Roblox.fbx)).
3. Deja **desmarcada** la opción de unir en una sola malla (*Import as Single Mesh*) para que entren todas las partes separadas dentro de un `Model` a **escala exacta 1:1 en studs**.
4. Selecciona el `Model` importado en el Explorer y pega el script Luau de la pestaña **Roblox Studio** del panel (o [`roblox_apply_palette.luau`](skills/roblox-lowpoly-3d/scripts/roblox_apply_palette.luau)) en la **Command Bar** para aplicar `SmoothPlastic` / `Neon` / `Metal`, `CollisionFidelity = Box` y los colores exactos en 1 clic.

---

## Créditos y Licencias

- **Este repositorio (scripts, panel local, skill y modelos originales de ejemplo):** [Licencia MIT](LICENSE) — creado por **Emiliano Tovar Bastidas ([Eminolol](https://github.com/Eminolol))**.
- **Motor Imagen-a-3D:** [Tencent Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) (sujeto a la **Tencent Hunyuan Community License**; revísala antes de uso comercial a gran escala).
- **Paquete portable para Windows:** [YanWenKun/Hunyuan3D-2-WinPortable](https://github.com/YanWenKun/Hunyuan3D-2-WinPortable).
- **Procesamiento 3D:** [Blender](https://www.blender.org/) (GPL) y [Three.js](https://threejs.org/) (MIT).
