import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const STEP_DESCRIPTIONS = {
  1: "<strong>Paso 1 — Imagen &rarr; Malla IA (<code>hy3d_shape.py</code>):</strong> Se a&ntilde;ade margen blanco cuadrado a tu imagen y <code>Hunyuan3D-2mini-turbo</code> genera la geometr&iacute;a 3D base en tu RTX 3060 (~5s, ~60k–75k tri&aacute;ngulos).",
  2: "<strong>Paso 2 — Limpieza y Escala (<code>blender_cleanup.py</code> + <code>render_views.py</code>):</strong> Blender elimina islas flotantes, fija el frente hacia <code>-Y</code>, apoya la base en <code>Z = 0</code>, escala a studs exactos y renderiza cuadr&iacute;culas ortogr&aacute;ficas XYZ.",
  3: "<strong>Paso 3 — Corte de Partes (<code>split_parts.py</code>):</strong> A partir de las coordenadas en studs (<code>parts.json</code>), cada regi&oacute;n se separa en su propio objeto coloreable compartiendo el origen <code>(0, 0, 0)</code>.",
  4: "<strong>Paso 4 — Retopolog&iacute;a Low-Poly (<code>retopo_lowpoly.py</code>):</strong> Reduce de ~70k a <strong>1,000–4,000 tri&aacute;ngulos</strong> en modo <code>planar</code> (props/armas/UGC/pets) o <code>quad</code> (QuadriFlow para personajes riggeables) sin abrir grietas entre partes.",
  5: "<strong>Paso 5 — Exportaci&oacute;n a Roblox Studio (<code>export_roblox_fbx.py</code>):</strong> Valida el presupuesto de tri&aacute;ngulos, exporta el <code>.fbx</code> a escala 1:1 en studs y genera el script Luau para aplicar colores y materiales (<code>Neon</code>, <code>Metal</code>, <code>SmoothPlastic</code>).",
};

const ROBLOX_MATERIALS = ["SmoothPlastic", "Neon", "Metal", "ForceField", "Plastic", "Wood", "Glass"];

let projects = [];
let currentProject = null;
let viewerMode = "lowpoly"; // "lowpoly" | "raw"
let wireframeOn = false;
let uploadedBase64 = null;
let partMaterialsMap = {};

// Three.js state
let scene, camera, renderer, controls, loadedGroup = null, gridHelper;
const loader = new GLTFLoader();

function init3D() {
  const canvas = document.getElementById("viewport3d");
  scene = new THREE.Scene();

  camera = new THREE.PerspectiveCamera(42, canvas.clientWidth / canvas.clientHeight, 0.05, 100);
  camera.position.set(3.2, 2.8, 5.2);

  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 1.6;
  controls.target.set(0, 1.8, 0);

  // Studio 3-point lighting
  const hemi = new THREE.HemisphereLight(0xdbeafe, 0x1e293b, 1.1);
  scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(5, 8, 6);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x38bdf8, 1.1);
  rim.position.set(-6, 4, -5);
  scene.add(rim);

  gridHelper = new THREE.GridHelper(10, 10, 0x38bdf8, 0x263146);
  scene.add(gridHelper);

  window.addEventListener("resize", resize3D);
  (function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  })();
}

function resize3D() {
  const canvas = document.getElementById("viewport3d");
  if (!canvas || !renderer) return;
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  if (w > 0 && h > 0) {
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  }
}

function fitCameraToObject(obj) {
  const box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z, 1);
  const dist = maxDim * 1.65;
  controls.target.copy(center);
  camera.position.set(center.x + dist * 0.55, center.y + dist * 0.25, center.z + dist * 0.95);
  controls.update();
}

