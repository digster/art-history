# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""
fetch_images.py — resolve and download artwork thumbnails for Art History Explorer.

What it does
------------
For every painting in ``data/paintings.csv`` (and, optionally, every artist
portrait in ``data/artists.csv``) this tool:

1. Reads the row's ``wikipedia_url`` and extracts the article title.
2. Asks Wikipedia for that article's lead image (the REST "summary" endpoint,
   with the MediaWiki "pageimages" action API as a fallback).
3. **Enforces the public-domain image policy**: it only uses images served from
   ``/wikipedia/commons/`` (free). Fair-use images hosted locally on
   ``/wikipedia/en/`` (most modern/contemporary works) are deliberately skipped
   so we never bundle a copyrighted scan. Those rows simply get no thumbnail and
   the site shows an "in copyright" placeholder.
4. Extracts the exact Commons file name and **backfills** it into the
   ``wikimedia_file`` column, so the website can build a stable full-resolution
   URL at runtime without ever calling an API.
5. Downloads a small (default 400px) thumbnail to ``images/thumbs/<id>.jpg``.

It is **idempotent** (skips thumbnails that already exist), prints a clear report
of everything downloaded / skipped / failed, and never raises on a single bad
row — failures are collected and listed so you can fix the data and re-run.

Usage
-----
    uv run tools/fetch_images.py                 # paintings only, skip existing
    uv run tools/fetch_images.py --portraits     # also fetch artist portraits
    uv run tools/fetch_images.py --force         # re-download even if present
    uv run tools/fetch_images.py --limit 5       # only the first 5 (for testing)
    uv run tools/fetch_images.py --width 600     # thumbnail width in px
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# --- Paths (resolved relative to the repo root, i.e. this file's parent dir) ---
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAINTINGS_CSV = os.path.join(ROOT, "data", "paintings.csv")
ARTISTS_CSV = os.path.join(ROOT, "data", "artists.csv")
THUMBS_DIR = os.path.join(ROOT, "images", "thumbs")
PORTRAITS_DIR = os.path.join(ROOT, "images", "portraits")

# Wikimedia asks every automated client to send a descriptive User-Agent with a
# contact/URL; requests without one are routinely rejected with HTTP 403.
USER_AGENT = (
    "ArtHistoryExplorer/1.0 (static art-history teaching site; "
    "https://github.com/digster/art-history) python-urllib"
)
REST_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
ACTION_API = "https://en.wikipedia.org/w/api.php"
FILEPATH = "https://commons.wikimedia.org/wiki/Special:FilePath/"

# Network politeness: a short pause between calls so we don't hammer the API.
SLEEP_BETWEEN = 0.15


# --------------------------------------------------------------------------- #
# Low-level HTTP helpers (stdlib only)                                         #
# --------------------------------------------------------------------------- #
def _request(url: str, timeout: int = 30) -> bytes:
    """GET a URL with our User-Agent and return the raw bytes."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _get_json(url: str, timeout: int = 30):
    """GET a URL and parse the body as JSON (returns None on any error)."""
    try:
        return json.loads(_request(url, timeout=timeout).decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, TimeoutError):
        return None


def title_from_url(wikipedia_url: str) -> str:
    """Extract the (already percent-encoded) article title from a /wiki/ URL."""
    if not wikipedia_url:
        return ""
    marker = "/wiki/"
    idx = wikipedia_url.find(marker)
    return wikipedia_url[idx + len(marker):] if idx != -1 else ""


# --------------------------------------------------------------------------- #
# Image resolution                                                            #
# --------------------------------------------------------------------------- #
def resolve_image_source(title_enc: str) -> str | None:
    """
    Return the URL of an article's lead image, or None.

    Tries the fast REST summary endpoint first, then falls back to the
    MediaWiki "pageimages" action API (which sometimes succeeds where the
    summary lacks an ``originalimage``).
    """
    # 1) REST summary endpoint — title is already percent-encoded in the URL.
    data = _get_json(REST_SUMMARY + title_enc)
    if data:
        for key in ("originalimage", "thumbnail"):
            src = (data.get(key) or {}).get("source")
            if src:
                return src

    # 2) Fallback: action API pageimages (needs a decoded title in the query).
    title = urllib.parse.unquote(title_enc)
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "titles": title,
            "prop": "pageimages",
            "piprop": "original|thumbnail",
            "pithumbsize": "800",
            "format": "json",
            "redirects": "1",
        }
    )
    data = _get_json(f"{ACTION_API}?{params}")
    if data:
        pages = (data.get("query") or {}).get("pages") or {}
        for page in pages.values():
            for key in ("original", "thumbnail"):
                src = (page.get(key) or {}).get("source")
                if src:
                    return src
    return None


def commons_file_from_source(src: str) -> str | None:
    """
    Given an upload.wikimedia.org image URL, return the (percent-encoded)
    Commons file name — but ONLY if the image lives under /wikipedia/commons/.

    Returns None for non-free images (hosted under /wikipedia/en/ etc.), which is
    how we keep copyrighted modern art out of the bundled thumbnails.
    """
    if "/wikipedia/commons/" not in src:
        return None  # not a free Commons file → respect copyright, skip it
    path = urllib.parse.urlparse(src).path
    parts = path.split("/")
    # Thumbnail URLs look like   .../commons/thumb/a/ab/<File>/<width>px-<File>
    # Original URLs look like     .../commons/a/ab/<File>
    if "thumb" in parts:
        # the real file name is the segment just before the resized last segment
        return parts[-2]
    return parts[-1]


# --------------------------------------------------------------------------- #
# CSV round-tripping                                                          #
# --------------------------------------------------------------------------- #
def load_csv(path: str):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def save_csv(path: str, fieldnames, rows) -> None:
    """Write rows back out, quoting only the fields that need it (RFC 4180)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------------- #
