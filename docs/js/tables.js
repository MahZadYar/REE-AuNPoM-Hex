/**
 * Interactive Single-Focus Data Tables Explorer for REE-AuNPoM-Hex (tables.html).
 * Reads docs/data/tables.json parsed directly from manuscript .tex and CSV sources.
 * Features:
 *   - Table picker pills (8 canonical tables)
 *   - Live search + Basin/Metric dropdown filters for 165 Verified Optima
 *   - Click-to-sort columns (numeric & text)
 *   - Subtle OKHSL regret tinting (#1 / near-tie <= 5% teal vs severe <= -50% gold)
 *   - Clickable basin pills linking directly to Visual Studio 3D near-fields
 *   - Phase 1: zero download buttons.
 */

const state = {
  tables: [],
  activeTableId: "manuscript-metrics-summary",
  search: "",
  basinFilter: "All",
  metricFilter: "All",
  sortState: {}, // key: `${tableId}:${panelIdx}` -> { col: number, dir: 1 | -1 }
};

const selectorBar = document.getElementById("table-selector-bar");
const stage = document.getElementById("table-stage");

function renderMath(el) {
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
        console.warn("KaTeX warning:", e);
      }
    }
  };
  if (typeof window.renderMathInElement === "function") run();
  else {
    window.addEventListener("load", run, { once: true });
    setTimeout(run, 350);
  }
}

function getActiveTable() {
  return state.tables.find((t) => t.id === state.activeTableId) || state.tables[0];
}

function renderSelectorBar() {
  selectorBar.innerHTML = "";
  for (const t of state.tables) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pill${t.id === state.activeTableId ? " active" : ""}`;
    btn.textContent = t.shortTitle;
    btn.addEventListener("click", () => {
      state.activeTableId = t.id;
      state.search = "";
      state.basinFilter = "All";
      state.metricFilter = "All";
      window.history.replaceState({}, "", `#table=${t.id}`);
      renderSelectorBar();
      renderTableStage();
    });
    selectorBar.appendChild(btn);
  }
}

function cellHighlightClass(tableId, cell, colIdx) {
  if (colIdx === 0) return "";
  // Highlight only in regret/optima tables to stay tasteful and readable
  if (!["basin-optima-summary", "global-cross-metric-regret", "intra-basin-regret"].includes(tableId)) {
    return "";
  }
  if (cell.isWinner) return "cell-winner";
  if (cell.regretPct !== null && cell.regretPct !== undefined) {
    if (cell.regretPct === 0) return "cell-winner";
    if (cell.regretPct >= -5 && cell.regretPct < 0) return "cell-near-tie";
    if (cell.regretPct <= -50) return "cell-severe-loss";
  }
  return "";
}

function formatCellInner(cell, colIdx, tableId) {
  // Render clickable basin pills linking directly to Visual Studio 3D near-field
  if (cell.basinSlug && (colIdx === 0 || tableId === "proxy-overall-regret" && colIdx === 1)) {
    const cleanText = cell.text.trim();
    if (/^[012]\|[0-5][−\-+]?$/.test(cleanText)) {
      return `<a class="basin-link-pill" href="studio.html#entry=series-nearfield-3d&var=nearfield-3d-${cell.basinSlug}" title="Inspect Basin ${cleanText} in 3D Visual Studio">${cleanText}</a>`;
    }
  }
  return cell.html || cell.text;
}

let lastTrackedTableId = "";

function trackTableView(table) {
  if (!table || table.id === lastTrackedTableId) return;
  lastTrackedTableId = table.id;
  if (typeof window.gtag === "function") {
    window.gtag("event", "table_view", {
      table_id: table.id,
      table_title: table.shortTitle || table.title,
    });
  }
}