function loadCurrentGLB() {
  const overlay = document.getElementById("viewerOverlay");
  if (!currentProject) return;

  const url = viewerMode === "lowpoly"
    ? (currentProject.lowpoly_glb || currentProject.raw_glb)
    : (currentProject.raw_glb || currentProject.lowpoly_glb);

  if (!url) {
    overlay.textContent = "Sin archivo 3D (.glb) disponible todavía";
    overlay.classList.remove("hidden");
    return;
  }

  overlay.textContent = viewerMode === "lowpoly" ? "Cargando Low-Poly Roblox..." : "Cargando Malla IA Cruda (~70k tris)...";
  overlay.classList.remove("hidden");

  if (loadedGroup) {
    scene.remove(loadedGroup);
    loadedGroup = null;
  }

  loader.load(
    url + "?t=" + Date.now(),
    (gltf) => {
      loadedGroup = gltf.scene;
      // Normalize raw GLB onto floor if needed
      const box = new THREE.Box3().setFromObject(loadedGroup);
      if (viewerMode === "raw") {
        const size = box.getSize(new THREE.Vector3());
        const targetH = currentProject.manifest?.dimensions_studs?.height_z || 4.5;
        if (size.y > 0.001) {
          const s = targetH / size.y;
          loadedGroup.scale.setScalar(s);
        }
        const box2 = new THREE.Box3().setFromObject(loadedGroup);
        const c2 = box2.getCenter(new THREE.Vector3());
        loadedGroup.position.set(-c2.x, -box2.min.y, -c2.z);
      }

      const meshes = [];
      loadedGroup.traverse((child) => {
        if (child.isMesh) {
          if (viewerMode === "raw") {
            child.material = new THREE.MeshStandardMaterial({
              color: 0x94a3b8,
              roughness: 0.55,
              metalness: 0.1,
              wireframe: wireframeOn,
            });
          } else {
            const mats = Array.isArray(child.material) ? child.material : [child.material];
            mats.forEach((m) => {
              if (m) {
                m.flatShading = true;
                m.wireframe = wireframeOn;
                m.needsUpdate = true;
              }
            });
          }
          meshes.push(child);
        }
      });

      scene.add(loadedGroup);
      fitCameraToObject(loadedGroup);
      renderPartChips(meshes);
      overlay.classList.add("hidden");
    },
    undefined,
    (err) => {
      overlay.textContent = "Error cargando 3D: " + err.message;
    }
  );
}

function renderPartChips(meshes) {
  const container = document.getElementById("partChips");
  container.innerHTML = "";
  if (viewerMode === "raw" || meshes.length === 0) {
    container.innerHTML = `<span class="muted">${viewerMode === "raw" ? "Malla única cruda antes de cortar partes" : "Sin partes"}</span>`;
    return;
  }
  const paletteByName = {};
  (currentProject.manifest?.parts || []).forEach((p) => { paletteByName[p.name] = p; });

  meshes.forEach((mesh) => {
    const meta = paletteByName[mesh.name];
    const hex = meta?.color_hex || "#38bdf8";
    const tris = meta ? ` (${meta.triangles} tris)` : "";
    const chip = document.createElement("button");
    chip.className = "part-chip";
    chip.innerHTML = `<span class="swatch" style="background:${hex}"></span>${mesh.name}${tris}`;
    chip.addEventListener("click", () => {
      mesh.visible = !mesh.visible;
      chip.classList.toggle("off", !mesh.visible);
    });
    container.appendChild(chip);
  });
}

function updateLuauSnippet() {
  if (!currentProject || !currentProject.manifest) {
    document.getElementById("luauCode").textContent = "-- Exporta el modelo primero para generar el script Luau.";
    return;
  }
  const parts = currentProject.manifest.parts || [];
  const lines = [
    'local Selection = game:GetService("Selection")',
    "local PALETTE = {",
  ];
  for (const p of parts) {
    const mat = partMaterialsMap[p.name] || guessRobloxMaterial(p.name);
    lines.push(`    ["${p.name}"] = { Color3.fromHex("${p.color_hex}"), Enum.Material.${mat} },`);
  }
  lines.push("}");
  lines.push("");
  lines.push("local model = Selection:Get()[1]");
  lines.push('assert(model, "Selecciona el modelo importado en Explorer primero")');
  lines.push("for _, desc in ipairs(model:GetDescendants()) do");
  lines.push('    if desc:IsA("SurfaceAppearance") then');
  lines.push("        desc:Destroy()");
  lines.push('    elseif desc:IsA("MeshPart") then');
  lines.push("        desc.Anchored = true");
  lines.push('        desc.TextureID = ""');
  lines.push("        pcall(function() desc.CollisionFidelity = Enum.CollisionFidelity.Box end)");
  lines.push("        local cfg = PALETTE[desc.Name]");
  lines.push("        if cfg then desc.Color, desc.Material = cfg[1], cfg[2] end");
  lines.push("    end");
  lines.push("end");
  document.getElementById("luauCode").textContent = lines.join("\n");
}

