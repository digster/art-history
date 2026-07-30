"""Repository-level integrity checks for the static art-history collection."""

from __future__ import annotations

import csv
import unittest
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
THUMBS_DIR = ROOT / "images" / "thumbs"

NEW_PAINTING_IDS = {
    "danae-gentileschi",
    "cornelia-gracchi",
    "interior-mother-sister",
    "charing-cross-bridge",
    "lady-green-jacket",
    "the-city-leger",
    "skyscrapers-sheeler",
    "zodiac-mucha",
    "forest-winter-sunset",
    "yellow-red-blue",
    "christ-pantocrator-sinai",
    "proun-1-c",
    "self-portrait-soldier",
    "annunciation-martini",
    "altamira-bison",
    "villa-mysteries-fresco",
    "early-spring-guo-xi",
    "dodo-mansur",
    "khavarnaq-palace",
    "sudden-shower-shinohashi",
    "akhenaten-family",
    "euphronios-krater",
    "prometheus-orozco",
    "counter-composition-v",
    "suprematist-composition-1916",
}

EXPECTED_EXTERNAL_IMAGE_IDS = {
    "old-guitarist",
    "les-demoiselles",
    "guernica",
    "nude-descending-staircase",
    "song-of-love",
    "persistence-of-memory",
    "treachery-of-images",
    "the-two-fridas",
    "whaam",
    "no-5-1948",
    "a-bigger-splash",
    "elephant-celebes",
    "migration-series",
    "no-61-rust-blue",
    "vir-heroicus-sublimis",
    "movement-in-squares",
    "die-fahne-hoch",
    "marilyn-vanitas",
    "untitled-basquiat-1982",
    "dynamism-dog-leash",
    "houses-estaque-braque",
}


def read_csv(name: str) -> list[dict[str, str]]:
    """Read a CSV exactly as the browser-side data model expects it."""
    with (DATA_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class DataIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.movements = read_csv("movements.csv")
        cls.artists = read_csv("artists.csv")
        cls.paintings = read_csv("paintings.csv")
        cls.artist_by_id = {row["artist_id"]: row for row in cls.artists}
        cls.painting_by_id = {row["painting_id"]: row for row in cls.paintings}
        cls.movement_names = {row["name"] for row in cls.movements}

    def test_expected_collection_counts(self) -> None:
        self.assertEqual(59, len(self.movements))
        self.assertEqual(177, len(self.artists))
        self.assertEqual(275, len(self.paintings))

    def test_primary_keys_are_present_and_unique(self) -> None:
        for rows, key in (
            (self.movements, "movement_id"),
            (self.artists, "artist_id"),
            (self.paintings, "painting_id"),
        ):
            values = [row[key].strip() for row in rows]
            self.assertTrue(all(values), f"blank {key}")
            self.assertEqual(len(values), len(set(values)), f"duplicate {key}")

    def test_foreign_keys_and_movement_names_resolve(self) -> None:
        for painting in self.paintings:
            self.assertIn(painting["artist_id"], self.artist_by_id)
            self.assertIn(painting["movement"], self.movement_names)

        for artist in self.artists:
            for movement in filter(None, artist["movements"].split("|")):
                self.assertIn(movement, self.movement_names)

    def test_schema_required_fields_are_populated(self) -> None:
        required = {
            "movements.csv": (self.movements, ("movement_id", "name", "start_year", "end_year")),
            "artists.csv": (self.artists, ("artist_id", "name")),
            "paintings.csv": (self.paintings, ("painting_id", "title", "artist_id", "year_sort")),
        }
        for name, (rows, fields) in required.items():
            for row in rows:
                for field in fields:
                    self.assertTrue(row[field].strip(), f"{name}: {field} is blank")

    def test_new_rows_have_complete_curated_metadata(self) -> None:
        fields = (
            "title",
            "artist_id",
            "year",
            "year_sort",
            "movement",
            "medium",
            "dimensions",
            "location",
            "wikimedia_file",
            "description",
            "wikipedia_url",
            "tags",
        )
        self.assertEqual(NEW_PAINTING_IDS, NEW_PAINTING_IDS & self.painting_by_id.keys())
        for painting_id in NEW_PAINTING_IDS:
            row = self.painting_by_id[painting_id]
            for field in fields:
                self.assertTrue(row[field].strip(), f"{painting_id}: {field} is blank")
            self.assertTrue(row["wikipedia_url"].startswith("https://en.wikipedia.org/wiki/"))

    def test_featured_work_references_exist_and_belong_to_artist(self) -> None:
        for artist in self.artists:
            featured = artist["featured_painting_id"].strip()
            if not featured:
                continue
            self.assertIn(featured, self.painting_by_id)
            self.assertEqual(artist["artist_id"], self.painting_by_id[featured]["artist_id"])

    def test_every_csv_uses_crlf_without_mixed_newlines(self) -> None:
        for path in DATA_DIR.glob("*.csv"):
            data = path.read_bytes()
            self.assertTrue(data.endswith(b"\r\n"), f"{path.name} has no final CRLF")
            self.assertEqual(
                data.count(b"\n"),
                data.count(b"\r\n"),
                f"{path.name} contains bare LF line endings",
            )

    def test_image_rows_and_local_thumbnails_match_exactly(self) -> None:
        commons_image_ids = {
            row["painting_id"] for row in self.paintings if row["wikimedia_file"].strip()
        }
        external_image_ids = {
            row["painting_id"]
            for row in self.paintings
            if row["external_image_url"].strip()
        }
        thumbnail_ids = {path.stem for path in THUMBS_DIR.glob("*.jpg")}
        all_painting_ids = {row["painting_id"] for row in self.paintings}

        self.assertEqual(254, len(commons_image_ids))
        self.assertEqual(commons_image_ids, thumbnail_ids)
        self.assertEqual(EXPECTED_EXTERNAL_IMAGE_IDS, external_image_ids)
        self.assertTrue(commons_image_ids.isdisjoint(external_image_ids))
        self.assertEqual(all_painting_ids, commons_image_ids | external_image_ids)

        for painting_id in external_image_ids:
            row = self.painting_by_id[painting_id]
            self.assertTrue(row["external_image_url"].startswith("https://"))
            self.assertTrue(row["image_source_url"].startswith("https://"))

    def test_every_committed_jpg_decodes_as_jpeg(self) -> None:
        jpgs = list(ROOT.rglob("*.jpg"))
        self.assertTrue(jpgs)
        for path in jpgs:
            with self.subTest(path=path.relative_to(ROOT)):
                with Image.open(path) as image:
                    image.load()
                    self.assertEqual("JPEG", image.format)

    def test_new_thumbnails_respect_the_400px_width_bound(self) -> None:
        ids = NEW_PAINTING_IDS | {"i-and-the-village"}
        for painting_id in ids:
            with Image.open(THUMBS_DIR / f"{painting_id}.jpg") as image:
                self.assertLessEqual(image.width, 400, painting_id)
                self.assertEqual("RGB", image.mode, painting_id)


if __name__ == "__main__":
    unittest.main()