# Per-item processing                                                         #
# --------------------------------------------------------------------------- #
def download_thumb(commons_file: str, dest: str, width: int) -> None:
    """Download a width-limited thumbnail via Special:FilePath into ``dest``."""
    url = f"{FILEPATH}{commons_file}?width={width}"
    data = _request(url)
    if not data:
        raise IOError("empty response")
    tmp = dest + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)  # atomic move so a failed download never leaves junk


def process(rows, id_key, file_key, dest_dir, label, args, report):
    """Shared loop for both paintings (thumbs) and artists (portraits)."""
    os.makedirs(dest_dir, exist_ok=True)
    changed = False
    count = 0
    for row in rows:
        if args.limit and count >= args.limit:
            break
        item_id = row[id_key]
        dest = os.path.join(dest_dir, f"{item_id}.jpg")

        # Skip work that's already done unless --force was passed.
        if os.path.exists(dest) and not args.force:
            report["skipped_existing"] += 1
            continue

        count += 1
        title = title_from_url(row.get("wikipedia_url", ""))
        if not title:
            report["failed"].append((item_id, "no wikipedia_url"))
            continue

        src = resolve_image_source(title)
        time.sleep(SLEEP_BETWEEN)
        if not src:
            report["failed"].append((item_id, "no image resolved"))
            continue

        commons_file = commons_file_from_source(src)
        if not commons_file:
            # Image exists but is not on Commons → in copyright. Expected for
            # modern works; record it but do not treat it as an error.
            report["copyright"].append(item_id)
            continue

        try:
            download_thumb(commons_file, dest, args.width)
            # Only backfill the file name once the thumbnail is safely on disk, so
            # ``wikimedia_file`` is set if and only if a local thumbnail exists.
            if row.get(file_key) != commons_file:
                row[file_key] = commons_file
                changed = True
            report["downloaded"] += 1
            print(f"  [{label}] {item_id}  ←  {urllib.parse.unquote(commons_file)}")
        except Exception as exc:  # noqa: BLE001 — collect, never abort the run
            report["failed"].append((item_id, f"download error: {exc}"))
        time.sleep(SLEEP_BETWEEN)

    return changed


# --------------------------------------------------------------------------- #
# Entry point                                                                 #
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch artwork thumbnails from Wikimedia.")
    parser.add_argument("--force", action="store_true", help="re-download even if the file exists")
    parser.add_argument("--portraits", action="store_true", help="also fetch artist portraits")
    parser.add_argument("--limit", type=int, default=0, help="process at most N new items (testing)")
    parser.add_argument("--width", type=int, default=400, help="thumbnail width in pixels (default 400)")
    args = parser.parse_args()

    report = {"downloaded": 0, "skipped_existing": 0, "copyright": [], "failed": []}

    # --- Paintings -------------------------------------------------------- #
    print("Fetching painting thumbnails…")
    p_fields, paintings = load_csv(PAINTINGS_CSV)
    changed = process(paintings, "painting_id", "wikimedia_file", THUMBS_DIR, "paint", args, report)
    if changed:
        save_csv(PAINTINGS_CSV, p_fields, paintings)
        print("  → backfilled wikimedia_file values into data/paintings.csv")

    # --- Artist portraits (optional) -------------------------------------- #
    if args.portraits:
        print("Fetching artist portraits…")
        a_fields, artists = load_csv(ARTISTS_CSV)
        changed = process(artists, "artist_id", "portrait_file", PORTRAITS_DIR, "portrait", args, report)
        if changed:
            save_csv(ARTISTS_CSV, a_fields, artists)
            print("  → backfilled portrait_file values into data/artists.csv")

    # --- Report ----------------------------------------------------------- #
    print("\n" + "=" * 60)
    print(f"Downloaded:        {report['downloaded']}")
    print(f"Skipped (existing):{report['skipped_existing']}")
    print(f"In copyright:      {len(report['copyright'])}  (no thumbnail; placeholder shown)")
    print(f"Failed:            {len(report['failed'])}")
    if report["copyright"]:
        print("\nIn-copyright (expected for modern works):")
        print("  " + ", ".join(report["copyright"]))
    if report["failed"]:
        print("\nFAILURES — fix the wikipedia_url and re-run:")
        for item_id, why in report["failed"]:
            print(f"  - {item_id}: {why}")
    print("=" * 60)

    # Non-zero exit if anything genuinely failed (useful in CI).
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
