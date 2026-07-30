# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow>=10.0"]
# ///
"""
fetch_images.py — resolve and download artwork thumbnails for Art History Explorer.

What it does
------------
For every painting in ``data/paintings.csv`` (and, optionally, every artist
portrait in ``data/artists.csv``) this tool:

1. Uses a prefilled ``wikimedia_file`` directly when the dataset names one. This
   explicit value is authoritative and is never replaced by a guessed lead image.
2. Skips paintings with a curated ``external_image_url`` because those remote
   reproductions are intentionally linked at runtime rather than bundled.
3. Otherwise reads ``wikipedia_url`` and asks Wikipedia for the article's lead
   image (REST "summary", then MediaWiki "pageimages" as a fallback).
4. **Enforces the Commons-only reusable-image policy**: it only uses images
   served from ``/wikipedia/commons/``. Fair-use images hosted locally on
   ``/wikipedia/en/`` (most modern/contemporary works) are deliberately skipped
   so we never bundle a copyrighted scan.
5. Extracts the exact Commons file name and **backfills** it into the
   ``wikimedia_file`` column, so the website can build a stable full-resolution
   URL at runtime without ever calling an API.
6. Downloads a small (default 400px) source image, decodes it with Pillow, and
   writes a validated RGB JPEG thumbnail to ``images/thumbs/<id>.jpg``.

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
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageOps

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

    Returns None for non-Commons images (hosted under /wikipedia/en/ etc.), which
    is how we keep non-free modern-art uploads out of the bundled thumbnails.
    """
    if "/wikipedia/commons/" not in src:
        return None  # not a reusable Commons file → respect copyright, skip it
    path = urllib.parse.urlparse(src).path
    parts = path.split("/")
    # Thumbnail URLs look like   .../commons/thumb/a/ab/<File>/<width>px-<File>
    # Original URLs look like     .../commons/a/ab/<File>
    if "thumb" in parts:
        # the real file name is the segment just before the resized last segment
        return parts[-2]
    return parts[-1]


def commons_file_url(commons_file: str, width: int | None = None) -> str:
    """Build a safely encoded Special:FilePath URL from a raw or encoded name.

    CSV values historically contain a mix of literal Unicode and percent-encoded
    names. Decoding once and quoting the complete path segment makes both forms
    safe without double-encoding punctuation such as ``%``, apostrophes, or
    non-ASCII characters.
    """
    decoded = urllib.parse.unquote(commons_file).replace(" ", "_")
    encoded = urllib.parse.quote(decoded, safe="")
    url = f"{FILEPATH}{encoded}"
    return f"{url}?width={width}" if width is not None else url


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
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\r\n",
        )
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------------------------------- #
# Per-item processing                                                         #
# --------------------------------------------------------------------------- #
def download_thumb(commons_file: str, dest: str, width: int) -> None:
    """Download, normalize, validate, and atomically install an RGB JPEG.

    Commons may return JPEG, PNG, or TIFF bytes regardless of the local ``.jpg``
    suffix. Pillow performs a real decode before any destination is touched, and
    the temporary output is independently verified as JPEG before ``os.replace``.
    """
    if width < 1:
        raise ValueError("thumbnail width must be positive")

    data = _request(commons_file_url(commons_file, width))
    if not data:
        raise IOError("empty response")

    tmp = dest + ".part"
    try:
        with Image.open(io.BytesIO(data)) as source:
            source.load()  # force a complete decode while the source is open
            oriented = ImageOps.exif_transpose(source)
            if oriented.mode in {"RGBA", "LA"} or "transparency" in oriented.info:
                # JPEG has no alpha channel. Composite transparent artwork onto
                # white so clear borders do not unexpectedly turn black.
                rgba = oriented.convert("RGBA")
                image = Image.new("RGB", rgba.size, "white")
                image.paste(rgba, mask=rgba.getchannel("A"))
            else:
                image = oriented.convert("RGB")
            if image.width > width:
                image.thumbnail((width, image.height), Image.Resampling.LANCZOS)
            image.save(tmp, format="JPEG", quality=88, optimize=True, progressive=True)

        # Re-open the encoded file rather than trusting the encoder call. This
        # catches truncated or otherwise invalid temporary files before install.
        with Image.open(tmp) as check:
            check.load()
            if check.format != "JPEG" or check.mode != "RGB":
                raise IOError("normalized thumbnail is not an RGB JPEG")
            if check.width > width:
                raise IOError("normalized thumbnail exceeds the configured width")

        os.replace(tmp, dest)
    except Exception:
        # A failed conversion must leave both the old destination and directory
        # clean; the atomic replacement happens only after every check passes.
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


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

        # Paintings with curated remote reproductions must remain linked rather
        # than copied into the repository. Artist rows do not use this field.
        if label == "paint" and (row.get("external_image_url") or "").strip():
            report["skipped_external"] = report.get("skipped_external", 0) + 1
            continue

        # Skip work that's already done unless --force was passed.
        if os.path.exists(dest) and not args.force:
            report["skipped_existing"] += 1
            continue

        count += 1
        # A curated file value is an explicit source override. Only rows without
        # one fall back to Wikipedia's lead-image resolution, which can be
        # misleading for works whose article lead is a portrait or related work.
        commons_file = (row.get(file_key) or "").strip()
        if not commons_file:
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
                # Image exists but is not on Commons → in copyright. Expected
                # for modern works; record it without downloading or backfilling.
                report["copyright"].append(item_id)
                continue

        try:
            download_thumb(commons_file, dest, args.width)
            # Only a successfully downloaded resolved name is backfilled. Curated
            # values remain byte-for-byte authoritative in the CSV.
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

    report = {
        "downloaded": 0,
        "skipped_existing": 0,
        "skipped_external": 0,
        "copyright": [],
        "failed": [],
    }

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
    print(f"Skipped (external):{report['skipped_external']}")
    print(f"In copyright:      {len(report['copyright'])}  (no configured image source)")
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
