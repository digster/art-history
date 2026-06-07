// ============================================================================
// views/timeline.js — the Timeline view: movements laid out chronologically
// down a vertical axis, each as a "filmstrip" of its works. Respects the active
// filters (only movements with matching works appear). Clicking a movement
// heading opens the period detail; clicking a work opens the painting.
// ============================================================================

import { DATA, esc } from "../data.js";
import { openMovement, openPainting } from "../detail.js";

export function renderTimeline(container, paintings) {
  if (!paintings.length) {
    container.innerHTML = `<div class="state"><h2>Nothing on the timeline</h2><p>Try clearing a filter to see more of art history.</p></div>`;
    return;
  }

  // Group the (already filtered) paintings by movement.
  const groups = new Map();
  for (const p of paintings) {
    if (!groups.has(p.movement)) groups.set(p.movement, []);
    groups.get(p.movement).push(p);
  }

  // Order movements by their historical start year (from movements.csv).
  const ordered = [...groups.keys()].sort((a, b) => {
    const ma = DATA.byMovement.get(a);
    const mb = DATA.byMovement.get(b);
    return (ma ? ma.startYear : 0) - (mb ? mb.startYear : 0);
  });

  const sections = ordered.map((name) => {
    const m = DATA.byMovement.get(name);
    const works = groups.get(name).slice().sort((x, y) => x.yearSort - y.yearSort);
    const years = m ? formatRange(m.startYear, m.endYear) : "";
    const region = m && m.region ? ` · ${esc(m.region)}` : "";
    const desc = m && m.description ? `<p class="era__desc">${esc(m.description)}</p>` : "";

    return `<section class="era">
      <div class="era__head" data-open-movement="${esc(name)}">
        <div class="era__years">${esc(years)}${region}</div>
        <h2 class="era__name">${esc(name)}</h2>
      </div>
      ${desc}
      <div class="era__strip">${works.map(stripItem).join("")}</div>
    </section>`;
  });

  container.innerHTML = `<div class="timeline">${sections.join("")}</div>`;

  // Wire interactions (delegation would also work; explicit is clearer here).
  container.querySelectorAll("[data-open-movement]").forEach((el) =>
    el.addEventListener("click", () => openMovement(el.dataset.openMovement))
  );
  container.querySelectorAll("[data-open-painting]").forEach((el) =>
    el.addEventListener("click", () => openPainting(el.dataset.openPainting))
  );
}

function stripItem(p) {
  if (p.hasImage) {
    return `<div class="strip-item" data-open-painting="${esc(p.painting_id)}">
      <img loading="lazy" src="${esc(p.thumbUrl)}" alt="${esc(p.title)}" />
      <div class="strip-cap">${esc(p.title)}<br><span style="color:var(--ink-faint)">${esc(p.year || "")}</span></div>
    </div>`;
  }
  return `<div class="strip-item strip-item--noimg" data-open-painting="${esc(p.painting_id)}">
    <div class="strip-noimg">${esc(p.title)}</div>
    <div class="strip-cap">${esc(p.year || "")}</div>
  </div>`;
}

function formatRange(s, e) {
  const fmt = (y) => (y < 0 ? `${-y} BCE` : `${y}`);
  if (s == null || Number.isNaN(s)) return "";
  return `${fmt(s)} – ${fmt(e)}`;
}
