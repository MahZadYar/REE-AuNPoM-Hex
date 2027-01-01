/**
 * Unified Visual Studio engine for REE-AuNPoM-Hex.
 * Handles:
 *   - 4-group, 17-entry sidebar navigator with live search
 *   - Variation strip (including grouped rows & Metric x Frame switch for 3D landscapes)
 *   - 2D Vector PDF (PDF.js) / SVG Pan & Zoom + Split-Curtain Compare A|B + preloading
 *   - Full-HD MP4 slice-shows with exact H5 9-gas Raman-shift scrubber
 *   - Three.js WebGL Meshopt GLB viewer (lazy-resized, paused rAF when hidden)
 *   - KaTeX captions, cross-modal "Follow the Physics" jump chips, URL hash & keyboard nav
 *   - Phase 1: zero download buttons.
 */

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import * as pdfjsLib from "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.min.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.worker.min.mjs";

const BG_PRESETS = [
  { name: "Dark", hex: 0x161616 },
  { name: "Slate", hex: 0x2e2e2e },
  { name: "White", hex: 0xffffff },
];

const LANDSCAPE_METRICS = [
  { key: "Abs", label: "Abs(λ_R)" },
  { key: "E4_max", label: "E⁴_max(λ_R)" },
  { key: "EE_V", label: "EE_V(Δν̃)" },
  { key: "EE_S", label: "EE_S(Δν̃)" },
];

const state = {
  catalog: null,
  repoBase: "https://github.com/MahZadYar/REE-AuNPoM-Hex",
  viewMode: "directory",
  activeEntryId: "fig-3",
  activeVarId: null,
  searchQuery: "",
  dirSearchQuery: "",
  collapsedGroups: new Set(),

  // 2D Pan/Zoom
  zoom: 1,
  panX: 0,
  panY: 0,
  isDragging: false,
  dragStartX: 0,
  dragStartY: 0,
  dragPanX0: 0,
  dragPanY0: 0,

  // Compare A|B
  compareMode: false,
  compareVarId: null,
  splitPct: 50,
  isSlidingSplit: false,

  // Video
  pendingShiftSeek: null,
  pendingVideoFraction: null,
  activeVideoSweep: null,
  playbackRate: 1,

  // 3D Viewer
  bgIndex: 0,
  autoRotate: false,
  pointSizeScale: 0.5,
  threeInit: false,
  threeRunning: false,
  rafId: null,
  renderer: null,
  scene: null,
  camera: null,
  controls: null,
  gltfLoader: null,
  currentRoot: null,
  currentGlbUrl: null,
  currentCenter: new THREE.Vector3(),
  currentRadius: 1.0,
  currentSize: new THREE.Vector3(1, 1, 1),
  currentMediaType: "glb-nearfield",
  basePointSizes: new WeakMap(),
  loadSeq: 0,
};

// DOM references
const studioShell = document.getElementById("studio-shell");
const studioDir = document.getElementById("studio-directory");
const studioDirStats = document.getElementById("studio-dir-stats");
const studioDirSearch = document.getElementById("studio-dir-search");
const studioDirSections = document.getElementById("studio-dir-sections");
const studioSidebar = document.getElementById("studio-sidebar");
const studioStageCol = document.getElementById("studio-stage-col");
const studioBackBtn = document.getElementById("studio-back-btn");

const navHost = document.getElementById("studio-nav");
const searchInput = document.getElementById("studio-search");
const entryBadge = document.getElementById("stage-entry-badge");
const entryTitle = document.getElementById("stage-entry-title");
const varStrip = document.getElementById("studio-var-strip");
const toolbar = document.getElementById("studio-toolbar");
const viewportCard = document.getElementById("studio-viewport-card");

const stage2d = document.getElementById("stage-2d");
const stage2dInner = document.getElementById("stage-2d-inner");
const stage2dImg = document.getElementById("stage-2d-img");
const stage2dCanvas = document.getElementById("stage-2d-canvas");
const pdfLoadingPill = document.getElementById("pdf-loading-pill");

const compareWrap = document.getElementById("compare-wrap");
const compareLayerA = document.getElementById("compare-layer-a");
const compareLayerB = document.getElementById("compare-layer-b");
const compareImgA = document.getElementById("compare-img-a");
const compareImgB = document.getElementById("compare-img-b");
const compareCanvasA = document.getElementById("compare-canvas-a");
const compareCanvasB = document.getElementById("compare-canvas-b");
const comparePillA = document.getElementById("compare-pill-a");
const comparePillB = document.getElementById("compare-pill-b");
const compareDivider = document.getElementById("compare-divider");

// PDF.js document cache & render sequence guards
const pdfDocCache = new Map();
let pdfRenderSeq = 0;
let compareRenderSeqA = 0;
let compareRenderSeqB = 0;
let activePdfUrl = null;
let pdfZoomTimer = null;
let activeRenderTask = null;

const stageVideo = document.getElementById("stage-video");
const videoEl = document.getElementById("studio-video");
const videoPlayBtn = document.getElementById("video-play-btn");
const ramanReadout = document.getElementById("raman-readout");
const ramanTrack = document.getElementById("raman-track");
const ramanSegIntro = document.getElementById("raman-seg-intro");
const ramanSegSweep = document.getElementById("raman-seg-sweep");
const ramanSegOutro = document.getElementById("raman-seg-outro");
const ramanPlayhead = document.getElementById("raman-playhead");
const ramanGasChips = document.getElementById("raman-gas-chips");

const stage3d = document.getElementById("stage-3d");
const viewerWrap = document.getElementById("viewer-canvas-wrap");
const hudTitle = document.getElementById("hud-title");
const hudSub = document.getElementById("hud-sub");
const loadingOverlay = document.getElementById("loading-overlay");
const loadingLabel = document.getElementById("loading-label");
const loadingPct = document.getElementById("loading-pct");
const progressFill = document.getElementById("progress-fill");
const pointControl = document.getElementById("point-size-control");
const pointSlider = document.getElementById("point-size-slider");
const pointSizeVal = document.getElementById("point-size-val");
const compressionNote = document.getElementById("compression-note");

const capTag = document.getElementById("cap-tag");
const capTitle = document.getElementById("cap-title");
const capScriptLink = document.getElementById("cap-script-link");
const capMetaRow = document.getElementById("cap-meta-row");
const capBody = document.getElementById("cap-body");
const capLinksRow = document.getElementById("cap-links-row");

// =============================================================================
// KaTeX Helper
// =============================================================================
function renderMath(el) {
  if (!el) return;
  const run = () => {
    if (typeof window.renderMathInElement === "function") {
      try {
        window.renderMathInElement(el, {
          delimiters: [
            { left: "$$", right: "$$", display: true },
            { left: "$", right: "$", display: false },
          ],
          throwOnError: false,
          strict: false,
        });
      } catch (e) {
        console.warn("KaTeX render warning:", e);
      }
    }
  };
  if (typeof window.renderMathInElement === "function") {
    run();
  } else {
    window.addEventListener("load", run, { once: true });
    setTimeout(run, 350);
  }
}

// =============================================================================
// Catalog Helpers & URL Hash Sync
// =============================================================================
function getEntry(id = state.activeEntryId) {
  return state.catalog.studio.find((e) => e.id === id) || state.catalog.studio[0];
}

function getVar(entry, varId = state.activeVarId) {
  if (!entry) return null;
  return entry.variations.find((v) => v.id === varId) || entry.variations[0];
}

