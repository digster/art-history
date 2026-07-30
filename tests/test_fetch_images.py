"""Focused tests for Commons resolution and safe thumbnail installation."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, UnidentifiedImageError


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("fetch_images", ROOT / "tools" / "fetch_images.py")
assert SPEC and SPEC.loader
fetch_images = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch_images)


def encoded_image(format_name: str, mode: str = "RGB") -> bytes:
    """Make deterministic in-memory source bytes without touching the network."""
    buffer = io.BytesIO()
    color = (18, 90, 140, 128) if "A" in mode else (18, 90, 140)
    Image.new(mode, (800, 600), color).save(buffer, format=format_name)
    return buffer.getvalue()


class CommonsPathTests(unittest.TestCase):
    def test_raw_unicode_spaces_and_punctuation_are_safely_encoded(self) -> None:
        url = fetch_images.commons_file_url("Danaë, artist's (study).png", 400)
        self.assertEqual(
            "https://commons.wikimedia.org/wiki/Special:FilePath/"
            "Dana%C3%AB%2C_artist%27s_%28study%29.png?width=400",
            url,
        )

    def test_existing_percent_encoding_is_not_double_encoded(self) -> None:
        raw = fetch_images.commons_file_url("Danaë, study.png", 400)
        encoded = fetch_images.commons_file_url("Dana%C3%AB%2C_study.png", 400)
        self.assertEqual(raw, encoded)

    def test_non_free_wikipedia_upload_is_rejected(self) -> None:
        self.assertIsNone(
            fetch_images.commons_file_from_source(
                "https://upload.wikimedia.org/wikipedia/en/a/ab/Non-free.jpg"
            )
        )
        self.assertEqual(
            "Free_image.jpg",
            fetch_images.commons_file_from_source(
                "https://upload.wikimedia.org/wikipedia/commons/a/ab/Free_image.jpg"
            ),
        )


class ThumbnailTests(unittest.TestCase):
    def test_png_tiff_and_jpeg_inputs_become_bounded_rgb_jpegs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for source_format in ("PNG", "TIFF", "JPEG"):
                with self.subTest(source_format=source_format):
                    dest = Path(directory) / f"{source_format.lower()}.jpg"
                    source_mode = "RGBA" if source_format == "PNG" else "RGB"
                    with mock.patch.object(
                        fetch_images,
                        "_request",
                        return_value=encoded_image(source_format, source_mode),
                    ):
                        fetch_images.download_thumb("Unicode — source.png", str(dest), 400)

                    with Image.open(dest) as image:
                        image.load()
                        self.assertEqual("JPEG", image.format)
                        self.assertEqual("RGB", image.mode)
                        self.assertEqual((400, 300), image.size)
                    self.assertFalse(Path(f"{dest}.part").exists())

    def test_invalid_download_does_not_replace_an_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "work.jpg"
            original = b"previous valid destination"
            dest.write_bytes(original)
            with mock.patch.object(fetch_images, "_request", return_value=b"not an image"):
                with self.assertRaises(UnidentifiedImageError):
                    fetch_images.download_thumb("Broken.png", str(dest), 400)
            self.assertEqual(original, dest.read_bytes())
            self.assertFalse(Path(f"{dest}.part").exists())

    def test_prefilled_file_bypasses_wikipedia_resolution(self) -> None:
        rows = [
            {
                "painting_id": "curated",
                "wikimedia_file": "Édouard's selected work.png",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Wrong_lead",
            }
        ]
        args = SimpleNamespace(limit=0, force=False, width=400)
        report = {"downloaded": 0, "skipped_existing": 0, "copyright": [], "failed": []}

        with tempfile.TemporaryDirectory() as directory:
            with (
                mock.patch.object(fetch_images, "resolve_image_source") as resolve,
                mock.patch.object(fetch_images, "download_thumb") as download,
                mock.patch.object(fetch_images.time, "sleep"),
                mock.patch("builtins.print"),
            ):
                changed = fetch_images.process(
                    rows,
                    "painting_id",
                    "wikimedia_file",
                    directory,
                    "paint",
                    args,
                    report,
                )

        resolve.assert_not_called()
        download.assert_called_once()
        self.assertEqual("Édouard's selected work.png", download.call_args.args[0])
        self.assertFalse(changed)
        self.assertEqual(1, report["downloaded"])

    def test_failed_curated_download_is_not_replaced_by_a_lead_image(self) -> None:
        rows = [
            {
                "painting_id": "curated",
                "wikimedia_file": "Missing.png",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Available_lead",
            }
        ]
        args = SimpleNamespace(limit=0, force=False, width=400)
        report = {"downloaded": 0, "skipped_existing": 0, "copyright": [], "failed": []}

        with tempfile.TemporaryDirectory() as directory:
            with (
                mock.patch.object(fetch_images, "resolve_image_source") as resolve,
                mock.patch.object(fetch_images, "download_thumb", side_effect=OSError("404")),
                mock.patch.object(fetch_images.time, "sleep"),
            ):
                fetch_images.process(
                    rows,
                    "painting_id",
                    "wikimedia_file",
                    directory,
                    "paint",
                    args,
                    report,
                )

        resolve.assert_not_called()
        self.assertEqual(1, len(report["failed"]))

    def test_non_free_resolved_image_is_never_downloaded(self) -> None:
        rows = [
            {
                "painting_id": "copyrighted",
                "wikimedia_file": "",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Copyrighted",
            }
        ]
        args = SimpleNamespace(limit=0, force=False, width=400)
        report = {"downloaded": 0, "skipped_existing": 0, "copyright": [], "failed": []}

        with tempfile.TemporaryDirectory() as directory:
            with (
                mock.patch.object(
                    fetch_images,
                    "resolve_image_source",
                    return_value="https://upload.wikimedia.org/wikipedia/en/a/ab/Fair_use.jpg",
                ),
                mock.patch.object(fetch_images, "download_thumb") as download,
                mock.patch.object(fetch_images.time, "sleep"),
            ):
                fetch_images.process(
                    rows,
                    "painting_id",
                    "wikimedia_file",
                    directory,
                    "paint",
                    args,
                    report,
                )

        download.assert_not_called()
        self.assertEqual(["copyrighted"], report["copyright"])

    def test_external_image_row_skips_commons_resolution(self) -> None:
        rows = [
            {
                "painting_id": "externally-hosted",
                "wikimedia_file": "",
                "external_image_url": "https://museum.example/artwork.jpg",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Artwork",
            }
        ]
        args = SimpleNamespace(limit=0, force=True, width=400)
        report = {
            "downloaded": 0,
            "skipped_existing": 0,
            "skipped_external": 0,
            "copyright": [],
            "failed": [],
        }

        with tempfile.TemporaryDirectory() as directory:
            with (
                mock.patch.object(fetch_images, "resolve_image_source") as resolve,
                mock.patch.object(fetch_images, "download_thumb") as download,
            ):
                changed = fetch_images.process(
                    rows,
                    "painting_id",
                    "wikimedia_file",
                    directory,
                    "paint",
                    args,
                    report,
                )

        resolve.assert_not_called()
        download.assert_not_called()
        self.assertFalse(changed)
        self.assertEqual(1, report["skipped_external"])


if __name__ == "__main__":
    unittest.main()