function guessRobloxMaterial(partName) {
  const n = partName.toLowerCase();
  if (n.includes("blade") || n.includes("dot") || n.includes("glow") || n.includes("energy") || n.includes("neon")) return "Neon";
  if (n.includes("handle") || n.includes("metal") || n.includes("armor") || n.includes("hilt")) return "Metal";
  return "SmoothPlastic";
}

function renderProject(proj) {
  currentProject = proj;
  if (!proj) return;

  // Step badges
  const map = [
    ["1", proj.steps_done.step1_raw],
    ["2", proj.steps_done.step2_clean],
    ["3", proj.steps_done.step3_parts],
    ["4", proj.steps_done.step4_lowpoly],
    ["5", proj.steps_done.step5_fbx],
  ];
  map.forEach(([num, ok]) => {
    const card = document.querySelector(`.step-card[data-step="${num}"]`);
    const badge = document.getElementById(`badgeStep${num}`);
    card.classList.toggle("done", !!ok);
    badge.textContent = ok ? "OK" : "Pend.";
    badge.classList.toggle("ok", !!ok);
  });

  // Metrics
  const mf = proj.manifest;
  const tris = mf?.total_triangles ?? 0;
  const faces = mf?.total_faces ?? 0;
  const partsCount = mf?.parts?.length ?? 0;
  document.getElementById("metricTris").textContent = mf ? `${tris.toLocaleString()} / 4,000` : "—";
  const pct = Math.min(100, Math.round((tris / 4000) * 100));
  const fill = document.getElementById("budgetFill");
  fill.style.width = `${pct}%`;
  fill.className = "budget-fill" + (tris > 4000 ? " err" : tris > 3400 ? " warn" : "");

  document.getElementById("metricFaces").textContent = mf ? `${faces.toLocaleString()} caras / ${partsCount} partes` : "—";
  document.getElementById("metricUgc").textContent = mf ? (mf.ugc_compliant ? "✓ Cumple límite UGC (≤4,000 tris)" : "⚠ Supera límite UGC") : "—";

  if (mf?.dimensions_studs) {
    const d = mf.dimensions_studs;
    document.getElementById("metricDims").textContent = `${d.width_x} × ${d.height_z} × ${d.depth_y}`;
    document.getElementById("retopoHeight").value = d.height_z;
  } else {
    document.getElementById("metricDims").textContent = "—";
  }

  // Gallery images
  const ts = "?t=" + Date.now();
  const setImg = (id, url) => {
    const el = document.getElementById(id);
    if (url) {
      el.src = url + ts;
      el.classList.remove("hidden");
    } else {
      el.removeAttribute("src");
    }
  };
  setImg("imgRef", proj.ref_image);
  setImg("imgGridFront", proj.renders.grid_front);
  setImg("imgGridRight", proj.renders.grid_right);
  setImg("imgGridBack", proj.renders.grid_back);
  setImg("imgFinalSheet", proj.renders.final_sheet);

  // Parts JSON editor
  document.getElementById("partsEditor").value = proj.parts_spec
    ? JSON.stringify(proj.parts_spec, null, 2)
    : JSON.stringify({ name: proj.name, base_part: "Body", base_color: "#58BEFF", parts: [] }, null, 2);

  // Roblox export tab
  document.getElementById("fbxPathText").textContent = proj.fbx_path || "Aún no exportado";
  const dl = document.getElementById("btnDownloadFbx");
  if (proj.fbx_url) {
    dl.href = proj.fbx_url;
    dl.classList.remove("hidden");
  } else {
    dl.classList.add("hidden");
  }

  // Roblox parts table
  const table = document.getElementById("robloxPartsTable");
  table.innerHTML = "";
  partMaterialsMap = {};
  (mf?.parts || []).forEach((p) => {
    const defaultMat = guessRobloxMaterial(p.name);
    partMaterialsMap[p.name] = defaultMat;
    const row = document.createElement("div");
    row.className = "part-row";
    row.innerHTML = `
      <div><span class="swatch" style="background:${p.color_hex};margin-right:6px"></span><strong>${p.name}</strong></div>
      <div>${p.triangles} tris</div>
      <div><code>${p.color_hex}</code></div>
      <select class="select-input" data-part="${p.name}">
        ${ROBLOX_MATERIALS.map((m) => `<option value="${m}" ${m === defaultMat ? "selected" : ""}>${m}</option>`).join("")}
      </select>
    `;
    row.querySelector("select").addEventListener("change", (e) => {
      partMaterialsMap[p.name] = e.target.value;
      updateLuauSnippet();
    });
    table.appendChild(row);
  });
  updateLuauSnippet();

  // Load 3D
  loadCurrentGLB();
}