function parseHash() {
  const raw = window.location.hash.replace(/^#/, "");
  const params = new URLSearchParams(raw);
  return {
    entry: params.get("entry"),
    varId: params.get("var"),
    shift: params.get("shift") !== null ? Number(params.get("shift")) : null,
  };
}

function updateHash(extraShift = null) {
  const params = new URLSearchParams();
  params.set("entry", state.activeEntryId);
  if (state.activeVarId) params.set("var", state.activeVarId);
  if (extraShift !== null && Number.isFinite(extraShift)) {
    params.set("shift", String(Math.round(extraShift)));
  }
  const next = `#${params.toString()}`;
  if (window.location.hash !== next) {
    window.history.replaceState({}, "", `${window.location.pathname}${next}`);
  }
}

// =============================================================================
// Left Navigator Rail
// =============================================================================
function renderNav() {
  const q = state.searchQuery.trim().toLowerCase();
  navHost.innerHTML = "";

  for (const grp of state.catalog.studioGroups) {
    const entries = state.catalog.studio.filter((e) => {
      if (e.group !== grp.id) return false;
      if (!q) return true;
      if (`${e.title} ${e.badge}`.toLowerCase().includes(q)) return true;
      return e.variations.some((v) => `${v.label} ${v.title} ${v.tag} ${v.caption}`.toLowerCase().includes(q));
    });
    if (!entries.length) continue;

    const wrap = document.createElement("div");
    const isCollapsed = !q && state.collapsedGroups.has(grp.id);
    wrap.className = `studio-group${isCollapsed ? " collapsed" : ""}`;

    const head = document.createElement("button");
    head.type = "button";
    head.className = "studio-group-head";
    head.innerHTML = `<span>${grp.label}</span><span>${isCollapsed ? "▸" : "▾"}</span>`;
    head.addEventListener("click", () => {
      if (state.collapsedGroups.has(grp.id)) state.collapsedGroups.delete(grp.id);
      else state.collapsedGroups.add(grp.id);
      renderNav();
    });
    wrap.appendChild(head);

    const items = document.createElement("div");
    items.className = "studio-group-items";
    for (const e of entries) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `studio-entry-btn${e.id === state.activeEntryId ? " active" : ""}`;
      btn.innerHTML = `
        <span class="studio-entry-title">${e.title}</span>
        <span class="studio-entry-badge">${e.badge}</span>
      `;
      btn.addEventListener("click", () => selectEntry(e.id));
      items.appendChild(btn);
    }
    wrap.appendChild(items);
    navHost.appendChild(wrap);
  }
}

// =============================================================================
// Selection, Directory Landing View & Variation Rendering
// =============================================================================
const GROUP_ACCENT = {
  main: "accent-a",
  series: "accent-b",
  interactive3d: "accent-c",
  audits: "accent-d",
};

const GROUP_BADGE = {
  main: "badge-a",
  series: "badge-b",
  interactive3d: "badge-c",
  audits: "badge-d",
};

function showDirectory({ updateUrl = true } = {}) {
  state.viewMode = "directory";
  videoEl.pause();
  stopThreeLoop();
  studioShell.classList.add("is-directory");
  studioDir.style.display = "block";
  studioSidebar.style.display = "none";
  studioStageCol.style.display = "none";
  if (updateUrl && window.location.hash) {
    window.history.replaceState({}, "", window.location.pathname + window.location.search);
  }
  renderDirectory();
  window.scrollTo({ top: 0, behavior: "auto" });
}

function showStage() {
  state.viewMode = "stage";
  studioShell.classList.remove("is-directory");
  studioDir.style.display = "none";
  studioSidebar.style.display = "flex";
  studioStageCol.style.display = "flex";
}

function renderDirectory() {
  if (!state.catalog) return;
  const totalEntries = state.catalog.studio.length;
  const totalVars = state.catalog.studio.reduce((s, e) => s + e.variations.length, 0);
  const nMovies = state.catalog.movies?.length || 0;
  const nModels = (state.catalog.models?.nearfield?.length || 0) + (state.catalog.models?.landscapes?.length || 0);
  studioDirStats.innerHTML = `
    <span class="badge badge-a">${totalEntries} entries</span>
    <span class="badge badge-b">${totalVars} items</span>
    <span class="badge badge-c">${nModels} 3D GLB · ${nMovies} MP4</span>
  `;

  studioDirSections.innerHTML = "";
  const q = state.dirSearchQuery.trim().toLowerCase();
  let shownAny = false;

  for (const grp of state.catalog.studioGroups) {
    const entries = state.catalog.studio.filter((e) => {
      if (e.group !== grp.id) return false;
      if (!q) return true;
      const hay = [
        e.title,
        e.badge,
        grp.label,
        ...e.variations.map((v) => `${v.label} ${v.title} ${v.caption || ""}`),
      ].join(" ").toLowerCase();
      return hay.includes(q);
    });
    if (!entries.length) continue;
    shownAny = true;

    const sec = document.createElement("div");
    sec.className = "hub-section";
    sec.innerHTML = `
      <div class="hub-section-head">
        <h2>${grp.label}</h2>
        <span class="hub-section-count">${entries.length} entr${entries.length === 1 ? "y" : "ies"}</span>
      </div>
    `;
    const grid = document.createElement("div");
    grid.className = "hub-grid";

    for (const e of entries) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = `hub-card ${GROUP_ACCENT[grp.id] || "accent-a"}`;
      const firstCap = (e.variations[0]?.caption || "").replace(/\s+/g, " ").trim();
      const shortDesc = firstCap.length > 155 ? firstCap.slice(0, 152).trim() + "…" : firstCap;
      const types = new Set(e.variations.map((v) => v.mediaType));
      const chips = [];
      if (e.variations.length > 1) chips.push(`${e.variations.length} items`);
      if (types.has("image")) chips.push("Vector PDF/SVG");
      if (types.has("glb-nearfield") || types.has("glb-landscape")) chips.push("Interactive 3D");
      if (types.has("video")) chips.push("Full-HD MP4");
      if (e.comparable) chips.push("Compare A|B");
      if (e.variations.length > 1 && e.variations.length <= 4) {
        chips.splice(0, 1, ...e.variations.map((v) => v.label));
      }

      card.innerHTML = `
        <div class="hub-card-top">
          <span class="badge ${GROUP_BADGE[grp.id] || "badge-a"}">${e.badge}</span>
          <span class="hub-section-count">${e.variations.length > 1 ? "Open series →" : "Open →"}</span>
        </div>
        <h3 class="hub-card-title">${e.title}</h3>
        <p class="hub-card-desc">${shortDesc}</p>
        <div class="hub-card-chips">${chips.slice(0, 5).map((c) => `<span class="hub-chip">${c}</span>`).join("")}</div>
      `;
      card.addEventListener("click", () => selectEntry(e.id));
      grid.appendChild(card);
    }

    sec.appendChild(grid);
    studioDirSections.appendChild(sec);
  }

  if (!shownAny) {
    const empty = document.createElement("div");
    empty.className = "hub-empty";
    empty.textContent = `No visualizations match "${state.dirSearchQuery}".`;
    studioDirSections.appendChild(empty);
  }
}

function selectEntry(entryId, varId = null, shiftSeek = null) {
  const entry = getEntry(entryId);
  if (!entry) return;
  showStage();
  const changedEntry = entry.id !== state.activeEntryId;
  state.activeEntryId = entry.id;
  if (changedEntry) {
    state.compareMode = false;
    state.compareVarId = null;
    resetZoom();
  }
  const chosenVar = getVar(entry, varId || entry.variations[0].id);
  state.activeVarId = chosenVar.id;
  state.pendingShiftSeek = shiftSeek;

  renderNav();
  renderActiveStage({ preserveCamera: false });
  updateHash(shiftSeek);
}

function selectVariation(varId, { preserveCamera = false, shiftSeek = null } = {}) {
  const entry = getEntry();
  const chosen = getVar(entry, varId);
  if (!chosen) return;
  state.activeVarId = chosen.id;
  state.pendingShiftSeek = shiftSeek;
  if (state.compareMode && state.compareVarId === chosen.id) {
    const fallback = entry.variations.find((v) => v.mediaType === "image" && v.id !== chosen.id);
    state.compareVarId = fallback ? fallback.id : null;
  }
  renderActiveStage({ preserveCamera });
  updateHash(shiftSeek);
}