function renderTableStage() {
  const table = getActiveTable();
  if (!table) return;
  trackTableView(table);

  stage.innerHTML = "";

  // Header & Caption
  const headBlock = document.createElement("div");
  headBlock.className = "table-head-block";
  headBlock.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.5rem;">
      <span class="badge badge-b">${table.tag}</span>
    </div>
    <h2>${table.titleHtml || table.title}</h2>
    <p>${table.captionHtml || table.caption}</p>
  `;
  stage.appendChild(headBlock);

  // Controls Row (search + optional basin/metric filters for 165 optima)
  const ctrlRow = document.createElement("div");
  ctrlRow.className = "table-controls-row";

  const searchInput = document.createElement("input");
  searchInput.type = "search";
  searchInput.className = "search-input";
  searchInput.placeholder = "Filter rows…";
  searchInput.value = state.search;
  searchInput.addEventListener("input", () => {
    state.search = searchInput.value;
    renderPanelsOnly(table, panelsWrap);
  });
  ctrlRow.appendChild(searchInput);

  if (table.filters?.basins) {
    const bSel = document.createElement("select");
    bSel.className = "tb-select";
    bSel.setAttribute("aria-label", "Filter by basin");
    bSel.innerHTML = `<option value="All">All Basins (11)</option>` +
      table.filters.basins.map((b) => `<option value="${b}"${state.basinFilter === b ? " selected" : ""}>Basin ${b}</option>`).join("");
    bSel.addEventListener("change", () => {
      state.basinFilter = bSel.value;
      renderPanelsOnly(table, panelsWrap);
    });
    ctrlRow.appendChild(bSel);
  }

  if (table.filters?.metrics) {
    const mSel = document.createElement("select");
    mSel.className = "tb-select";
    mSel.setAttribute("aria-label", "Filter by optimized metric");
    mSel.innerHTML = `<option value="All">All Metrics (15)</option>` +
      table.filters.metrics.map((m) => `<option value="${m}"${state.metricFilter === m ? " selected" : ""}>${m}</option>`).join("");
    mSel.addEventListener("change", () => {
      state.metricFilter = mSel.value;
      renderPanelsOnly(table, panelsWrap);
    });
    ctrlRow.appendChild(mSel);
  }

  const rowCountEl = document.createElement("span");
  rowCountEl.className = "tb-status";
  rowCountEl.id = "table-row-count";
  ctrlRow.appendChild(rowCountEl);

  stage.appendChild(ctrlRow);

  const panelsWrap = document.createElement("div");
  panelsWrap.style.display = "flex";
  panelsWrap.style.flexDirection = "column";
  panelsWrap.style.gap = "0.9rem";
  stage.appendChild(panelsWrap);

  renderPanelsOnly(table, panelsWrap);
  renderMath(headBlock);
}

function renderPanelsOnly(table, panelsWrap) {
  panelsWrap.innerHTML = "";
  const q = state.search.trim().toLowerCase();
  let totalShown = 0;

  table.panels.forEach((panel, pIdx) => {
    if (panel.title) {
      const pt = document.createElement("h3");
      pt.className = "table-panel-title";
      pt.innerHTML = panel.titleHtml || panel.title;
      panelsWrap.appendChild(pt);
    }

    // Filter rows
    let rows = panel.rows.filter((r) => {
      if (q && !r.some((c) => `${c.text}`.toLowerCase().includes(q))) return false;
      if (state.basinFilter !== "All" && r[0]?.text !== state.basinFilter) return false;
      if (state.metricFilter !== "All" && r[1]?.filterMetric !== state.metricFilter) return false;
      return true;
    });

    // Sort rows if active
    const skey = `${table.id}:${pIdx}`;
    const s = state.sortState[skey];
    if (s) {
      rows = [...rows].sort((ra, rb) => {
        const ca = ra[s.col] || {};
        const cb = rb[s.col] || {};
        if (ca.sortNum !== null && ca.sortNum !== undefined && cb.sortNum !== null && cb.sortNum !== undefined) {
          return (ca.sortNum - cb.sortNum) * s.dir;
        }
        return String(ca.text || "").localeCompare(String(cb.text || "")) * s.dir;
      });
    }

    totalShown += rows.length;

    const scroll = document.createElement("div");
    scroll.className = "data-table-scroll";

    const tbl = document.createElement("table");
    tbl.className = "booktabs";

    // thead
    const thead = document.createElement("thead");
    const hasMultiHdr = panel.headerRows && panel.headerRows.length > 1;
    if (hasMultiHdr) {
      panel.headerRows.slice(0, -1).forEach((hrow) => {
        const tr = document.createElement("tr");
        tr.className = "subhdr-row";
        for (const hc of hrow) {
          const th = document.createElement("th");
          if (hc.colspan > 1) th.colSpan = hc.colspan;
          th.innerHTML = hc.html || hc.text;
          tr.appendChild(th);
        }
        thead.appendChild(tr);
      });
    }

    const colTr = document.createElement("tr");
    panel.columns.forEach((col, ci) => {
      const th = document.createElement("th");
      const indicator = s && s.col === ci ? (s.dir === 1 ? "▲" : "▼") : "↕";
      th.innerHTML = `${col.html || col.text}<span class="sort-ind">${indicator}</span>`;
      th.title = "Click to sort";
      th.addEventListener("click", () => {
        const cur = state.sortState[skey];
        if (cur && cur.col === ci) cur.dir *= -1;
        else state.sortState[skey] = { col: ci, dir: 1 };
        renderPanelsOnly(table, panelsWrap);
      });
      colTr.appendChild(th);
    });
    thead.appendChild(colTr);
    tbl.appendChild(thead);

    // tbody
    const tbody = document.createElement("tbody");
    if (!rows.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = Math.max(panel.columns.length, 1);
      td.style.textAlign = "center";
      td.style.color = "var(--text-muted)";
      td.textContent = "No matching rows.";
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      for (const r of rows) {
        const tr = document.createElement("tr");
        r.forEach((cell, ci) => {
          const td = document.createElement("td");
          const hl = cellHighlightClass(table.id, cell, ci);
          if (hl) td.className = hl;
          td.innerHTML = formatCellInner(cell, ci, table.id);
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      }
    }
    tbl.appendChild(tbody);
    scroll.appendChild(tbl);
    panelsWrap.appendChild(scroll);
  });

  const countEl = document.getElementById("table-row-count");
  if (countEl) countEl.textContent = `${totalShown} row${totalShown === 1 ? "" : "s"} shown`;

  renderMath(panelsWrap);
}

async function init() {
  const resp = await fetch("data/tables.json");
  const data = await resp.json();
  state.tables = data.tables || [];

  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const qTbl = hash.get("table");
  if (qTbl && state.tables.some((t) => t.id === qTbl)) {
    state.activeTableId = qTbl;
  }

  renderSelectorBar();
  renderTableStage();
}

init().catch((err) => {
  console.error(err);
  stage.innerHTML = `<p style="color: var(--color-d40);">Error loading tables.json: ${err}</p>`;
});
