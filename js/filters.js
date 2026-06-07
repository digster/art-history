// ============================================================================
// filters.js — derive filter options from the data and apply the active filter
// state to a list of items. Nothing here is hard-coded: the option lists come
// straight from the loaded rows, so adding data automatically grows the UI.
// ============================================================================

import { DATA } from "./data.js";

/** The shape of the live filter state shared across the app. */
export function emptyState() {
  return {
    q: "",
    movement: new Set(),
    century: new Set(),
    nationality: new Set(),
    medium: new Set(),
    sort: "year-asc",
  };
}

/** True when any facet/search is active (used to show the Clear button). */
export function isActive(state) {
  return (
    state.q.trim() !== "" ||
    state.movement.size ||
    state.century.size ||
    state.nationality.size ||
    state.medium.size
  );
}

// --- facet option derivation ----------------------------------------------

function tally(items, keyFn) {
  const counts = new Map();
  for (const it of items) {
    const v = keyFn(it);
    if (!v) continue;
    counts.set(v, (counts.get(v) || 0) + 1);
  }
  return counts;
}

/**
 * Build the option lists for every facet from the painting data.
 * Returns { movement, century, nationality, medium } where each is an array of
 * { value, count } sorted sensibly.
 */
export function deriveFacets() {
  const P = DATA.paintings;

  const movement = [...tally(P, (p) => p.movement)]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => byMovementChrono(a.value, b.value));

  // Century sorted chronologically using the numeric order we computed earlier.
  const centOrder = new Map();
  P.forEach((p) => { if (p.century) centOrder.set(p.century, p.centuryOrder); });
  const century = [...tally(P, (p) => p.century)]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => (centOrder.get(a.value) || 0) - (centOrder.get(b.value) || 0));

  const nationality = [...tally(P, (p) => p.nationality)]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value));

  const medium = [...tally(P, (p) => p.mediumCategory)]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => b.count - a.count || a.value.localeCompare(b.value));

  return { movement, century, nationality, medium };
}

// Sort movement names by their historical start year (from movements.csv).
function byMovementChrono(a, b) {
  const ma = DATA.byMovement.get(a);
  const mb = DATA.byMovement.get(b);
  const sa = ma ? ma.startYear : 0;
  const sb = mb ? mb.startYear : 0;
  return sa - sb || a.localeCompare(b);
}

// --- applying filters ------------------------------------------------------

function matchesSearch(text, q) {
  return text.toLowerCase().includes(q);
}

/** Filter + sort paintings according to the active state. */
export function filterPaintings(state) {
  const q = state.q.trim().toLowerCase();
  let out = DATA.paintings.filter((p) => {
    if (state.movement.size && !state.movement.has(p.movement)) return false;
    if (state.century.size && !state.century.has(p.century)) return false;
    if (state.nationality.size && !state.nationality.has(p.nationality)) return false;
    if (state.medium.size && !state.medium.has(p.mediumCategory)) return false;
    if (q) {
      const hay = `${p.title} ${p.artistName} ${p.movement} ${p.tagsList.join(" ")} ${p.location}`;
      if (!matchesSearch(hay, q)) return false;
    }
    return true;
  });
  return sortPaintings(out, state.sort);
}

export function sortPaintings(arr, sort) {
  const a = arr.slice();
  switch (sort) {
    case "year-desc": a.sort((x, y) => y.yearSort - x.yearSort); break;
    case "title-asc": a.sort((x, y) => x.title.localeCompare(y.title)); break;
    case "artist-asc": a.sort((x, y) => x.artistName.localeCompare(y.artistName) || x.yearSort - y.yearSort); break;
    case "year-asc":
    default: a.sort((x, y) => x.yearSort - y.yearSort); break;
  }
  return a;
}

/**
 * Filter artists. Only the facets that make sense for people apply here
 * (movement, nationality, search); century/medium are painting-level.
 */
export function filterArtists(state) {
  const q = state.q.trim().toLowerCase();
  const out = DATA.artists.filter((a) => {
    if (state.movement.size && !a.movementsList.some((m) => state.movement.has(m))) return false;
    if (state.nationality.size && !state.nationality.has(a.nationality)) return false;
    if (q) {
      const hay = `${a.name} ${a.movements} ${a.nationality} ${a.bio}`;
      if (!matchesSearch(hay, q)) return false;
    }
    return true;
  });
  // Artists with works (and images) first, then alphabetical.
  return out.sort(
    (x, y) =>
      (y.paintings.length > 0) - (x.paintings.length > 0) ||
      x.name.localeCompare(y.name)
  );
}