function renderVariationStrip(entry, activeVar) {
  if (entry.variations.length <= 1) {
    varStrip.style.display = "none";
    varStrip.innerHTML = "";
    return;
  }
  varStrip.style.display = "flex";
  varStrip.innerHTML = "";

  // Special ergonomic 2-row Metric x Frame picker for 3D Metric Landscapes
  if (entry.id === "series-landscapes-3d") {
    const isGlb = activeVar.mediaType === "glb-landscape";
    const curMetric = isGlb ? activeVar.metric : "EE_V";
    const curFrame = isGlb ? activeVar.frame : "comoving";

    const rowM = document.createElement("div");
    rowM.className = "var-group-row";
    rowM.innerHTML = `<span class="var-group-label">3D Metric</span>`;
    for (const m of LANDSCAPE_METRICS) {
      const targetId = `${m.key}_${curFrame}`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `var-chip${isGlb && curMetric === m.key ? " active" : ""}`;
      btn.textContent = m.label;
      btn.addEventListener("click", () => selectVariation(targetId, { preserveCamera: isGlb }));
      rowM.appendChild(btn);
    }
    varStrip.appendChild(rowM);

    const rowF = document.createElement("div");
    rowF.className = "var-group-row";
    rowF.innerHTML = `<span class="var-group-label">Frame</span>`;
    for (const fr of [
      { key: "static", label: "Static Laser F_L" },
      { key: "comoving", label: "Co-Moving Scattering F_R" },
    ]) {
      const targetId = `${curMetric}_${fr.key}`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `var-chip${isGlb && curFrame === fr.key ? " frame-active" : ""}`;
      btn.textContent = fr.label;
      btn.addEventListener("click", () => selectVariation(targetId, { preserveCamera: isGlb }));
      rowF.appendChild(btn);
    }
    varStrip.appendChild(rowF);

    const refs = entry.variations.filter((v) => v.mediaType === "image");
    if (refs.length) {
      const rowR = document.createElement("div");
      rowR.className = "var-group-row";
      rowR.innerHTML = `<span class="var-group-label">2D Refs</span>`;
      for (const rv of refs) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `var-chip${activeVar.id === rv.id ? " active" : ""}`;
        btn.textContent = rv.label;
        btn.addEventListener("click", () => selectVariation(rv.id));
        rowR.appendChild(btn);
      }
      varStrip.appendChild(rowR);
    }
    return;
  }

  // Standard grouped / flat chips
  const groups = [];
  const byGroup = new Map();
  for (const v of entry.variations) {
    const gk = v.varGroup || "";
    if (!byGroup.has(gk)) {
      byGroup.set(gk, []);
      groups.push(gk);
    }
    byGroup.get(gk).push(v);
  }

  for (const gk of groups) {
    const row = document.createElement("div");
    row.className = "var-group-row";
    if (gk) {
      const lbl = document.createElement("span");
      lbl.className = "var-group-label";
      lbl.textContent = gk;
      row.appendChild(lbl);
    }
    for (const v of byGroup.get(gk)) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `var-chip${v.id === activeVar.id ? " active" : ""}`;
      btn.textContent = v.label;
      btn.addEventListener("click", () => selectVariation(v.id, { preserveCamera: false }));
      row.appendChild(btn);
    }
    varStrip.appendChild(row);
  }
}

function renderToolbar(entry, activeVar) {
  toolbar.innerHTML = "";
  const left = document.createElement("div");
  left.className = "toolbar-group";
  const right = document.createElement("div");
  right.className = "toolbar-group";

  if (activeVar.mediaType === "image") {
    const makeBtn = (label, onClick, active = false) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = `tb-btn${active ? " active" : ""}`;
      b.textContent = label;
      b.addEventListener("click", onClick);
      return b;
    };

    if (!state.compareMode) {
      left.appendChild(makeBtn("−", () => setZoom(state.zoom / 1.3)));
      left.appendChild(makeBtn("Fit", () => resetZoom(), Math.abs(state.zoom - 1) < 0.02));
      left.appendChild(makeBtn("100%", () => setZoom(1.5)));
      left.appendChild(makeBtn("+", () => setZoom(state.zoom * 1.3)));
      const st = document.createElement("span");
      st.id = "zoom-status";
      st.className = "tb-status";
      st.textContent = `${Math.round(state.zoom * 100)}%`;
      left.appendChild(st);
    } else {
      const lbl = document.createElement("span");
      lbl.className = "tb-status";
      lbl.innerHTML = `<strong>A:</strong> ${activeVar.label} &nbsp;|&nbsp; <strong>B:</strong>`;
      left.appendChild(lbl);

      const sel = document.createElement("select");
      sel.className = "tb-select";
      sel.setAttribute("aria-label", "Choose comparison image B");
      const imgs = entry.variations.filter((v) => v.mediaType === "image" && v.id !== activeVar.id);
      for (const iv of imgs) {
        const opt = document.createElement("option");
        opt.value = iv.id;
        opt.textContent = iv.label;
        if (iv.id === state.compareVarId) opt.selected = true;
        sel.appendChild(opt);
      }
      sel.addEventListener("change", () => {
        state.compareVarId = sel.value;
        applyCompareView(entry, activeVar);
      });
      left.appendChild(sel);
    }

    if (entry.comparable && entry.variations.filter((v) => v.mediaType === "image").length > 1) {
      right.appendChild(makeBtn("Compare A|B", toggleCompareMode, state.compareMode));
    }
    right.appendChild(makeBtn("Fullscreen", toggleFullscreen));
  } else if (activeVar.mediaType === "video") {
    const speeds = [0.25, 0.5, 1, 1.5, 2];
    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "tb-btn";
    playBtn.textContent = videoEl.paused ? "Play" : "Pause";
    playBtn.addEventListener("click", () => {
      if (videoEl.paused) videoEl.play();
      else videoEl.pause();
      playBtn.textContent = videoEl.paused ? "Play" : "Pause";
    });
    videoEl.onplay = () => { playBtn.textContent = "Pause"; };
    videoEl.onpause = () => { playBtn.textContent = "Play"; };
    left.appendChild(playBtn);

    const stepBack = document.createElement("button");
    stepBack.type = "button";
    stepBack.className = "tb-btn";
    stepBack.textContent = "← Frame";
    stepBack.addEventListener("click", () => {
      videoEl.pause();
      videoEl.currentTime = Math.max(0, videoEl.currentTime - 1 / 60);
    });
    const stepFwd = document.createElement("button");
    stepFwd.type = "button";
    stepFwd.className = "tb-btn";
    stepFwd.textContent = "Frame →";
    stepFwd.addEventListener("click", () => {
      videoEl.pause();
      videoEl.currentTime = Math.min(videoEl.duration || 15, videoEl.currentTime + 1 / 60);
    });
    left.appendChild(stepBack);
    left.appendChild(stepFwd);

    for (const sp of speeds) {
      const sb = document.createElement("button");
      sb.type = "button";
      sb.className = `tb-btn${state.playbackRate === sp ? " active" : ""}`;
      sb.textContent = `${sp}×`;
      sb.addEventListener("click", () => {
        state.playbackRate = sp;
        videoEl.playbackRate = sp;
        renderToolbar(entry, activeVar);
      });
      right.appendChild(sb);
    }
    const fsBtn = document.createElement("button");
    fsBtn.type = "button";
    fsBtn.className = "tb-btn";
    fsBtn.textContent = "Fullscreen";
    fsBtn.addEventListener("click", toggleFullscreen);
    right.appendChild(fsBtn);
  } else {
    // 3D GLB Controls (no download button)
    for (const cam of [
      { key: "iso", label: "Iso" },
      { key: "top", label: "Top" },
      { key: "front", label: "Front" },
      { key: "side", label: "Side" },
      { key: "reset", label: "Reset" },
    ]) {
      const cb = document.createElement("button");
      cb.type = "button";
      cb.className = "tb-btn";
      cb.textContent = cam.label;
      cb.addEventListener("click", () => setCameraPreset(cam.key));
      left.appendChild(cb);
    }

    const arBtn = document.createElement("button");
    arBtn.type = "button";
    arBtn.className = `tb-btn${state.autoRotate ? " active" : ""}`;
    arBtn.textContent = "Auto-Rotate";
    arBtn.addEventListener("click", () => {
      state.autoRotate = !state.autoRotate;
      renderToolbar(entry, activeVar);
    });
    right.appendChild(arBtn);

    const bgBtn = document.createElement("button");
    bgBtn.type = "button";
    bgBtn.className = "tb-btn";
    bgBtn.textContent = `BG: ${BG_PRESETS[state.bgIndex].name}`;
    bgBtn.addEventListener("click", () => {
      state.bgIndex = (state.bgIndex + 1) % BG_PRESETS.length;
      const preset = BG_PRESETS[state.bgIndex];
      if (state.scene) state.scene.background.setHex(preset.hex);
      viewerWrap.style.background = `#${preset.hex.toString(16).padStart(6, "0")}`;
      renderToolbar(entry, activeVar);
    });
    right.appendChild(bgBtn);

    const fsBtn = document.createElement("button");
    fsBtn.type = "button";
    fsBtn.className = "tb-btn";
    fsBtn.textContent = "Fullscreen";
    fsBtn.addEventListener("click", toggleFullscreen);
    right.appendChild(fsBtn);
  }

  toolbar.appendChild(left);
  toolbar.appendChild(right);
}

