# Learnings

## Keep CSV line endings consistent

PapaParse detects a CSV's newline style from the beginning of the file. Appending
LF-only records to a CRLF file can cause the newly added records to merge during
the browser-side parse, even when command-line CSV readers accept the file.
Normalize line endings after bulk edits and verify the resulting joins in a real
browser.
