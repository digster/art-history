# Learnings

## Keep CSV line endings consistent

PapaParse detects a CSV's newline style from the beginning of the file. Appending
LF-only records to a CRLF file can cause the newly added records to merge during
the browser-side parse, even when command-line CSV readers accept the file.
Normalize line endings after bulk edits and verify the resulting joins in a real
browser.

## Treat a curated Commons filename as authoritative

Wikipedia lead images are useful only as a fallback. They can point to an artist
portrait, a related work, or a non-free upload instead of the exact artwork. When
`wikimedia_file` has been verified manually, download that file directly and do
not silently replace it with another candidate. Keep the Commons description
page available in the UI so users can inspect attribution and license terms.

## Validate image content instead of trusting extensions

Commons sources may be PNG or TIFF even when the repository destination ends in
`.jpg`; older assets can also carry an incorrect suffix. Decode the source,
normalize orientation and colour mode, encode a genuine JPEG to a temporary
file, verify it, and only then atomically replace the destination. Repository
integrity tests should inspect image format signatures, not filenames alone.

## Separate image transport from reuse rights

An exact reproduction can still be useful when it is not reusable. Keep those
files on their original museum, collection, catalogue, or encyclopedia host;
store the direct image URL alongside a human-facing source page, show a rights
notice in the UI, and do not copy the file into the repository. Test both halves
of the pair so a remote image never loses its source context.