function renderCaptionPanel(entry, activeVar) {
  capTag.textContent = activeVar.tag || entry.badge;
  capTitle.textContent = activeVar.title || entry.title;
  capScriptLink.href = `${state.repoBase}/tree/main/code/visualizations/${activeVar.scriptPkg || "metric-landscapes"}`;

  capMetaRow.innerHTML = "";
  for (const m of activeVar.meta || []) {
    if (/^(Source|Label|Format|H5 Grid|Saved):?|Meshopt|MB\)$/i.test(m)) continue;
    const pill = document.createElement("span");
    pill.className = "meta-pill";
    pill.textContent = m;
    capMetaRow.appendChild(pill);
  }

  capBody.innerHTML = activeVar.captionHtml || activeVar.caption || "";
  renderMath(capBody);

  const links = activeVar.links || [];
  if (!links.length) {
    capLinksRow.style.display = "none";
    capLinksRow.innerHTML = "";
  } else {
    capLinksRow.style.display = "flex";
    capLinksRow.innerHTML = `<span class="cap-links-label">Follow the Physics</span>`;
    for (const lk of links) {
      if (lk.href) {
        const a = document.createElement("a");
        a.className = "jump-chip";
        a.href = lk.href;
        a.textContent = `${lk.label} →`;
        capLinksRow.appendChild(a);
      } else {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "jump-chip";
        btn.textContent = `${lk.label} →`;
        btn.addEventListener("click", () => selectEntry(lk.entry, lk.var || null, lk.shift ?? null));
        capLinksRow.appendChild(btn);
      }
    }
  }
}

let lastTrackedViewKey = "";

function trackStudioView(entry, activeVar) {
  const key = `${entry.id}::${activeVar.id}`;
  if (key === lastTrackedViewKey) return;
  lastTrackedViewKey = key;
  if (typeof window.gtag === "function") {
    window.gtag("event", "studio_view", {
      entry_id: entry.id,
      variation_id: activeVar.id,
      media_type: activeVar.mediaType,
      asset_title: activeVar.title || entry.title,
    });
  }
}

function renderActiveStage({ preserveCamera = false } = {}) {
  const entry = getEntry();
  const activeVar = getVar(entry);
  if (!entry || !activeVar) return;
  trackStudioView(entry, activeVar);

  entryBadge.textContent = entry.badge;
  entryTitle.textContent = entry.title;

  renderVariationStrip(entry, activeVar);
  renderToolbar(entry, activeVar);
  renderCaptionPanel(entry, activeVar);

  // Switch active viewport container
  const isImg = activeVar.mediaType === "image";
  const isVid = activeVar.mediaType === "video";
  const is3d = activeVar.mediaType === "glb-nearfield" || activeVar.mediaType === "glb-landscape";

  stage2d.style.display = isImg ? "flex" : "none";
  stageVideo.style.display = isVid ? "flex" : "none";
  stage3d.style.display = is3d ? "flex" : "none";

  if (!isVid) {
    videoEl.pause();
  }
  if (!is3d) {
    stopThreeLoop();
  }

  if (isImg) {
    apply2dView(entry, activeVar);
    preloadAdjacentImages(entry, activeVar);
  } else if (isVid) {
    applyVideoView(activeVar);
  } else if (is3d) {
    ensureThreeInit();
    startThreeLoop();
    requestAnimationFrame(() => {
      handleResize();
      loadGlbModel(activeVar, { preserveCamera });
    });
  }
}

// =============================================================================
// 2D Vector PDF (PDF.js) / SVG Pan/Zoom + Split-Curtain Compare A|B
// =============================================================================
function getPdfDoc(url) {
  if (!pdfDocCache.has(url)) {
    const task = pdfjsLib.getDocument({ url });
    pdfDocCache.set(url, task.promise.catch((err) => {
      pdfDocCache.delete(url);
      throw err;
    }));
  }
  return pdfDocCache.get(url);
}

async function renderPdfToCanvas(url, canvas, { targetWidthPx = 1800, seqGuard = null, trackMain = false } = {}) {
  const doc = await getPdfDoc(url);
  if (seqGuard && !seqGuard()) return false;
  const page = await doc.getPage(1);
  if (seqGuard && !seqGuard()) return false;

  const baseVp = page.getViewport({ scale: 1 });
  const clampedW = Math.min(4096, Math.max(1000, targetWidthPx));
  const scale = clampedW / Math.max(baseVp.width, 1);
  const vp = page.getViewport({ scale });

  if (trackMain && activeRenderTask) {
    try { activeRenderTask.cancel(); } catch (_) {}
    activeRenderTask = null;
  }

  // Render onto an offscreen canvas first to avoid blank flashes on swap/zoom
  const off = document.createElement("canvas");
  off.width = Math.max(1, Math.round(vp.width));
  off.height = Math.max(1, Math.round(vp.height));
  const offCtx = off.getContext("2d", { alpha: true });

  const task = page.render({ canvasContext: offCtx, viewport: vp, background: "rgba(0,0,0,0)" });
  if (trackMain) activeRenderTask = task;
  try {
    await task.promise;
  } catch (err) {
    if (err?.name === "RenderingCancelledException") return false;
    throw err;
  } finally {
    if (trackMain && activeRenderTask === task) activeRenderTask = null;
  }

  if (seqGuard && !seqGuard()) return false;
  canvas.width = off.width;
  canvas.height = off.height;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(off, 0, 0);
  return true;
}

function schedulePdfZoomRerender() {
  if (!activePdfUrl || state.compareMode) return;
  clearTimeout(pdfZoomTimer);
  pdfZoomTimer = setTimeout(() => {
    if (!activePdfUrl || state.compareMode) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const stageW = Math.max(stage2d.clientWidth || 1000, 600);
    const targetW = Math.round(stageW * dpr * Math.max(1, state.zoom));
    const seq = ++pdfRenderSeq;
    renderPdfToCanvas(activePdfUrl, stage2dCanvas, {
      targetWidthPx: Math.max(1400, targetW),
      seqGuard: () => seq === pdfRenderSeq,
      trackMain: true,
    }).catch((err) => console.warn("PDF zoom re-render failed:", err));
  }, 120);
}

function applyZoomTransform() {
  stage2dInner.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
  stage2d.classList.toggle("is-zoomed", !state.compareMode && state.zoom > 1.02);
  const st = document.getElementById("zoom-status");
  if (st) st.textContent = `${Math.round(state.zoom * 100)}%`;
}

function setZoom(nextZoom) {
  state.zoom = Math.max(1, Math.min(5, nextZoom));
  if (state.zoom <= 1.01) {
    state.panX = 0;
    state.panY = 0;
  }
  applyZoomTransform();
  schedulePdfZoomRerender();
}

function resetZoom() {
  state.zoom = 1;
  state.panX = 0;
  state.panY = 0;
  applyZoomTransform();
}

function getThemeSrc(v) {
  if (!v) return "";
  const isDark = document.documentElement.dataset.theme === "dark";
  return isDark && v.darkSrc ? v.darkSrc : v.src;
}

