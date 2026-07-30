# Prompt Log

A running log of the prompts that shaped this project.

---

## 2026-06-07 — Initial project brief

> - I want to create a project to explore art history through classical paintings
> - It should be an HTML based repo without needing to build it
> - The UI should be visual first with a focus on the paintings and the artists
> - The collection of artists should be extensive and cover all the art movements and all the different styles as possible till now
> - There should be information about the painting or the artist and the period when clicking on that particular item
> - All the data should be in a csv file and the html should render it from this file. Design the schema of this data file such that it is easy to extend, modify or add(schema or data)
> - should have basic filters targeting the painting name, artist or period(suggest any other filters if applicable)
> - We'll be hosting it with GitHub as a static site

**Decisions made during planning:**
- Images: **Hybrid** — bundled 400px thumbnails for the grid, remote ~1200px full-res in the detail view.
- Data model: **Two normalized CSVs** (`artists.csv` + `paintings.csv`) joined by `artist_id`, plus a small `movements.csv` reference table for period info / the timeline.
- Browsing: **Three views** — Paintings, Artists, Timeline.
- Seed depth: **Deep & large** — broad coverage across all major movements.

---

## 2026-07-15 — Dataset expansion

> based on the data in the data folder, expand the data.

---

## 2026-07-28 — Expand the Art History Dataset and Image Coverage

> PLEASE IMPLEMENT THIS PLAN:
>
> # Expand the Art History Dataset and Image Coverage
>
> ## Summary
>
> Expand the collection from 250 to 275 works and from 172 to 177 artists,
> prioritizing current coverage gaps. Add 25 illustrated works, restore one
> existing missing image, and retain 21 copyright-blocked placeholders. Expected
> image coverage becomes 254 of 275 works.
>
> ## Implementation Changes
>
> - Add works for seven existing artists with no paintings:
>   - Danaë — Orazio Gentileschi
>   - Cornelia, Mother of the Gracchi — Angelica Kauffman
>   - Interior, Mother and Sister of the Artist — Édouard Vuillard
>   - Charing Cross Bridge — André Derain
>   - Lady in a Green Jacket — August Macke
>   - The City — Fernand Léger
>   - Skyscrapers — Charles Sheeler
> - Give the thin historical movements a second illustrated work:
>   - Zodiac — Art Nouveau
>   - The Forest in Winter at Sunset — Barbizon School
>   - Yellow-Red-Blue — Bauhaus
>   - Christ Pantocrator (Sinai) — Byzantine Art
>   - Proun 1 C — Constructivism
>   - Self-Portrait as a Soldier — Die Brücke
>   - Annunciation with St. Margaret and St. Ansanus — Gothic
>   - Altamira Bison — Prehistoric Art
>   - Villa of the Mysteries Fresco — Roman Art
>   - Early Spring — Song Dynasty Painting
> - Add broader depth:
>   - Dodo — Mughal Painting
>   - The Building of the Palace of Khavarnaq — Persian Miniature
>   - Sudden Shower over Shin-Ōhashi Bridge and Atake — Ukiyo-e
>   - Akhenaten, Nefertiti and Their Children — Ancient Egyptian Art
>   - Euphronios Krater — Ancient Greek Art
>   - Prometheus — Mexican Muralism
>   - Counter-Composition V — De Stijl
>   - Suprematist Composition (1916) — Suprematism
> - Add artist records for Théodore Rousseau, Simone Martini, Guo Xi, Euphronios,
>   and Theo van Doesburg. Use Simone Martini and Euphronios as the primary schema
>   artist while crediting Lippo Memmi and Euxitheos respectively in the work
>   descriptions.
> - Populate every row with verified dates, medium, dimensions, location,
>   movement, original descriptive prose, Wikipedia URL, tags, and an explicitly
>   selected Commons filename.
> - Restore I and the Village using its now-available Commons reproduction. Keep
>   the other 21 records image-less because their exact images remain non-free,
>   misleading search matches, or otherwise unsafe.
> - Preserve the current CSV schema. Strengthen the documented meaning of
>   `wikimedia_file` so a manually selected value is the authoritative image
>   source.
> - Update the fetch tool to download prefilled filenames first; safely encode
>   Unicode and punctuation; normalize PNG/TIFF/JPEG inputs into real RGB JPEGs
>   with Pillow; and validate downloads before atomic replacement.
> - Convert the three existing PNG files disguised with `.jpg` extensions—The
>   Milkmaid, The Flagellation of Christ, and White on White—into genuine JPEGs.
> - Derive a Commons description-page URL in the browser model and add a “Source
>   & license” link alongside the existing full-image link.
> - Update README counts/workflow, architecture and schema documentation,
>   LEARNINGS, PROMPT.md, and `memory/2026-07-28.md`.
>
> ## Interface Impact
>
> - No CSV columns, runtime routes, or filter interfaces change.
> - `wikimedia_file` becomes an explicit source override for the development
>   image tool.
> - Joined painting objects gain an internal `commonsPageUrl` used by the detail
>   modal.
> - The fetch tool gains Pillow as a uv-managed inline dependency.
>
> ## Test Plan
>
> - Add automated data-integrity tests for unique IDs, foreign keys, movement
>   names, required fields, featured-work references, and consistent CSV line
>   endings.
> - Verify exactly 59 movements, 177 artists, 275 paintings, 254 image-backed
>   rows, and matching local thumbnails with no orphan assets.
> - Verify every committed `.jpg` decodes as JPEG, new thumbnails respect the
>   configured 400px bound, and non-free Wikipedia images are never downloaded.
> - Exercise preset Commons filenames containing spaces, Unicode, punctuation,
>   PNG sources, and failed downloads.
> - In Chromium, verify all gallery cards, artist profiles, timeline entries,
>   filters, search, new detail records, image fallbacks, full-resolution links,
>   and source/license links.
> - Test desktop and mobile layouts with zero console errors and remove browser
>   screenshots afterward.
>
> ## Assumptions
>
> - Use the conservative defaults: a 20–30 work coverage pass, gap-first
>   curation, and Commons-only reusable imagery.
> - Existing image-less canonical works remain in the collection; they are not
>   replaced with easier-to-illustrate alternatives.
> - The selected slate is fixed. Wikimedia file pages must be rechecked
>   immediately before download, using public-domain, Public Domain Mark, CC0, or
>   otherwise clearly reusable Commons assets. Representative confirmed sources
>   include [Charing Cross Bridge](https://commons.wikimedia.org/wiki/File:Derain_CharingCrossBridge.png),
>   [The City](<https://commons.wikimedia.org/wiki/File:La_Ville_(Fernand_L%C3%A9ger).jpg>),
>   [Early Spring](https://commons.wikimedia.org/wiki/File:Guo_Xi_Early_Spring.jpg),
>   and [Dodo](https://commons.wikimedia.org/wiki/File:DodoMansur.jpg).
> - Do not create a commit; provide a suitable commit message after implementation.

## 2026-07-29 — Fill remaining image gaps

### Files mentioned

- `/var/folders/25/qgznbv8539dcsygtmxjbyrf40000gn/T/codex-clipboard-b7af7a7a-1ee3-43fc-bb0b-1cf53804ab90.png`
- `/var/folders/25/qgznbv8539dcsygtmxjbyrf40000gn/T/codex-clipboard-d87fd56b-4dd1-4b5b-a87f-f16323823eb4.png`

### Request

> There are still some places where images are not showing up. If you don't get
> open source images, you can link from other places.
