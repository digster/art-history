// ============================================================================
// data.js — load the three CSVs, parse them, and join them into one in-memory
// model that every view and filter reads from. This is the only place that
// touches the raw data; everything downstream uses the enriched objects.
// ============================================================================

// Reusable images are served on demand from Wikimedia Commons. Copyrighted or
// otherwise non-Common works can instead provide an explicit remote image URL
// and a human-facing source page in the CSV; those URLs are never guessed at
// runtime, which keeps the static app deterministic and auditable.
const COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/";
const COMMONS_PAGE = "https://commons.wikimedia.org/wiki/File:";
const FULL_WIDTH = 1200;

// The shared model (filled by loadData, frozen-ish by convention).
export const DATA = {
  paintings: [],
  artists: [],
  movements: [],
  byArtist: new Map(),
  byMovement: new Map(),
};

// --- small helpers ---------------------------------------------------------

/** Escape a string for safe insertion into innerHTML. */
export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );

/** Split a pipe-delimited cell into a clean array. */
const pipes = (s) => (s || "").split("|").map((x) => x.trim()).filter(Boolean);

/** Return one strictly encoded Commons filename path segment.
 *
 * Existing rows contain both raw Unicode and already percent-encoded values.
 * Decoding once before encoding prevents double-escaped ``%25`` URLs, while the
 * final replacement covers punctuation encodeURIComponent intentionally leaves.
 */
const commonsFileSegment = (fileName) => {
  let decoded = String(fileName || "").trim();
  try {
    decoded = decodeURIComponent(decoded);
  } catch {
    // A stray literal percent should not break the entire browser-side join.
  }
  return encodeURIComponent(decoded.replaceAll(" ", "_")).replace(
    /[!'()*]/g,
    (char) => `%${char.charCodeAt(0).toString(16).toUpperCase()}`
  );
};

/** Parse CSV text into row objects using the vendored PapaParse global. */
const parseCSV = (text) =>
  // eslint-disable-next-line no-undef
  Papa.parse(text.trim(), { header: true, skipEmptyLines: true }).data;

async function fetchText(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Could not load ${path} (HTTP ${res.status})`);
  return res.text();
}

const ordinal = (n) => {
  const s = ["th", "st", "nd", "rd"];
  const v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
};

/** Map a sortable year to a century bucket label + numeric order for sorting. */
function century(yearSort) {
  const y = parseInt(yearSort, 10);
  if (Number.isNaN(y)) return { label: "", order: 0 };
  if (y < 0) {
    const c = Math.floor((-y - 1) / 100) + 1;
    return { label: `${ordinal(c)} century BCE`, order: -c };
  }
  const c = Math.floor((y - 1) / 100) + 1;
  return { label: `${ordinal(c)} century`, order: c };
}

/** Reduce a free-form medium string to a coarse, filterable category. */
function mediumCategory(medium) {
  const m = (medium || "").toLowerCase();
  if (/fresco/.test(m)) return "Fresco";
  if (/tempera/.test(m)) return "Tempera";
  if (/watercolou?r|gouache/.test(m)) return "Watercolour";
  if (/woodblock|print|etching|engraving|aquatint|lithograph/.test(m)) return "Print";
  if (/sculpture|marble|bronze/.test(m)) return "Sculpture";
  if (/\bink\b/.test(m)) return "Ink";
  if (/acrylic|polymer/.test(m)) return "Acrylic";
  if (/\boil\b/.test(m)) return "Oil";
  return "Other";
}

/** Human lifespan string from birth/death years (handles BCE + living artists). */
function lifespan(birth, death) {
  const fmt = (y) => {
    if (!y) return "";
    const n = parseInt(y, 10);
    return Number.isNaN(n) ? "" : n < 0 ? `${-n} BCE` : `${n}`;
  };
  const b = fmt(birth);
  const d = fmt(death);
  if (b && d) return `${b} – ${d}`;
  if (b && !death) return `b. ${b}`;
  return b || d || "";
}

// --- main loader -----------------------------------------------------------

export async function loadData() {
  const [mText, aText, pText] = await Promise.all([
    fetchText("data/movements.csv"),
    fetchText("data/artists.csv"),
    fetchText("data/paintings.csv"),
  ]);

  const movements = parseCSV(mText);
  const artists = parseCSV(aText);
  const paintings = parseCSV(pText);

  // Index movements by their display name (the key paintings reference).
  const byMovement = new Map();
  movements.forEach((m) => {
    m.startYear = parseInt(m.start_year, 10);
    m.endYear = parseInt(m.end_year, 10);
    m.characteristics = pipes(m.key_characteristics);
    m.paintings = [];
    byMovement.set(m.name, m);
  });

  // Index artists by id and pre-compute display fields.
  const byArtist = new Map();
  artists.forEach((a) => {
    a.movementsList = pipes(a.movements);
    a.paintings = [];
    a.portraitUrl = a.portrait_file ? `images/portraits/${a.artist_id}.jpg` : null;
    a.lifespan = lifespan(a.birth_year, a.death_year);
    byArtist.set(a.artist_id, a);
  });

  // Enrich paintings and wire up the joins in both directions.
  paintings.forEach((p) => {
    p.yearSort = parseInt(p.year_sort, 10) || 0;
    p.tagsList = pipes(p.tags);
    p.hasLocalImage = !!(p.wikimedia_file && p.wikimedia_file.trim());
    p.hasExternalImage = !p.hasLocalImage && !!(p.external_image_url && p.external_image_url.trim());
    p.hasImage = p.hasLocalImage || p.hasExternalImage;

    // Prefer the committed Commons thumbnail when one exists. External images
    // are deliberately linked, not copied into the repository, so their host
    // remains responsible for serving the reproduction and its rights context.
    p.thumbUrl = p.hasLocalImage
      ? `images/thumbs/${p.painting_id}.jpg`
      : p.hasExternalImage
        ? p.external_image_url.trim()
        : null;
    const commonsFile = p.hasLocalImage ? commonsFileSegment(p.wikimedia_file) : "";
    p.fullUrl = p.hasLocalImage
      ? `${COMMONS}${commonsFile}?width=${FULL_WIDTH}`
      : p.thumbUrl;
    p.commonsPageUrl = p.hasLocalImage ? `${COMMONS_PAGE}${commonsFile}` : null;
    p.imageSourceUrl = p.hasExternalImage ? (p.image_source_url || "").trim() : null;
    p.mediumCategory = mediumCategory(p.medium);
    const c = century(p.yearSort);
    p.century = c.label;
    p.centuryOrder = c.order;

    p.artist = byArtist.get(p.artist_id) || null;
    p.artistName = p.artist ? p.artist.name : p.artist_id;
    p.nationality = p.artist ? p.artist.nationality : "";
    p.movementInfo = byMovement.get(p.movement) || null;

    if (p.artist) p.artist.paintings.push(p);
    if (p.movementInfo) p.movementInfo.paintings.push(p);
  });

  // Give each artist a representative image (explicit featured work, else first
  // work that has an image) for their card.
  artists.forEach((a) => {
    a.featured =
      a.paintings.find((p) => p.painting_id === a.featured_painting_id && p.hasImage) ||
      a.paintings.find((p) => p.hasImage) ||
      null;
  });

  Object.assign(DATA, { paintings, artists, movements, byArtist, byMovement });
  return DATA;
}