function apply2dView(entry, activeVar) {
  const isPdf = activeVar.format === "pdf";
  const isSvg = activeVar.format === "svg";
  const srcUrl = getThemeSrc(activeVar);
  if (state.compareMode && entry.comparable) {
    activePdfUrl = null;
    pdfLoadingPill.style.display = "none";
    stage2dInner.style.display = "none";
    compareWrap.style.display = "grid";
    if (!state.compareVarId || state.compareVarId === activeVar.id) {
      const alt = entry.variations.find((v) => v.mediaType === "image" && v.id !== activeVar.id);
      state.compareVarId = alt ? alt.id : activeVar.id;
    }
    applyCompareView(entry, activeVar);
  } else {
    state.compareMode = false;
    compareWrap.style.display = "none";
    stage2dInner.style.display = "flex";
    if (isPdf) {
      activePdfUrl = srcUrl;
      stage2dImg.style.display = "none";
      stage2dCanvas.style.display = "block";
      pdfLoadingPill.style.display = "block";
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const stageW = Math.max(stage2d.clientWidth || 1000, 700);
      const targetW = Math.max(1400, Math.round(stageW * dpr * Math.max(1, state.zoom)));
      const seq = ++pdfRenderSeq;
      renderPdfToCanvas(srcUrl, stage2dCanvas, {
        targetWidthPx: targetW,
        seqGuard: () => seq === pdfRenderSeq,
        trackMain: true,
      })
        .then(() => {
          if (seq === pdfRenderSeq) pdfLoadingPill.style.display = "none";
        })
        .catch((err) => {
          console.error("PDF render error:", err);
          if (seq === pdfRenderSeq) {
            pdfLoadingPill.textContent = "PDF render failed";
            pdfLoadingPill.style.display = "block";
          }
        });
    } else {
      activePdfUrl = null;
      pdfRenderSeq++;
      pdfLoadingPill.style.display = "none";
      stage2dCanvas.style.display = "none";
      stage2dImg.style.display = "block";
      stage2dImg.classList.toggle("svg-plate", isSvg);
      if (stage2dImg.getAttribute("src") !== srcUrl) {
        stage2dImg.src = srcUrl;
      }
      stage2dImg.alt = `${activeVar.tag}: ${activeVar.title}`;
    }
    applyZoomTransform();
  }
}

function applyCompareView(entry, activeVar) {
  const varB = entry.variations.find((v) => v.id === state.compareVarId) || activeVar;
  comparePillA.textContent = `A: ${activeVar.label}`;
  comparePillB.textContent = `B: ${varB.label}`;
  updateSplitCurtain(state.splitPct);

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const targetW = Math.min(3000, Math.max(1400, Math.round((compareWrap.clientWidth || stage2d.clientWidth || 1000) * dpr)));

  const renderSlot = (v, imgEl, canvasEl, isA) => {
    const u = getThemeSrc(v);
    if (v.format === "pdf") {
      imgEl.style.display = "none";
      canvasEl.style.display = "block";
      const seq = isA ? ++compareRenderSeqA : ++compareRenderSeqB;
      renderPdfToCanvas(u, canvasEl, {
        targetWidthPx: targetW,
        seqGuard: () => seq === (isA ? compareRenderSeqA : compareRenderSeqB),
      }).catch((err) => console.warn("Compare PDF error:", err));
    } else {
      canvasEl.style.display = "none";
      imgEl.style.display = "block";
      if (imgEl.getAttribute("src") !== u) imgEl.src = u;
      imgEl.alt = v.title;
    }
  };

  renderSlot(activeVar, compareImgA, compareCanvasA, true);
  renderSlot(varB, compareImgB, compareCanvasB, false);
}

function updateSplitCurtain(pct) {
  state.splitPct = Math.max(2, Math.min(98, pct));
  compareLayerA.style.clipPath = `inset(0 ${100 - state.splitPct}% 0 0)`;
  compareLayerB.style.clipPath = `inset(0 0 0 ${state.splitPct}%)`;
  compareDivider.style.left = `${state.splitPct}%`;
  compareDivider.setAttribute("aria-valuenow", String(Math.round(state.splitPct)));
}

function setSplitFromClientX(clientX) {
  const rect = compareWrap.getBoundingClientRect();
  const pct = ((clientX - rect.left) / Math.max(rect.width, 1)) * 100;
  updateSplitCurtain(pct);
}

function toggleCompareMode() {
  const entry = getEntry();
  const activeVar = getVar(entry);
  if (!entry?.comparable || activeVar.mediaType !== "image") return;
  state.compareMode = !state.compareMode;
  if (state.compareMode) {
    resetZoom();
    if (!state.compareVarId || state.compareVarId === activeVar.id) {
      const idx = entry.variations.findIndex((v) => v.id === activeVar.id);
      const next = entry.variations.slice(idx + 1).find((v) => v.mediaType === "image")
        || entry.variations.find((v) => v.mediaType === "image" && v.id !== activeVar.id);
      state.compareVarId = next ? next.id : activeVar.id;
    }
    if (typeof window.gtag === "function") {
      window.gtag("event", "compare_toggle", {
        entry_id: entry.id,
        variation_id: activeVar.id,
        compare_variation_id: state.compareVarId,
      });
    }
  }
  renderToolbar(entry, activeVar);
  apply2dView(entry, activeVar);
}

function preloadAdjacentImages(entry, activeVar) {
  const imgs = entry.variations.filter((v) => v.mediaType === "image");
  const idx = imgs.findIndex((v) => v.id === activeVar.id);
  for (const offset of [-1, 1]) {
    const neighbor = imgs[idx + offset];
    if (!neighbor) continue;
    const nu = getThemeSrc(neighbor);
    if (neighbor.format === "pdf") {
      getPdfDoc(nu).catch(() => {});
    } else {
      const pre = new Image();
      pre.src = nu;
    }
  }
}

// 2D mouse/wheel/touch handlers (wheel scrolls page normally unless Ctrl/Meta held)
stage2d.addEventListener("wheel", (e) => {
  if (state.compareMode || !(e.ctrlKey || e.metaKey)) return;
  e.preventDefault();
  const factor = e.deltaY < 0 ? 1.18 : 1 / 1.18;
  setZoom(state.zoom * factor);
}, { passive: false });

stage2d.addEventListener("pointerdown", (e) => {
  if (state.compareMode || state.zoom <= 1.02) return;
  state.isDragging = true;
  state.dragStartX = e.clientX;
  state.dragStartY = e.clientY;
  state.dragPanX0 = state.panX;
  state.dragPanY0 = state.panY;
  stage2d.classList.add("is-dragging");
  stage2d.setPointerCapture?.(e.pointerId);
});

window.addEventListener("pointermove", (e) => {
  if (!state.isSlidingSplit) return;
  setSplitFromClientX(e.clientX);
});

stage2d.addEventListener("pointermove", (e) => {
  if (state.isSlidingSplit || !state.isDragging) return;
  state.panX = state.dragPanX0 + (e.clientX - state.dragStartX);
  state.panY = state.dragPanY0 + (e.clientY - state.dragStartY);
  applyZoomTransform();
});

const stopDrag = () => {
  state.isDragging = false;
  state.isSlidingSplit = false;
  stage2d.classList.remove("is-dragging");
};
window.addEventListener("pointerup", stopDrag);
window.addEventListener("pointercancel", stopDrag);

compareDivider.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  e.stopPropagation();
  state.isSlidingSplit = true;
  setSplitFromClientX(e.clientX);
  compareDivider.setPointerCapture?.(e.pointerId);
});

compareDivider.addEventListener("keydown", (e) => {
  if (!state.compareMode) return;
  const step = e.shiftKey ? 10 : 2;
  if (e.key === "ArrowLeft") {
    e.preventDefault();
    updateSplitCurtain(state.splitPct - step);
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    updateSplitCurtain(state.splitPct + step);
  }
});

compareWrap.addEventListener("pointerdown", (e) => {
  if (!state.compareMode) return;
  e.preventDefault();
  state.isSlidingSplit = true;
  setSplitFromClientX(e.clientX);
  compareWrap.setPointerCapture?.(e.pointerId);
});

// =============================================================================
// MP4 Video Stage & Exact H5 9-Gas Raman-Shift Scrubber
// =============================================================================
function shiftToFraction(shiftCm1, sweep) {
  const lamR = 1.0 / (1.0 / sweep.lamLaserNm - 1e-7 * shiftCm1);
  const u = Math.max(0, Math.min(1, (lamR - sweep.lamMinNm) / (sweep.lamMaxNm - sweep.lamMinNm)));
  return (sweep.holdIntroFrames + sweep.sweepFrames * u) / sweep.totalFrames;
}

