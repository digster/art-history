# Art History Explorer

A visual-first, **build-free** website for exploring art history through classical
paintings — browse by **painting**, by **artist**, or along a **timeline** of
movements, and click any item for details about the work, the artist, and the
period. All content is driven by plain **CSV files**, so the collection is easy to
extend without touching code. Designed to be hosted as a **static site on GitHub
Pages**.

![Art History Explorer — the Paintings view](docs/preview.jpg)

## Features
- **Three visual views** — Paintings (masonry grid), Artists (cards → profile +
  their works), Timeline (movements laid out by year).
- **Click-through detail** for paintings, artists, and movements/periods.
- **Filters & search** — free-text (title / artist / movement), plus Movement,
  Era/Century, Nationality, Medium, and Location facets, with sorting. Every
  filter's options are derived from the data, so they grow as you add rows.
- **Hybrid images** — small thumbnails are bundled in the repo for a fast grid;
  full-resolution images load on demand from Wikimedia Commons.
- **No build, no framework, no backend** — vanilla HTML/CSS/ES-modules + a locally
  vendored CSV parser.

## Project layout
```
index.html              # app shell
css/styles.css          # styling (museum/editorial aesthetic)
js/                     # ES modules: data load+join, filters, the 3 views, detail modal
vendor/papaparse.min.js # local CSV parser (no CDN at runtime)
data/                   # movements.csv, artists.csv, paintings.csv + SCHEMA.md
images/thumbs/          # bundled 400px thumbnails (committed, served by Pages)
tools/fetch_images.py   # dev-time helper: resolves & downloads thumbnails
```

## Running locally
The page **fetches** the CSV/JS at runtime, which browsers block over the
`file://` protocol. So you must serve the folder over HTTP — opening `index.html`
directly will show an empty page.

```bash
# from the repo root
python3 -m http.server 8000
# then open http://localhost:8000
```

(Any static server works — `npx serve`, etc.)

## Adding / editing content
All content is in `data/*.csv`. See **[data/SCHEMA.md](data/SCHEMA.md)** for the
full column reference. The short version to add a painting:

1. Add a row to `data/paintings.csv` with a unique `painting_id`, the `artist_id`
   (add the artist to `artists.csv` if new), a `year_sort`, the `movement`, and a
   correct `wikipedia_url`.
2. Fetch its image:
   ```bash
   uv run tools/fetch_images.py
   ```
   This resolves the painting's image from its Wikipedia article, downloads a
   400px thumbnail into `images/thumbs/`, and backfills the exact `wikimedia_file`
   into the CSV (used for the full-res detail image). Re-run anytime; it skips
   files already present (`--force` to refresh, `--resolve` to re-resolve broken
   filenames via the Commons search API).
3. Reload the local site. Filters and all three views update automatically.

## Deploying to GitHub Pages
1. Commit everything (including `images/thumbs/` and the `.nojekyll` file).
2. Push to GitHub.
3. Repo **Settings → Pages → Build and deployment → Deploy from a branch**, pick
   your branch and `/ (root)`.
4. Your site goes live at `https://<user>.github.io/<repo>/`.

No build action is required — Pages serves the files as-is.

## A note on coverage & copyright
The dataset currently contains **59 movements, 172 artists, and 250 paintings**,
with at least one painting representing every movement from antiquity to the
present.
**Images**, however, are limited to works in the public domain (generally artists
who died 70+ years ago) sourced from Wikimedia Commons; most modern and
contemporary works are still under copyright and cannot be freely hosted. Those
movements and artists still appear in the data and timeline — they simply may not
have a full set of images. Each item links back to Wikipedia for further reading.

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for how the pieces fit together.

## License
Code: MIT (see [LICENSE](LICENSE)). Artwork: public domain via Wikimedia Commons —
verify individual images before reuse.
