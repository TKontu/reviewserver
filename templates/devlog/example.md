---
{"id": "example-devlog-md", "project": {"name": "tiny-project", "title": "Tiny project: a Markdown-written dev log"},
 "northstar": "../northstar/example.json", "backlog": {"open": 4, "in_progress": 1, "done": 9, "source": "todo.md"}}
---
## 2026-12-10 · R2 · The importer now reads both file formats
tags: infra
TL;DR: CSV and JSON imports share one parser; 3 of 4 sample files load without edits.

The fourth file uses a semicolon as separator. Detecting it is cheap.

| Format | Files | Loaded |
|---|---:|---:|
| CSV | 2 | 1 |
| JSON | 2 | 2 |

Links: [Import review](https://example.org/review/import)
? Detect the separator automatically? [Yes | No, make it a setting | Later]
  Detection guesses wrong on one-column files.

## 2026-12-03 · R1 · First import works end to end
TL;DR: A JSON file goes in, a table comes out.

- Parser and schema check in one module.
- No UI yet.