function fractionToReadout(frac, sweep) {
  const frame = frac * sweep.totalFrames;
  if (frame <= sweep.holdIntroFrames) {
    return { shift: 0, lamR: sweep.lamLaserNm, phase: "Intro Hold" };
  }
  if (frame >= sweep.holdIntroFrames + sweep.sweepFrames) {
    return { shift: 4200, lamR: sweep.lamMaxNm, phase: "Spectral Avg Outro" };
  }
  const u = (frame - sweep.holdIntroFrames) / sweep.sweepFrames;
  const lamR = sweep.lamMinNm + u * (sweep.lamMaxNm - sweep.lamMinNm);
  const shift = (1 / sweep.lamLaserNm - 1 / lamR) * 1e7;
  return { shift: Math.max(0, shift), lamR, phase: "Sweep" };
}

function updateVideoReadout(frac, sweep) {
  const f = Math.max(0, Math.min(1, frac));
  ramanPlayhead.style.left = `${(f * 100).toFixed(2)}%`;
  if (!sweep) return;
  const ro = fractionToReadout(f, sweep);
  if (ro.phase === "Sweep") {
    ramanReadout.textContent = `Δν̃ ≈ ${Math.round(ro.shift)} cm⁻¹ · λ_R ≈ ${ro.lamR.toFixed(1)} nm`;
  } else if (ro.phase === "Intro Hold") {
    ramanReadout.textContent = `Δν̃ = 0 cm⁻¹ · λ_L = 785.0 nm (Intro Hold)`;
  } else {
    ramanReadout.textContent = `Δν̃ ∈ [0, 4200] cm⁻¹ (Spectral Average Outro)`;
  }
  ramanGasChips.querySelectorAll(".gas-seek-btn").forEach((btn) => {
    const m = btn.textContent.match(/·\s*(\d+)/);
    if (m) btn.classList.toggle("active", ro.phase === "Sweep" && Math.abs(ro.shift - Number(m[1])) < 90);
    else btn.classList.remove("active");
  });
}

function applyVideoView(activeVar) {
  const sweep = activeVar.sweep;
  state.activeVideoSweep = sweep;
  const introPct = (sweep.holdIntroFrames / sweep.totalFrames) * 100;
  const sweepPct = (sweep.sweepFrames / sweep.totalFrames) * 100;
  const outroPct = (sweep.holdOutroFrames / sweep.totalFrames) * 100;

  ramanSegIntro.style.width = `${introPct}%`;
  ramanSegSweep.style.left = `${introPct}%`;
  ramanSegSweep.style.width = `${sweepPct}%`;
  ramanSegOutro.style.width = `${outroPct}%`;

  const renderGasChips = (curShift = -1) => {
    ramanGasChips.innerHTML = "";
    const introBtn = document.createElement("button");
    introBtn.type = "button";
    introBtn.className = "gas-seek-btn";
    introBtn.textContent = "0 cm⁻¹ (Laser)";
    introBtn.addEventListener("click", () => seekVideoToFraction(introPct / 100));
    ramanGasChips.appendChild(introBtn);

    for (const gm of activeVar.gasMarkers || []) {
      const btn = document.createElement("button");
      btn.type = "button";
      const isNear = Math.abs(curShift - gm.shiftCm1) < 90;
      btn.className = `gas-seek-btn${isNear ? " active" : ""}`;
      btn.textContent = `${gm.label} · ${gm.shiftCm1}`;
      btn.addEventListener("click", () => seekVideoToFraction(gm.timeFraction));
      ramanGasChips.appendChild(btn);
    }

    const avgBtn = document.createElement("button");
    avgBtn.type = "button";
    avgBtn.className = "gas-seek-btn";
    avgBtn.textContent = "Spectral Avg";
    avgBtn.addEventListener("click", () => seekVideoToFraction((introPct + sweepPct + 2) / 100));
    ramanGasChips.appendChild(avgBtn);
  };

  renderGasChips(0);

  const srcChanged = videoEl.getAttribute("src") !== activeVar.src;
  if (srcChanged) {
    state.pendingVideoFraction = null;
    videoEl.pause();
    videoEl.src = activeVar.src;
    videoEl.load();
    updateVideoReadout(0, sweep);
  }
  videoEl.playbackRate = state.playbackRate;
  syncVideoPlayUi();

  const flushPendingSeek = () => {
    if (!Number.isFinite(videoEl.duration) || videoEl.duration <= 0) return;
    if (state.pendingShiftSeek !== null && Number.isFinite(state.pendingShiftSeek)) {
      const f = shiftToFraction(state.pendingShiftSeek, sweep);
      state.pendingShiftSeek = null;
      seekVideoToFraction(f);
      return;
    }
    if (state.pendingVideoFraction !== null && Number.isFinite(state.pendingVideoFraction)) {
      const f = state.pendingVideoFraction;
      if (videoEl.seekable && videoEl.seekable.length > 0) {
        videoEl.currentTime = f * videoEl.duration;
        state.pendingVideoFraction = null;
        updateVideoReadout(f, sweep);
      } else {
        videoEl.currentTime = f * videoEl.duration;
        updateVideoReadout(f, sweep);
      }
    }
  };

  videoEl.onloadedmetadata = flushPendingSeek;
  videoEl.oncanplay = flushPendingSeek;
  if (videoEl.readyState >= 1) {
    flushPendingSeek();
  }

  videoEl.ontimeupdate = () => {
    const dur = videoEl.duration || 1;
    const frac = Math.max(0, Math.min(1, videoEl.currentTime / dur));
    updateVideoReadout(frac, sweep);
  };
}

function seekVideoToFraction(frac) {
  const f = Math.max(0, Math.min(1, frac));
  updateVideoReadout(f, state.activeVideoSweep);
  if (videoEl.readyState >= 1 && Number.isFinite(videoEl.duration) && videoEl.duration > 0) {
    videoEl.currentTime = f * videoEl.duration;
    if (!videoEl.seekable || videoEl.seekable.length === 0) {
      state.pendingVideoFraction = f;
    } else {
      state.pendingVideoFraction = null;
    }
  } else {
    state.pendingVideoFraction = f;
  }
}

function syncVideoPlayUi() {
  if (!videoPlayBtn || !videoEl) return;
  const paused = videoEl.paused || videoEl.ended;
  videoPlayBtn.textContent = paused ? "▶ Play" : "⏸ Pause";
  videoPlayBtn.setAttribute("aria-pressed", String(!paused));
}

function toggleVideoPlay() {
  if (!videoEl) return;
  if (videoEl.paused || videoEl.ended) {
    videoEl.play().catch(() => {});
  } else {
    videoEl.pause();
  }
}

if (videoPlayBtn) {
  videoPlayBtn.addEventListener("click", toggleVideoPlay);
}
videoEl.addEventListener("click", toggleVideoPlay);
videoEl.addEventListener("play", syncVideoPlayUi);
videoEl.addEventListener("pause", syncVideoPlayUi);
videoEl.addEventListener("ended", syncVideoPlayUi);

let isScrubbingRaman = false;
function scrubRamanFromEvent(e) {
  const rect = ramanTrack.getBoundingClientRect();
  const frac = (e.clientX - rect.left) / Math.max(rect.width, 1);
  seekVideoToFraction(frac);
}
ramanTrack.addEventListener("pointerdown", (e) => {
  isScrubbingRaman = true;
  try { ramanTrack.setPointerCapture(e.pointerId); } catch (_) {}
  scrubRamanFromEvent(e);
});
ramanTrack.addEventListener("pointermove", (e) => {
  if (!isScrubbingRaman) return;
  scrubRamanFromEvent(e);
});
ramanTrack.addEventListener("pointerup", () => {
  isScrubbingRaman = false;
});
ramanTrack.addEventListener("pointercancel", () => {
  isScrubbingRaman = false;
});

