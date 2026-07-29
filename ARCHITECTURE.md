# Architecture

## Big picture

A fully static, build-free single-page app. Three CSV files are the database; the
browser fetches them, joins them in memory, and renders three views. There is no
server, no bundler, and no framework.

```
                 data/movements.csv ─┐
                 data/artists.csv ───┼──►  js/data.js  ──►  in-memory model
                 data/paintings.csv ─┘     (fetch + PapaParse + join + index)
                                                   │
                                                   ▼
                                    js/filters.js  (derive facet options,
                                                    apply search/facets/sort)
                                                   │
              ┌────────────────────────────────────┼───────────────────────────┐
              ▼                                     ▼                            ▼
   js/views/gallery.js                   js/views/artists.js          js/views/timeline.js
   (paintings masonry)                   (artist cards → profile)     (movements by year)
              └───────────────► js/detail.js (shared modal) ◄─────────┘
                                                   ▲
                                            js/app.js (bootstrap, view routing,
                                                       wires filter bar to active view)
```

## Data flow & the join

`js/data.js` is the single source of truth for loading:

1. `fetch()` each CSV (relative paths, so it works under any Pages subpath).
2. Parse with **PapaParse** (`vendor/papaparse.min.js`) using `header: true` and
   `skipEmptyLines` — this is why prose with commas is safe (quoting-aware).
3. **Join in memory:** build `Map`s keyed by `artist_id` and movement display
   name, then
   attach to each painting its `artist` object and `movementInfo` object, and to
   each artist the array of its `paintings`. This denormalizes *for rendering only*
   — the files on disk stay normalized.
4. Derive image URLs from each authoritative Commons filename. Joined painting
   objects receive `fullUrl` and an internal `commonsPageUrl` for the detail
   modal's full-image and source/license links.
5. Expose the shared model `{ paintings, artists, movements, byArtist,
   byMovement }`.

Because every view reads the same joined model, adding a CSV row flows everywhere
at once.

## Filtering (data-derived)

`js/filters.js` does **not** hard-code dropdown options. It walks the loaded data
to collect the distinct movements, nationalities, media, locations, and century
buckets present, and builds the filter controls from that. Consequence: extending
the dataset extends the UI automatically — a deliberate design property matching
the "easy to extend" requirement.

Active filters are held in one plain state object and applied as a predicate +
comparator over the current view's items. Free-text search matches painting title,
artist name, and movement.

## The three views

- **Gallery** (`gallery.js`): CSS *columns* masonry preserving each work's aspect
  ratio; thumbnails are `loading="lazy"` local files. Click → painting detail.
- **Artists** (`artists.js`): a grid of artist cards (portrait, else featured
  work). Click → artist profile with bio/dates/nationality + a sub-grid of that
  artist's works.
- **Timeline** (`timeline.js`): a century axis; each movement is a band positioned
  by `start_year`/`end_year`, with its works plotted by `year_sort`. Click a band →
  period detail.

`js/detail.js` renders one shared modal that can show a painting, an artist, or a
movement, with cross-links between them (painting → its artist → its movement).

## Image strategy (hybrid)

| | source | when |
|---|---|---|
| Thumbnail | `images/thumbs/<painting_id>.jpg` (bundled, ≤400px for new assets) | always, in grids |
| Full image | `Special:FilePath/<wikimedia_file>?width=1200` (remote) | on demand, in detail |
| Source/license | `commons.wikimedia.org/wiki/File:<wikimedia_file>` | linked from illustrated details |

`wikimedia_file` is the authoritative source selector. It can be curated manually
or resolved once by the fetch tool, so the **runtime never calls an API** — it
only uses committed thumbnails and deterministic Commons URLs. The URL builders
accept raw Unicode or percent-encoded filenames and normalize them without
double-encoding.

## Dev-time tool: `tools/fetch_images.py`

Run with `uv run tools/fetch_images.py`. For each painting it:
1. Uses a prefilled `wikimedia_file` directly when present; it never replaces a
   curated source with a guessed lead image.
2. For an empty source field, reads `wikipedia_url`, resolves the article's lead
   image through Wikipedia REST/MediaWiki APIs, and accepts it only when the URL
   is hosted under `/wikipedia/commons/`.
3. Safely encodes the Commons filename and downloads a width-limited source.
4. Uses its uv-managed Pillow dependency to decode JPEG, PNG, or TIFF bytes,
   apply orientation, bound the width, and encode a real RGB JPEG.
5. Validates the temporary JPEG before atomically replacing its destination; a
   resolved Commons filename is backfilled only after successful installation.
It is idempotent (skips existing thumbs), reports every failure, and supports
`--force`, `--limit`, and `--width`. With `--portraits`, it applies the same
source-override and normalization rules to `images/portraits/`.

This separation is intentional: the **site** needs no build, but **populating the
dataset** is a one-time scripted step whose output (thumbnails + filled CSV cells)
is committed.

## Critical gotchas
- **`file://` won't work** — the app must be served over HTTP (`python3 -m
  http.server`). Fine on GitHub Pages.
- **`.nojekyll`** is present so Pages serves `js/`, `vendor/`, and `data/`
  verbatim (Jekyll would otherwise meddle with some paths).
- **Relative asset paths** everywhere, so the app works whether served from a
  domain root or a `/<repo>/` subpath.
- **Copyright and source safety** cap image coverage to public-domain or clearly
  reusable Commons files; the data model still represents works without a safe
  image match.
- **CSV newlines are CRLF throughout all three tables.** Mixed CRLF/LF content
  can make PapaParse merge trailing records, so the integrity tests enforce the
  convention.

## Verification

`tests/test_data_integrity.py` checks IDs, joins, movement names, required fields,
featured works, collection/image counts, asset parity, CRLF consistency, JPEG
decoding, and the 400px bound for newly generated thumbnails.
`tests/test_fetch_images.py` exercises authoritative presets, strict Commons-only
fallbacks, Unicode/punctuation encoding, PNG/TIFF/JPEG conversion, and atomic
failure behavior. Run both with:

```bash
uv run --with pillow python -m unittest discover -s tests -v
```

## Conventions
- Vanilla ES modules (`<script type="module">`); no transpile.
- One concern per module; views share the model and the detail modal.
- CSS custom properties for theming; layout via CSS grid/columns (no JS layout).
