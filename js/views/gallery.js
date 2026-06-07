// ============================================================================
// views/gallery.js — the Paintings view: a CSS-columns masonry of works that
// preserves each painting's natural aspect ratio.
// ============================================================================

import { esc } from "../data.js";
import { openPainting } from "../detail.js";

export function renderGallery(container, paintings) {
  if (!paintings.length) {
    container.innerHTML = `<div class="state"><h2>No paintings match</h2><p>Try clearing a filter or searching for something else.</p></div>`;
    return;
  }

  container.innerHTML = `<div class="masonry">${paintings.map(cardHtml).join("")}</div>`;

  container.querySelectorAll(".card").forEach((el) => {
    el.addEventListener("click", () => openPainting(el.dataset.pid));
    // Defensive: if a thumbnail ever fails to load, degrade to a placeholder.
    const img = el.querySelector("img");
    if (img) {
      img.addEventListener("error", () => {
        el.classList.add("card--noimg");
        el.innerHTML = placeholderInner(el.dataset.title, el.dataset.meta);
      });
    }
  });
}

function cardHtml(p) {
  const meta = `${p.artistName}${p.year ? ` · ${p.year}` : ""}`;
  if (p.hasImage) {
    return `<figure class="card" data-pid="${esc(p.painting_id)}" data-title="${esc(p.title)}" data-meta="${esc(meta)}">
      <img loading="lazy" src="${esc(p.thumbUrl)}" alt="${esc(p.title)} — ${esc(p.artistName)}" />
      <figcaption class="card__cap">
        <div class="card__title">${esc(p.title)}</div>
        <div class="card__meta">${esc(meta)}</div>
      </figcaption>
    </figure>`;
  }
  return `<figure class="card card--noimg" data-pid="${esc(p.painting_id)}">${placeholderInner(p.title, meta)}</figure>`;
}

function placeholderInner(title, meta) {
  return `<div class="card__placeholder">
    <span class="ph-title">${esc(title)}</span>
    <span class="ph-artist">${esc(meta)}</span>
    <span class="ph-tag">No image</span>
  </div>`;
}