async function refreshStatusAndProjects(preferredName = null) {
  const [stRes, prRes] = await Promise.all([fetch("/api/status"), fetch("/api/projects")]);
  const st = await stRes.json();
  const pr = await prRes.json();

  const pb = document.getElementById("pillBlender");
  pb.textContent = st.blender_ok ? "Blender OK" : "Blender Faltante";
  pb.className = "pill " + (st.blender_ok ? "ok" : "err");

  const ph = document.getElementById("pillHy3d");
  ph.textContent = st.hy3d_ok ? "Hunyuan3D-2 OK" : "Hunyuan3D Faltante";
  ph.className = "pill " + (st.hy3d_ok ? "ok" : "err");

  projects = pr.projects || [];
  const sel = document.getElementById("projectSelect");
  sel.innerHTML = "";
  projects.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.name;
    opt.textContent = p.name;
    sel.appendChild(opt);
  });

  const target = preferredName || (currentProject ? currentProject.name : null) || (projects[0]?.name ?? null);
  if (target) {
    sel.value = target;
    const found = projects.find((p) => p.name === target) || projects[0];
    if (found) renderProject(found);
  }
}

let pollTimer = null;
async function pollJob() {
  const res = await fetch("/api/job");
  const job = await res.json();
  const banner = document.getElementById("jobBanner");
  const consoleEl = document.getElementById("consoleOutput");
  const statusEl = document.getElementById("consoleStatus");

  if (job.logs && job.logs.length > 0) {
    consoleEl.textContent = job.logs.join("\n");
    consoleEl.scrollTop = consoleEl.scrollHeight;
  }

  if (job.running) {
    banner.classList.remove("hidden");
    document.getElementById("jobStepText").textContent = `${job.project}: ${job.step}`;
    const pct = Math.max(8, Math.round((job.step_index / job.total_steps) * 100));
    document.getElementById("jobProgressFill").style.width = `${pct}%`;
    statusEl.textContent = `Ejecutando (${job.step_index}/${job.total_steps})...`;
    if (!pollTimer) pollTimer = setInterval(pollJob, 1200);
  } else {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
      await refreshStatusAndProjects(job.project);
    }
    if (job.status === "done") {
      banner.classList.add("hidden");
      statusEl.textContent = `Completado (${job.project})`;
    } else if (job.status === "error") {
      banner.classList.remove("hidden");
      document.getElementById("jobSpinner").classList.add("hidden");
      document.getElementById("jobStepText").textContent = `Error: ${job.error}`;
      statusEl.textContent = "Error";
    }
  }
}

