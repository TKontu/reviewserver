---
{"id": "example-devlog-md", "project": {"name": "tiny-importer", "title": "Tiny importer"}, "northstar": "../northstar/example.json"}
---
! Blocked: sample files from the second customer have not arrived.
## 2026-12-10 · R2 · Three of four customer files now import without manual edits.
- CSV and JSON share one parser.
- The fourth file uses a semicolon separator.
![Rows imported per customer file](figs/northstar-runs.svg)
Links: [Import review](https://example.org/review/import), [PR 14](https://example.org/importer/pull/14)
? Detect the separator automatically? [Yes | No, make it a setting | Later]
  Detection guesses wrong on one-column files.

## 2026-12-03 · R1 · The first customer file imports end to end.
- No UI yet.
