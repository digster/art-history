// ============================================================================
// app.js — bootstrap & orchestration. Loads the data, builds the data-derived
// filter UI, switches between the three views, and keeps everything in sync
// with one small piece of filter state.
// ============================================================================

import { loadData } from "./data.js";
import { emptyState, isActive, deriveFacets, filterPaintings, filterArtists } from "./filters.js";
import { initDetail } from "./detail.js";
import { renderGallery } from "./views/gallery.js";
import { renderArtists } from "./views/artists.js";
import { renderTimeline } from "./views/timeline.js";

// Which facets are meaningful in which view.
const FACET_DEFS = [
  { key: "movement", label: "Movement", views: ["gallery", "artists", "timeline"] },
  { key: "century", label: "Era", views: ["gallery", "timeline"] },
  { key: "nationality", label: "Nationality", views: ["gallery", "artists", "timeline"] },
  { key: "medium", label: "Medium", views: ["gallery", "timeline"] },
];

const el = {
  view: document.getElementById("view"),
  facets: document.getElementById("facets"),
  search: document.getElementById("search"),
  sort: document.getElementById("sort"),
  clear: document.getElementById("clear-filters"),
  resultline: document.getElementById("resultline"),
  tabs: [...document.querySelectorAll(".view-tab")],
};

const state = emptyState();
let currentView = "gallery";
let facetData = null;

// --------------------------------------------------------------------------

async function start() {
  initDetail();
  try {
    await loadData();
  } catch (err) {
    showLoadError(err);
    return;
  }
  facetData = deriveFacets();
  buildFacets();
  wireEvents();
  render();
}

// --- filter UI (built from the data) --------------------------------------

function buildFacets() {
  el.facets.innerHTML = FACET_DEFS.map((def) => {
    const opts = facetData[def.key]
      .map(
        (o) => `<label class="facet__opt">
          <input type="checkbox" value="${escapeAttr(o.value)}" data-facet="${def.key}" />
          <span>${escapeHtml(o.value)}</span><span class="n">${o.count}</span>
        </label>`
      )
      .join("");
    return `<div class="facet" data-facet-key="${def.key}">
      <button class="facet__btn" type="button">
        <span>${def.label}</span>
        <span class="facet__count" hidden>0</span>
        <span class="facet__caret">▾</span>
      </button>
      <div class="facet__panel" hidden>${opts}</div>
    </div>`;
  }).join("");

  // Toggle a panel open/closed; clicking elsewhere closes all panels.
  el.facets.querySelectorAll(".facet").forEach((facet) => {
    const btn = facet.querySelector(".facet__btn");
    const panel = facet.querySelector(".facet__panel");
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = !panel.hidden;
      closeAllPanels();
      panel.hidden = open;
    });
    panel.addEventListener("click", (e) => e.stopPropagation());
  });

  el.facets.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
    cb.addEventListener("change", () => {
      const set = state[cb.dataset.facet];
      cb.checked ? set.add(cb.value) : set.delete(cb.value);
      render();
    });
  });

  document.addEventListener("click", closeAllPanels);
}

function closeAllPanels() {
  el.facets.querySelectorAll(".facet__panel").forEach((p) => (p.hidden = true));
}

// Show only the facets relevant to the active view.
function syncFacetVisibility() {
  FACET_DEFS.forEach((def) => {
    const node = el.facets.querySelector(`[data-facet-key="${def.key}"]`);
    if (node) node.hidden = !def.views.includes(currentView);
  });
}

// --- events ----------------------------------------------------------------

function wireEvents() {
  let t;
  el.search.addEventListener("input", () => {
    clearTimeout(t);
    t = setTimeout(() => {
      state.q = el.search.value;
      render();
    }, 160);
  });

  el.sort.addEventListener("change", () => {
    state.sort = el.sort.value;
    render();
  });

  el.clear.addEventListener("click", resetFilters);

  el.tabs.forEach((tab) =>
    tab.addEventListener("click", () => switchView(tab.dataset.view, tab))
  );
}

function switchView(view, tab) {
  if (view === currentView) return;
  currentView = view;
  el.tabs.forEach((t) => t.classList.toggle("is-active", t === tab));
  render();
}

function resetFilters() {
  state.q = "";
  ["movement", "century", "nationality", "medium"].forEach((k) => state[k].clear());
  el.search.value = "";
  el.facets.querySelectorAll('input[type="checkbox"]').forEach((cb) => (cb.checked = false));
  render();
}

// --- render ----------------------------------------------------------------

function render() {
  syncFacetVisibility();

  let count;
  if (currentView === "artists") {
    const items = filterArtists(state);
    count = `${items.length} artist${items.length === 1 ? "" : "s"}`;
    renderArtists(el.view, items);
  } else {
    const items = filterPaintings(state);
    count = `${items.length} painting${items.length === 1 ? "" : "s"}`;
    currentView === "timeline" ? renderTimeline(el.view, items) : renderGallery(el.view, items);
  }

  el.resultline.textContent = count;
  el.clear.hidden = !isActive(state);
  updateFacetBadges();
}

function updateFacetBadges() {
  FACET_DEFS.forEach((def) => {
    const node = el.facets.querySelector(`[data-facet-key="${def.key}"]`);
    if (!node) return;
    const n = state[def.key].size;
    const badge = node.querySelector(".facet__count");
    const btn = node.querySelector(".facet__btn");
    badge.hidden = n === 0;
    badge.textContent = n;
    btn.classList.toggle("has-active", n > 0);
  });
}

// --- error state -----------------------------------------------------------

function showLoadError(err) {
  el.view.innerHTML = `
    <div class="state">
      <h2>Couldn't load the collection</h2>
      <p>${escapeHtml(String(err.message || err))}</p>
      <p>This page reads its data with <code>fetch()</code>, which browsers block
         over the <code>file://</code> protocol. Serve the folder over HTTP:</p>
      <p><code>uv run python -m http.server 8000</code> &nbsp;then open&nbsp; <code>http://localhost:8000</code></p>
    </div>`;
}

// --- tiny escapers (kept local so views stay independent) ------------------
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );
}
function escapeAttr(s) {
  return escapeHtml(s);
}

start();
