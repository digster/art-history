// ============================================================================
// detail.js — the shared detail modal. It can render a painting, an artist, or
// a movement, and the three cross-link to one another (painting → its artist →
// its movement) by navigating within the same modal.
// ============================================================================

import { DATA, esc } from "./data.js";

let modal, content;

/** Wire up the modal once on startup (close handlers + cross-link delegation). */
export function initDetail() {
  modal = document.getElementById("modal");
  content = document.getElementById("modal-content");

  // Close on backdrop / close-button click, and on Escape.
  modal.addEventListener("click", (e) => {
    if (e.target.hasAttribute("data-close")) close();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !modal.hidden) close();
  });

  // Delegate in-modal navigation links.
  content.addEventListener("click", (e) => {
    const pa = e.target.closest("[data-open-painting]");
    if (pa) return openPainting(pa.getAttribute("data-open-painting"));
    const ar = e.target.closest("[data-open-artist]");
    if (ar) return openArtist(ar.getAttribute("data-open-artist"));
    const mv = e.target.closest("[data-open-movement]");
    if (mv) return openMovement(mv.getAttribute("data-open-movement"));
  });
}

function show(html) {
  content.innerHTML = html;
  content.scrollTop = 0;
  modal.hidden = false;
  document.body.style.overflow = "hidden"; // lock background scroll
}

export function close() {
  modal.hidden = true;
  content.innerHTML = "";
  document.body.style.overflow = "";
}

// --- Painting --------------------------------------------------------------

export function openPainting(id) {
  const p = DATA.paintings.find((x) => x.painting_id === id);
  if (!p) return;

  const facts = [
    p.artist && ["Artist", `<a data-open-artist="${esc(p.artist_id)}">${esc(p.artistName)}</a>`],
    p.year && ["Year", esc(p.year)],
    p.movement && ["Movement", `<a data-open-movement="${esc(p.movement)}">${esc(p.movement)}</a>`],
    p.medium && ["Medium", esc(p.medium)],
    p.dimensions && ["Dimensions", esc(p.dimensions)],
    p.location && ["Location", esc(p.location)],
  ]
    .filter(Boolean)
    .map(([k, v]) => `<li><span class="k">${k}</span><span class="v">${v}</span></li>`)
    .join("");

  const tags = p.tagsList.length
    ? `<div class="detail__tags">${p.tagsList.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>`
    : "";

  const media = p.hasImage
    ? `<div class="detail__media">
         <div class="spinner" data-spin></div>
         <img alt="${esc(p.title)} by ${esc(p.artistName)}"
              src="${esc(p.fullUrl)}" data-fallback="${esc(p.thumbUrl)}" />
       </div>`
    : `<div class="detail__media">
         <div class="card__placeholder" style="width:100%">
           <span class="ph-tag">No image</span>
           <span class="ph-artist">No image source is available for this work</span>
         </div>
       </div>`;

  const links = [
    p.wikipedia_url && `<a href="${esc(p.wikipedia_url)}" target="_blank" rel="noopener">Wikipedia ↗</a>`,
    p.hasImage && `<a href="${esc(p.fullUrl)}" target="_blank" rel="noopener">View full image ↗</a>`,
    p.commonsPageUrl && `<a href="${esc(p.commonsPageUrl)}" target="_blank" rel="noopener">Source &amp; license ↗</a>`,
    p.imageSourceUrl && `<a href="${esc(p.imageSourceUrl)}" target="_blank" rel="noopener">Image source ↗</a>`,
  ].filter(Boolean).join("");

  const rightsNote = p.hasExternalImage
    ? `<p class="detail__copyright">This reproduction is loaded from the linked external source and may remain under copyright.</p>`
    : !p.hasImage
      ? `<p class="detail__copyright">No image source is currently available. Follow the Wikipedia link to learn more.</p>`
      : "";

  show(`
    <div class="detail">
      ${media}
      <div class="detail__body">
        <div class="detail__kicker">${esc(p.movement || "")}</div>
        <h2 class="detail__title" id="modal-title">${esc(p.title)}</h2>
        <div class="detail__byline">
          ${p.artist ? `<a data-open-artist="${esc(p.artist_id)}">${esc(p.artistName)}</a>` : esc(p.artistName)}
          ${p.year ? ` · ${esc(p.year)}` : ""}
        </div>
        ${p.description ? `<p class="detail__desc">${esc(p.description)}</p>` : ""}
        <ul class="detail__facts">${facts}</ul>
        ${tags}
        <div class="detail__links">${links}</div>
        ${rightsNote}
      </div>
    </div>
  `);

  wireImageFallback();
}

