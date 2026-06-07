// ============================================================================
// views/artists.js — the Artists view: a grid of artist cards. Each card uses
// the artist's portrait if we have one, else a representative work, else
// monogram initials. Clicking opens the artist's profile.
// ============================================================================

import { esc } from "../data.js";
import { openArtist } from "../detail.js";

export function renderArtists(container, artists) {
  if (!artists.length) {
    container.innerHTML = `<div class="state"><h2>No artists match</h2><p>Try clearing a filter or searching for another name.</p></div>`;
    return;
  }

  container.innerHTML = `<div class="artist-grid">${artists.map(cardHtml).join("")}</div>`;

  container.querySelectorAll(".artist-card").forEach((el) => {
    el.addEventListener("click", () => openArtist(el.dataset.aid));
    const img = el.querySelector("img");
    if (img) {
      img.addEventListener("error", () => {
        // portrait failed → fall back to representative work, then to initials
        const fb = img.dataset.fallback;
        if (fb && img.src.indexOf(fb) === -1) {
          img.src = fb;
        } else {
          img.replaceWith(makeInitials(el.dataset.name));
        }
      });
    }
  });
}

function cardHtml(a) {
  const primarySrc = a.portraitUrl || (a.featured ? a.featured.thumbUrl : "");
  const fallback = a.featured && a.portraitUrl ? a.featured.thumbUrl : "";
  const imgOrMono = primarySrc
    ? `<img class="artist-card__img" loading="lazy" src="${esc(primarySrc)}" data-fallback="${esc(fallback)}" alt="${esc(a.name)}" />`
    : `<div class="artist-card__noimg">${esc(initials(a.name))}</div>`;

  const meta = [a.lifespan, a.nationality].filter(Boolean).join(" · ");
  const n = a.paintings.length;
  const count = n ? `${n} work${n > 1 ? "s" : ""}` : "no works yet";
  const movement = a.movementsList[0] || "";

  return `<article class="artist-card" data-aid="${esc(a.artist_id)}" data-name="${esc(a.name)}">
    ${imgOrMono}
    <div class="artist-card__body">
      <div class="artist-card__name">${esc(a.name)}</div>
      <div class="artist-card__meta">${esc(meta)}</div>
      <div class="artist-card__count">${esc(count)}${movement ? " · " + esc(movement) : ""}</div>
    </div>
  </article>`;
}

function initials(name) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();
}

function makeInitials(name) {
  const div = document.createElement("div");
  div.className = "artist-card__noimg";
  div.textContent = initials(name || "?");
  return div;
}
