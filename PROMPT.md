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