// =============================================================================
// Three.js WebGL 3D Viewer (MeshoptDecoder, paused rAF when hidden)
// =============================================================================
function ensureThreeInit() {
  if (state.threeInit) return;
  state.threeInit = true;

  state.scene = new THREE.Scene();
  state.scene.background = new THREE.Color(BG_PRESETS[state.bgIndex].hex);

  const w = Math.max(viewerWrap.clientWidth, 400);
  const h = Math.max(viewerWrap.clientHeight, 400);
  state.camera = new THREE.PerspectiveCamera(42, w / h, 0.001, 2000);
  state.camera.position.set(2.4, 1.8, 2.6);

  state.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  state.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  state.renderer.setSize(w, h);
  state.renderer.outputColorSpace = THREE.SRGBColorSpace;
  state.renderer.toneMapping = THREE.NoToneMapping;
  viewerWrap.insertBefore(state.renderer.domElement, viewerWrap.firstChild);

  state.controls = new OrbitControls(state.camera, state.renderer.domElement);
  state.controls.enableDamping = true;
  state.controls.dampingFactor = 0.08;
  state.controls.autoRotateSpeed = 1.1;

  // No external lighting: all GLB surfaces, field streamlines, and labels render unlit/emissive as authored.
  state.gltfLoader = new GLTFLoader();
  state.gltfLoader.setMeshoptDecoder(MeshoptDecoder);

  pointSlider.addEventListener("input", () => {
    state.pointSizeScale = Number(pointSlider.value);
    pointSizeVal.textContent = state.pointSizeScale.toFixed(1);
    applyPointSize(state.currentRoot, state.pointSizeScale);
  });

  window.addEventListener("resize", handleResize);
}

function handleResize() {
  if (!state.threeInit || stage3d.style.display === "none") return;
  const w = Math.max(viewerWrap.clientWidth, 1);
  const h = Math.max(viewerWrap.clientHeight, 1);
  state.camera.aspect = w / h;
  state.camera.updateProjectionMatrix();
  state.renderer.setSize(w, h);
}

function startThreeLoop() {
  if (state.threeRunning) return;
  state.threeRunning = true;
  const tick = () => {
    if (!state.threeRunning) return;
    state.rafId = requestAnimationFrame(tick);
    state.controls.autoRotate = state.autoRotate;
    state.controls.update();
    state.renderer.render(state.scene, state.camera);
  };
  tick();
}

function stopThreeLoop() {
  state.threeRunning = false;
  if (state.rafId !== null) {
    cancelAnimationFrame(state.rafId);
    state.rafId = null;
  }
}

function disposeObject(obj) {
  if (!obj) return;
  obj.traverse((child) => {
    if (child.geometry) child.geometry.dispose();
    if (child.material) {
      const mats = Array.isArray(child.material) ? child.material : [child.material];
      for (const m of mats) {
        if (m.map) m.map.dispose();
        m.dispose();
      }
    }
  });
}

function setCameraPreset(preset) {
  if (!state.threeInit) return;
  const r = Math.max(state.currentRadius, 0.05);
  const c = state.currentCenter;
  const sz = state.currentSize;
  const effectivePreset = preset === "reset" ? "front" : preset;

  const vFovRad = THREE.MathUtils.degToRad(state.camera.fov);
  const aspect = Math.max(state.camera.aspect || 1.6, 0.5);
  const hFovRad = 2 * Math.atan(Math.tan(vFovRad / 2) * aspect);

  // Fit tightly so the neighboring cells (near-field) or full panel (3D metric) fill the viewer width
  const fitWidthDist = (Math.max(sz.x, 0.1) / 2) / Math.tan(hFovRad / 2);
  const frontDist = fitWidthDist * 1.02 + Math.max(sz.z, 0.1) * 0.5;
  const isoDist = Math.max(frontDist * 0.92, r * 2.0);

  if (effectivePreset === "top") {
    state.camera.position.set(c.x, c.y + isoDist, c.z + 0.001 * isoDist);
  } else if (effectivePreset === "front") {
    state.camera.position.set(c.x, c.y, c.z + frontDist);
  } else if (effectivePreset === "side") {
    state.camera.position.set(c.x + isoDist, c.y + 0.05 * r, c.z);
  } else {
    state.camera.position.set(c.x + isoDist * 0.72, c.y + isoDist * 0.56, c.z + isoDist * 0.78);
  }
  state.controls.target.copy(c);
  state.camera.near = Math.max(r * 0.002, 0.0001);
  state.camera.far = Math.max(r, frontDist) * 120;
  state.camera.updateProjectionMatrix();
  state.controls.update();
}

async function normalizeUnlitMaterials(root, parser) {
  const jsonMats = parser?.json?.materials || [];
  const tasks = [];

  root.traverse((obj) => {
    if (obj.isLine || obj.isLineSegments || obj.isLineLoop) {
      const srcMat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
      if (!srcMat) return;
      const gltfMatDef = jsonMats.find((m) => m.name && m.name === srcMat.name);
      const emissiveIdx = gltfMatDef?.emissiveTexture?.index;
      const baseIdx = gltfMatDef?.pbrMetallicRoughness?.baseColorTexture?.index;
      const isStreamline = (srcMat.name || "").includes("Streamline") || (obj.name || "").includes("Streamline");

      const loadTex = async () => {
        // GLTFLoader strips emissiveMap when creating LineBasicMaterial, leaving only black baseColorTexture.
        // Recover the authored emissiveTexture directly from gltf.parser so field lines show true OKHSL colors.
        let tex = null;
        if (emissiveIdx !== undefined && parser?.getDependency) {
          tex = await parser.getDependency("texture", emissiveIdx);
        } else if (srcMat.emissiveMap) {
          tex = srcMat.emissiveMap;
        } else if (srcMat.map) {
          tex = srcMat.map;
        } else if (baseIdx !== undefined && parser?.getDependency) {
          tex = await parser.getDependency("texture", baseIdx);
        }

        if (tex && obj.geometry?.attributes?.uv) {
          tex.colorSpace = THREE.SRGBColorSpace;
          tex.needsUpdate = true;
          obj.material = new THREE.ShaderMaterial({
            uniforms: {
              uMap: { value: tex },
              uOpacity: { value: srcMat.opacity !== undefined ? srcMat.opacity : 1.0 },
            },
            vertexShader: `
              varying vec2 vUv;
              void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
              }
            `,
            fragmentShader: `
              uniform sampler2D uMap;
              uniform float uOpacity;
              varying vec2 vUv;
              void main() {
                vec4 col = texture2D(uMap, vUv);
                float alpha = col.a * uOpacity;
                if (alpha < 0.01) discard;
                gl_FragColor = vec4(col.rgb, alpha);
                #include <colorspace_fragment>
              }
            `,
            transparent: true,
            depthWrite: false,
            depthTest: true,
            toneMapped: false,
          });
        } else {
          obj.material = new THREE.LineBasicMaterial({
            color: srcMat.color ? srcMat.color.clone() : new THREE.Color(0xffffff),
            vertexColors: Boolean(obj.geometry?.attributes?.color),
            transparent: true,
            opacity: srcMat.opacity !== undefined ? srcMat.opacity : 1.0,
            depthWrite: false,
            toneMapped: false,
          });
        }
        obj.renderOrder = isStreamline ? 5 : 4;
      };
      tasks.push(loadTex());
    } else if (obj.isMesh && obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        if (m.emissiveMap) {
          m.emissiveIntensity = 1.0;
          m.toneMapped = false;
        }
      }
    }
  });

  await Promise.all(tasks);
}

function applyPointSize(root, scale) {
  if (!root) return;
  root.traverse((obj) => {
    if (obj.isPoints && obj.material && "size" in obj.material) {
      if (!state.basePointSizes.has(obj.material)) {
        state.basePointSizes.set(obj.material, obj.material.size || 1.0);
      }
      obj.material.size = state.basePointSizes.get(obj.material) * scale;
      obj.material.needsUpdate = true;
    }
  });
}

function setLoading(visible, label = "Loading 3D model…", pct = 0) {
  loadingOverlay.classList.toggle("visible", visible);
  loadingLabel.textContent = label;
  const clamped = Math.max(0, Math.min(100, Math.round(pct)));
  progressFill.style.width = `${clamped}%`;
  loadingPct.textContent = `${clamped}%`;
}