function wireEvents() {
  // Project switcher
  document.getElementById("projectSelect").addEventListener("change", (e) => {
    const found = projects.find((p) => p.name === e.target.value);
    if (found) renderProject(found);
  });

  // Pipeline step cards
  const explainer = document.getElementById("stepExplainer");
  explainer.innerHTML = STEP_DESCRIPTIONS[1];
  document.querySelectorAll(".step-card").forEach((card) => {
    card.addEventListener("click", () => {
      document.querySelectorAll(".step-card").forEach((c) => c.classList.remove("active"));
      card.classList.add("active");
      const step = Number(card.dataset.step);
      explainer.innerHTML = STEP_DESCRIPTIONS[step];

      if (step === 1) {
        switchTab("visual");
        setViewerMode("raw");
      } else if (step === 2) {
        switchTab("visual");
      } else if (step === 3 || step === 4) {
        switchTab("retopo");
        setViewerMode("lowpoly");
      } else if (step === 5) {
        switchTab("roblox");
        setViewerMode("lowpoly");
      }
    });
  });

  // Tabs
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Viewer toggles
  document.getElementById("btnShowLowpoly").addEventListener("click", () => setViewerMode("lowpoly"));
  document.getElementById("btnShowRaw").addEventListener("click", () => setViewerMode("raw"));

  document.getElementById("btnWireframe").addEventListener("click", (e) => {
    wireframeOn = !wireframeOn;
    e.currentTarget.classList.toggle("active", wireframeOn);
    if (loadedGroup) {
      loadedGroup.traverse((c) => {
        if (c.isMesh) {
          const mats = Array.isArray(c.material) ? c.material : [c.material];
          mats.forEach((m) => { if (m) m.wireframe = wireframeOn; });
        }
      });
    }
  });

  document.getElementById("btnAutoRotate").addEventListener("click", (e) => {
    controls.autoRotate = !controls.autoRotate;
    e.currentTarget.classList.toggle("active", controls.autoRotate);
  });

  document.getElementById("btnResetCam").addEventListener("click", () => {
    if (loadedGroup) fitCameraToObject(loadedGroup);
  });

  // Open Explorer folder
  document.getElementById("btnOpenFolder").addEventListener("click", () => {
    fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project: currentProject?.name || "" }),
    });
  });

  // Retopo range slider
  document.getElementById("retopoTris").addEventListener("input", (e) => {
    document.getElementById("targetTrisLabel").textContent = e.target.value;
  });

  // Save parts.json
  document.getElementById("btnSaveParts").addEventListener("click", async () => {
    if (!currentProject) return;
    try {
      const parsed = JSON.parse(document.getElementById("partsEditor").value);
      const res = await fetch("/api/save-parts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: currentProject.name, spec: parsed }),
      });
      if (res.ok) alert("parts.json guardado.");
    } catch (err) {
      alert("JSON inválido: " + err.message);
    }
  });

  // Re-run Blender steps only
  document.getElementById("btnRerunBlender").addEventListener("click", async () => {
    if (!currentProject) return;
    try {
      const parsed = JSON.parse(document.getElementById("partsEditor").value);
      await fetch("/api/save-parts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: currentProject.name, spec: parsed }),
      });
    } catch (err) {
      alert("Error en parts.json: " + err.message);
      return;
    }

    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: currentProject.name,
        skip_hy3d: true,
        height_studs: Number(document.getElementById("retopoHeight").value),
        mode: document.getElementById("retopoMode").value,
        target_tris: Number(document.getElementById("retopoTris").value),
        max_tris: 4000,
        ugc: document.getElementById("retopoUgc").checked,
      }),
    });
    const out = await res.json();
    if (!out.ok) { alert(out.error); return; }
    switchTab("console");
    pollJob();
  });

  // Copy buttons
  document.getElementById("btnCopyFbxPath").addEventListener("click", () => {
    if (currentProject?.fbx_path) navigator.clipboard.writeText(currentProject.fbx_path);
  });
  document.getElementById("btnCopyLuau").addEventListener("click", (e) => {
    navigator.clipboard.writeText(document.getElementById("luauCode").textContent);
    e.currentTarget.textContent = "Copiado ✓";
    setTimeout(() => (e.currentTarget.textContent = "Copiar Luau"), 1500);
  });
  document.getElementById("btnViewLogs").addEventListener("click", () => switchTab("console"));

  // Lightbox zoom
  const lb = document.getElementById("lightbox");
  document.querySelectorAll(".zoomable").forEach((img) => {
    img.addEventListener("click", () => {
      if (!img.src) return;
      document.getElementById("lightboxImg").src = img.src;
      document.getElementById("lightboxCaption").textContent = img.alt;
      lb.classList.remove("hidden");
    });
  });
  document.getElementById("btnCloseLightbox").addEventListener("click", () => lb.classList.add("hidden"));
  lb.addEventListener("click", (e) => { if (e.target === lb) lb.classList.add("hidden"); });

  // New Model Modal
  const modal = document.getElementById("newModelModal");
  document.getElementById("btnNewModel").addEventListener("click", () => modal.classList.remove("hidden"));
  document.getElementById("btnCloseNewModal").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("btnCancelNew").addEventListener("click", () => modal.classList.add("hidden"));

  const dz = document.getElementById("dropzone");
  const fi = document.getElementById("fileInput");
  dz.addEventListener("click", () => fi.click());
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("drag"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("drag"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("drag");
    if (e.dataTransfer.files[0]) handleUploadFile(e.dataTransfer.files[0]);
  });
  fi.addEventListener("change", (e) => { if (e.target.files[0]) handleUploadFile(e.target.files[0]); });

  document.getElementById("newPreset").addEventListener("change", (e) => {
    const presets = {
      prop: { h: 4.5, tris: 2000 },
      pet: { h: 3.5, tris: 2400 },
      ugc: { h: 2.5, tris: 3200 },
      character: { h: 6.0, tris: 3400 },
    };
    const p = presets[e.target.value];
    if (p) {
      document.getElementById("newHeight").value = p.h;
      document.getElementById("newTris").value = p.tris;
    }
  });

  document.getElementById("btnStartNew").addEventListener("click", async () => {
    const name = document.getElementById("newName").value.trim();
    if (!name) return alert("Pon un nombre al asset (ej: CrystalSword).");
    if (!uploadedBase64) return alert("Sube una imagen de referencia primero.");
    const preset = document.getElementById("newPreset").value;

    const res = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        image_base64: uploadedBase64,
        model: document.getElementById("newHyModel").value,
        seed: Number(document.getElementById("newSeed").value),
        height_studs: Number(document.getElementById("newHeight").value),
        target_tris: Number(document.getElementById("newTris").value),
        mode: preset === "character" ? "quad" : "planar",
        ugc: preset === "ugc",
        max_tris: 4000,
      }),
    });
    const out = await res.json();
    if (!out.ok) return alert(out.error);
    modal.classList.add("hidden");
    switchTab("console");
    pollJob();
  });
}

function handleUploadFile(file) {
  const reader = new FileReader();
  reader.onload = () => {
    uploadedBase64 = reader.result;
    const prev = document.getElementById("uploadPreview");
    prev.src = uploadedBase64;
    prev.classList.remove("hidden");
    document.getElementById("dropzoneText").innerHTML = `<strong>${file.name}</strong> lista`;
    if (!document.getElementById("newName").value) {
      document.getElementById("newName").value = file.name.replace(/\.[^.]+$/, "").replace(/[^a-zA-Z0-9_-]/g, "");
    }
  };
  reader.readAsDataURL(file);
}

function switchTab(tabId) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(".tab-content").forEach((c) => c.classList.toggle("active", c.id === `tab-${tabId}`));
}

function setViewerMode(mode) {
  viewerMode = mode;
  document.getElementById("btnShowLowpoly").classList.toggle("active", mode === "lowpoly");
  document.getElementById("btnShowRaw").classList.toggle("active", mode === "raw");
  loadCurrentGLB();
}

// Boot
init3D();
wireEvents();
refreshStatusAndProjects();
pollJob();
