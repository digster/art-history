# Data Schema

All site content lives in three CSV files in this folder. The site reads them at
runtime and joins them in the browser — there is no build step and no database.

**Design goals:** easy to read, easy to extend (add a column or a row without
touching code), and normalized so a fact lives in exactly one place.

## Conventions

- **Encoding:** UTF-8. **Header row required.** Column *order* is irrelevant — the
  app reads columns by name, so you may reorder or append columns freely.
- **Line endings:** keep one newline convention throughout each CSV. Mixing CRLF
  and LF rows can confuse PapaParse's automatic newline detection and merge the
  final records during the browser-side join.
- **IDs are slugs:** lowercase, hyphenated, ASCII (e.g. `leonardo-da-vinci`,
  `mona-lisa`). They are the primary/foreign keys that wire the tables together.
- **Multi-value cells** use a pipe `|` separator (e.g. `Impressionism|Post-Impressionism`).
  This keeps commas free for prose so quoting stays simple.
- **Quoting:** any cell containing a comma, quote, or newline must be wrapped in
  double quotes (`"..."`), with internal quotes doubled (`""`). The parser
  (PapaParse) handles this — most spreadsheet apps emit it automatically.
- **Unknown values:** leave the cell empty. The UI degrades gracefully.

---

## `movements.csv` — art movements / periods (reference table)

| column | required | notes |
|---|---|---|
| `movement_id` | yes | slug, primary key (e.g. `impressionism`) |
| `name` | yes | display name; **must match** the `movement` value used in `paintings.csv` |
| `start_year` | yes | integer; approximate start (negative for BCE, e.g. `-500`) |
| `end_year` | yes | integer; approximate end (use a near-future year for ongoing movements) |
| `region` | no | e.g. `France`, `Europe`, `Global` |
| `description` | no | 1–3 sentences shown in the period detail panel |
| `key_characteristics` | no | pipe list of hallmarks (e.g. `Loose brushwork|Plein air|Light`) |

## `artists.csv` — artists

| column | required | notes |
|---|---|---|
| `artist_id` | yes | slug, primary key (e.g. `claude-monet`) |
| `name` | yes | display name |
| `birth_year` | no | integer (negative for BCE) |
| `death_year` | no | integer; empty if living |
| `nationality` | no | e.g. `French`, `Dutch` — powers the Nationality filter |
| `movements` | no | pipe list; `name`s from `movements.csv` |
| `bio` | no | 1–4 sentences shown in the artist detail panel |
| `portrait_file` | no | Wikimedia Commons file name for a portrait. **Auto-filled** by `tools/fetch_images.py` from `wikipedia_url` if left blank. |
| `wikipedia_url` | no | full URL; also used by the fetch tool to resolve the portrait |
| `featured_painting_id` | no | `painting_id` to use as the artist's card image; falls back to their first painting |

## `paintings.csv` — paintings (the heart of the dataset)

| column | required | notes |
|---|---|---|
| `painting_id` | yes | slug, primary key (e.g. `the-starry-night`) |
| `title` | yes | display title |
| `artist_id` | yes | foreign key → `artists.csv` |
| `year` | no | **display** string, free-form (e.g. `c. 1503–1519`, `1889`) |
| `year_sort` | yes | integer used for sorting & timeline placement (e.g. `1889`; BCE negative) |
| `movement` | no | a `name` from `movements.csv`; powers the Movement filter & timeline band |
| `medium` | no | e.g. `Oil on canvas` — powers the Medium filter |
| `dimensions` | no | e.g. `73.7 cm × 92.1 cm` |
| `location` | no | current home, e.g. `Museum of Modern Art, New York` — powers the Location filter |
| `wikimedia_file` | no | exact Commons file name = the image source of truth. **Auto-filled** by the fetch tool from `wikipedia_url` if left blank. |
| `description` | no | 1–4 sentences shown in the painting detail panel |
| `wikipedia_url` | no | full URL; the fetch tool reads this to resolve the image |
| `tags` | no | pipe list of subjects/themes (e.g. `Night|Landscape|Stars`) |

### How images work (hybrid)
- **Thumbnail** (in the grid): a local file at `images/thumbs/<painting_id>.jpg`,
  produced by `tools/fetch_images.py` and committed to the repo.
- **Full resolution** (in the detail view): loaded on demand from
  `https://commons.wikimedia.org/wiki/Special:FilePath/<wikimedia_file>?width=1200`.

So the minimum you need to add a painting with a working image is a correct
`wikipedia_url`; running the fetch tool fills in `wikimedia_file` and downloads the
thumbnail. See the repo README for the workflow.

---

## Adding data — quick recipe
1. Add a row to `paintings.csv` (and `artists.csv` / `movements.csv` if new).
2. Give it a unique `painting_id`, a correct `wikipedia_url`, and a `year_sort`.
3. Run `uv run tools/fetch_images.py` to fetch the thumbnail and backfill `wikimedia_file`.
4. Reload the site (served over http) — filters and views pick it up automatically.