// Swap to the local thumbnail (and hide the spinner) if the full image fails,
// and hide the spinner once it loads.
function wireImageFallback() {
  const img = content.querySelector(".detail__media img");
  const spin = content.querySelector("[data-spin]");
  if (!img) return;
  const done = () => spin && spin.remove();
  img.addEventListener("load", done);
  img.addEventListener("error", () => {
    const fb = img.getAttribute("data-fallback");
    if (fb && img.src.indexOf(fb) === -1) img.src = fb;
    else done();
  });
  if (img.complete) done();
}

// --- Artist ----------------------------------------------------------------

export function openArtist(id) {
  const a = DATA.byArtist.get(id);
  if (!a) return;

  const chips = a.movementsList
    .map((m) =>
      DATA.byMovement.has(m)
        ? `<span class="chip" data-open-movement="${esc(m)}">${esc(m)}</span>`
        : `<span class="chip">${esc(m)}</span>`
    )
    .join("");

  const works = a.paintings.length
    ? `<h3 class="bio__subhead">Works in the collection (${a.paintings.length})</h3>
       <div class="bio__works">${a.paintings.map(workCard).join("")}</div>`
    : "";

  const meta = [a.lifespan, a.nationality].filter(Boolean).join(" · ");

  show(`
    <div class="bio">
      <div class="bio__kicker">Artist</div>
      <h2 class="bio__name" id="modal-title">${esc(a.name)}</h2>
      <div class="bio__meta">${esc(meta)}</div>
      ${chips ? `<div class="chips">${chips}</div>` : ""}
      ${a.bio ? `<p class="bio__text">${esc(a.bio)}</p>` : ""}
      ${a.wikipedia_url ? `<div class="detail__links"><a href="${esc(a.wikipedia_url)}" target="_blank" rel="noopener">Wikipedia ↗</a></div>` : ""}
      ${works}
    </div>
  `);
}

// --- Movement / period -----------------------------------------------------

export function openMovement(name) {
  const m = DATA.byMovement.get(name);
  if (!m) return;

  const years = formatRange(m.startYear, m.endYear);
  const chars = m.characteristics.length
    ? `<div class="chips">${m.characteristics.map((c) => `<span class="chip" style="cursor:default">${esc(c)}</span>`).join("")}</div>`
    : "";

  const works = m.paintings.length
    ? `<h3 class="bio__subhead">Works from this movement (${m.paintings.length})</h3>
       <div class="bio__works">${m.paintings.slice().sort((x, y) => x.yearSort - y.yearSort).map(workCard).join("")}</div>`
    : "";

  show(`
    <div class="bio">
      <div class="bio__kicker">Movement · ${esc(years)}${m.region ? " · " + esc(m.region) : ""}</div>
      <h2 class="bio__name" id="modal-title">${esc(m.name)}</h2>
      ${m.description ? `<p class="bio__text">${esc(m.description)}</p>` : ""}
      ${chars}
      ${works}
    </div>
  `);
}

// --- shared bits -----------------------------------------------------------

function workCard(p) {
  if (p.hasImage) {
    return `<div class="bio__work" data-open-painting="${esc(p.painting_id)}">
      <img loading="lazy" src="${esc(p.thumbUrl)}" alt="${esc(p.title)}" />
      <div class="wtitle">${esc(p.title)}</div>
    </div>`;
  }
  return `<div class="bio__work bio__work--noimg" data-open-painting="${esc(p.painting_id)}">
    <div class="wnoimg">${esc(p.title)}</div>
    <div class="wtitle">${esc(p.title)}</div>
  </div>`;
}

function formatRange(s, e) {
  const fmt = (y) => (y < 0 ? `${-y} BCE` : `${y}`);
  if (Number.isNaN(s)) return "";
  return `${fmt(s)} – ${fmt(e)}`;
}