async function loadGlbModel(activeVar, { preserveCamera = false } = {}) {
  hudTitle.textContent = activeVar.title;
  hudSub.textContent = (activeVar.meta || []).filter((m) => !/Meshopt|Saved|MB\)$/i.test(m)).slice(0, 4).join(" · ");
  pointControl.style.display = activeVar.mediaType === "glb-landscape" ? "flex" : "none";
  if (compressionNote) compressionNote.textContent = "";

  if (state.currentGlbUrl === activeVar.src && state.currentRoot) {
    setLoading(false);
    return;
  }

  const seq = ++state.loadSeq;
  const fname = activeVar.src.split("/").pop();
  setLoading(true, `Fetching ${fname} (${activeVar.sizeMb} MB)…`, 0);

  await MeshoptDecoder.ready;

  state.gltfLoader.load(
    activeVar.src,
    async (gltf) => {
      if (seq !== state.loadSeq) {
        disposeObject(gltf.scene);
        return;
      }
      if (state.currentRoot) {
        state.scene.remove(state.currentRoot);
        disposeObject(state.currentRoot);
      }
      const root = gltf.scene;
      await normalizeUnlitMaterials(root, gltf.parser);
      if (seq !== state.loadSeq) {
        disposeObject(root);
        return;
      }
      state.scene.add(root);
      state.currentRoot = root;
      state.currentGlbUrl = activeVar.src;

      const fullBox = new THREE.Box3().setFromObject(root);
      const sphere = new THREE.Sphere();
      fullBox.getBoundingSphere(sphere);
      state.currentMediaType = activeVar.mediaType;

      if (activeVar.mediaType === "glb-nearfield") {
        // Center pivot strictly on the central nanoparticle/unit cell center (not skewed by labels/tall box)
        const primaryBox = new THREE.Box3();
        const widthBox = new THREE.Box3();
        root.traverse((obj) => {
          if (!obj.isMesh && !obj.isLine && !obj.isLineSegments) return;
          const nm = obj.name || "";
          if (nm.includes("Surface_Mirror_And_Particle")) {
            primaryBox.expandByObject(obj);
            widthBox.expandByObject(obj);
          } else if (nm.includes("Surface_Neighbors")) {
            widthBox.expandByObject(obj);
          }
        });
        if (!primaryBox.isEmpty()) {
          const pCenter = new THREE.Vector3();
          const pSize = new THREE.Vector3();
          primaryBox.getCenter(pCenter);
          primaryBox.getSize(pSize);
          // Particle sits on mirror y=0..D -> center pivot at (x=0, y=D/2, z=0)
          state.currentCenter.set(pCenter.x, primaryBox.min.y + pSize.y * 0.5, pCenter.z);
        } else {
          fullBox.getCenter(state.currentCenter);
        }
        const fitTarget = !widthBox.isEmpty() ? widthBox : fullBox;
        fitTarget.getSize(state.currentSize);
        const wSphere = new THREE.Sphere();
        fitTarget.getBoundingSphere(wSphere);
        state.currentRadius = Math.max(wSphere.radius, 0.1);
      } else {
        // 3D Metric Landscapes: pivot at domain center, size from full panel width
        const domainBox = new THREE.Box3();
        root.traverse((obj) => {
          if ((obj.isPoints || obj.isLine || obj.isLineSegments) && (obj.name || "").includes("iso_points")) {
            domainBox.expandByObject(obj);
          }
        });
        if (!domainBox.isEmpty()) {
          domainBox.getCenter(state.currentCenter);
        } else {
          fullBox.getCenter(state.currentCenter);
        }
        fullBox.getSize(state.currentSize);
        state.currentRadius = Math.max(sphere.radius, 0.1);
      }

      if (activeVar.mediaType === "glb-landscape") {
        applyPointSize(root, state.pointSizeScale);
      }
      if (!preserveCamera) {
        setCameraPreset("front");
      }
      setLoading(false);
    },
    (xhr) => {
      if (seq !== state.loadSeq) return;
      const total = xhr.total || activeVar.sizeMb * 1024 * 1024;
      const pct = total ? (xhr.loaded / total) * 100 : 0;
      setLoading(true, `Streaming ${fname} (${(xhr.loaded / 1048576).toFixed(1)} / ${activeVar.sizeMb} MB)…`, pct);
    },
    (err) => {
      if (seq !== state.loadSeq) return;
      console.error("GLB load error:", err);
      setLoading(true, `Failed to load ${fname}.`, 0);
    },
  );
}

// =============================================================================
// Fullscreen & Keyboard Shortcuts
// =============================================================================
function toggleFullscreen() {
  if (!document.fullscreenElement) viewportCard.requestFullscreen?.();
  else document.exitFullscreen?.();
}

window.addEventListener("keydown", (e) => {
  if (state.viewMode !== "stage") return;
  const tag = document.activeElement?.tagName;
  if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;

  const entry = getEntry();
  const activeVar = getVar(entry);
  if (!entry || !activeVar) return;

  if (e.key === "ArrowRight" && entry.variations.length > 1) {
    e.preventDefault();
    const idx = entry.variations.findIndex((v) => v.id === activeVar.id);
    const next = entry.variations[(idx + 1) % entry.variations.length];
    selectVariation(next.id, { preserveCamera: activeVar.mediaType === "glb-landscape" && next.mediaType === "glb-landscape" });
  } else if (e.key === "ArrowLeft" && entry.variations.length > 1) {
    e.preventDefault();
    const idx = entry.variations.findIndex((v) => v.id === activeVar.id);
    const prev = entry.variations[(idx - 1 + entry.variations.length) % entry.variations.length];
    selectVariation(prev.id, { preserveCamera: activeVar.mediaType === "glb-landscape" && prev.mediaType === "glb-landscape" });
  } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    const all = state.catalog.studio;
    const idx = all.findIndex((x) => x.id === entry.id);
    const nextIdx = e.key === "ArrowDown" ? (idx + 1) % all.length : (idx - 1 + all.length) % all.length;
    selectEntry(all[nextIdx].id);
  } else if (e.key.toLowerCase() === "c" && entry.comparable) {
    toggleCompareMode();
  } else if (e.key.toLowerCase() === "f") {
    toggleFullscreen();
  } else if (e.key === " ") {
    if (activeVar.mediaType === "video") {
      e.preventDefault();
      if (videoEl.paused) videoEl.play();
      else videoEl.pause();
    } else if (activeVar.mediaType === "glb-nearfield" || activeVar.mediaType === "glb-landscape") {
      e.preventDefault();
      state.autoRotate = !state.autoRotate;
      renderToolbar(entry, activeVar);
    }
  }
});

searchInput.addEventListener("input", () => {
  state.searchQuery = searchInput.value;
  renderNav();
});

studioDirSearch?.addEventListener("input", () => {
  state.dirSearchQuery = studioDirSearch.value;
  renderDirectory();
});

studioBackBtn?.addEventListener("click", () => {
  showDirectory({ updateUrl: true });
});

document.querySelectorAll('.nav-links a[href="studio.html"]').forEach((a) => {
  a.addEventListener("click", (e) => {
    if (window.location.pathname.endsWith("studio.html")) {
      e.preventDefault();
      showDirectory({ updateUrl: true });
    }
  });
});

window.addEventListener("hashchange", () => {
  const h = parseHash();
  if (h.entry) {
    selectEntry(h.entry, h.varId, h.shift);
  } else {
    showDirectory({ updateUrl: false });
  }
});

// =============================================================================
// Initialize
// =============================================================================
async function init() {
  const resp = await fetch("data/catalog.json");
  state.catalog = await resp.json();
  if (state.catalog.paper?.links?.showcaseGithub) {
    state.repoBase = state.catalog.paper.links.showcaseGithub;
  }

  const h = parseHash();
  const hasEntryHash = Boolean(h.entry && state.catalog.studio.find((e) => e.id === h.entry));
  if (hasEntryHash) {
    const entryObj = getEntry(h.entry);
    const initialVar = (h.varId && entryObj.variations.find((v) => v.id === h.varId))
      ? h.varId
      : entryObj.variations[0].id;
    state.activeEntryId = h.entry;
    state.activeVarId = initialVar;
    state.pendingShiftSeek = h.shift;
    showStage();
    renderNav();
    renderActiveStage({ preserveCamera: false });
  } else {
    renderNav();
    showDirectory({ updateUrl: false });
  }

  window.addEventListener("ree-theme-change", () => {
    if (state.viewMode !== "stage") return;
    const entry = getEntry();
    const activeVar = getVar(entry);
    if (entry && activeVar && activeVar.mediaType === "image") {
      apply2dView(entry, activeVar);
      preloadAdjacentImages(entry, activeVar);
    }
  });
}

init().catch((err) => {
  console.error(err);
  entryTitle.textContent = "Failed to initialize Visual Studio";
  capBody.textContent = String(err);
});
