# devlog: project development log template (`devlog/1`)

A reverse-chronological development log with the project's north star at the top, in the doc-review
family: the same 52 px top line, Inter and Source Serif 4, colours, theme toggle, margin bubbles,
dense mode, phone bottom sheet and Review menu as `../doc-review/`. The operator can comment on any
entry or paragraph and answer each entry's asks in the right margin.

```
index.html          the template (one file; example data inside, invented)
mkdevlog.py         devlog/1 JSON or Markdown → page (Python 3.8+, no dependencies)
devlog.example.json the example data as a file
example.md          the Markdown input form
figs/               example figure
../northstar/       the north-star schema (northstar/1) and its validator
```

Preview: `review link review-templates /work/reviewserver/templates`, then open `/devlog/`.

## Making a page

```bash
python3 mkdevlog.py devlog.json -o review/devlog/index.html     # or devlog.md
review link myproj-log review/devlog --kind log
```

`mkdevlog.py` checks the input (and the north star with `../northstar/validate.py`), embeds a north star
given as a path, and writes the page. Or copy `index.html`, replace the JSON in
`<script id="devlog-data">` (or leave it empty and put `devlog.json` next to the page). Generate the JSON
from your own pipeline; do not edit the template part per project.

## JSON schema (`devlog/1`)

```jsonc
{
  "schema": "devlog/1",
  "id": "myproj-devlog",            // localStorage key and answers page id: keep it stable
  "project": {"name": "myproj", "title": "…", "summary": "…", "updated": "2026-12-14",
              "links": [{"label": "Repository", "href": "https://…"}]},
  "northstar": "docs/metrics/north-star.json",   // a northstar/1 object, or a path to one
  "backlog": {                      // four disjoint counts; give the ones you have
    "open": 38, "in_progress": 6, "blocked": 3, "done": 121,
    "source": "todo.md", "as_of": "2026-12-14", "period": "rounds", "note": "optional",
    "history": [{"date": "2026-12-08", "added": 5, "closed": 9}]   // optional, oldest first
  },
  "tags": [{"key": "eval", "label": "Evaluation"}],   // optional labels for entry tags
  "options": ["Yes", "No", "Later"],                  // default choices for asks
  "option_hints": {"Later": "…"},                     // optional, as in doc-review
  "entries": [{
    "id": "r14", "date": "2026-12-14", "kind": "round", "ref": "R14",
    "title": "Headline that states the finding",
    "tldr": "One or two sentences. Shown first.",
    "tags": ["eval"],
    "body": [
      {"type": "p", "text": "Paragraph. Inline: **bold**, *italic*, `code`, [label](https://…)."},
      {"type": "h3" | "li" | "quote" | "code", "text": "…"},
      {"type": "figure", "src": "figs/x.svg", "alt": "…", "caption": "…"},
      {"type": "table", "caption": "…", "columns": ["A", "B"], "align": ["left", "right"], "rows": [["1", "2"]]}
    ],
    "links": [{"label": "Review page", "href": "https://…"}],
    "asks": [{"id": "q1", "title": "Question for the operator?", "body": "Context.",
              "options": ["A", {"label": "B", "hint": "what B means"}], "kind": "question" | "decision",
              "status": "open" | "decided"}]
  }]
}
```

Entries are sorted newest first by date. Text is inserted as text; the only markup is the inline set above
(links: http(s), relative and `#` only).

### Markdown input

A JSON front matter (or flat `key: value` lines, `project.name: x`) between `---` lines, then one
`## date · ref · headline` per entry with `tags:`, `TL;DR:`, paragraphs, `- ` items, `### ` subheads,
`![caption](src)`, Markdown tables, `Links: [a](…), [b](…)` and asks as
`? Question? [Option A | Option B]` with an optional indented context line. See `example.md`.

## Answers and comments

Kept in `localStorage["devlog:<id>"]`. When served by the review hub, the page probes
`GET /api/answers/<id>`; a 204 or JSON means the shared answers backend is there, and every change is also
sent with `POST /api/submit/<id>` (newer server answers are merged in on load). Read them with
`review answers NAME <id>`. **Export** in the Review menu downloads the same object:

```json
{"schema": "devlog-answers/1", "devlog_id": "…", "exported_at": "…",
 "answers":  {"a:r14:freshness": {"entry": "r14", "ask": "freshness", "title": "…", "status": "decided",
                                 "choice": "Separate flag", "note": "…", "at": "…"}},
 "comments": {"r14.2": {"entry": "r14", "block": "r14.2", "excerpt": "…", "note": "…", "at": "…"}}}
```

Block ids are `<entry id>.<index in body>` (or the block's own `id`), and `<entry id>.tldr`. Keep the body
order stable for entries that already have comments.

## Layout and interaction

- **Paper:** kicker, title, summary and meta; the **north-star card** (big current value against the
  target, a bar with target and baseline marks, a sparkline of the history with the target dashed,
  slices, the basis line with who measured it and the confidence, a status chip with text, shape and
  colour); the **backlog strip** (counts, a stacked bar, added and closed per period); then the
  **entries**: date line (date, ref, kind, tags), headline, TL;DR, body, review links, and "Asks for the
  operator" as question highlights.
- **Right margin:** ask bubbles (choices plus a note, as in doc-review) and comment bubbles, level with
  their text, stacked without overlap; the selected one is pinned to its line; dense mode folds them.
- **Comments:** a comment button appears in the paper's right gutter when hovering any paragraph,
  list item, figure, table or TL;DR; a commented block keeps a tinted background and a filled button.
  `c` comments on the entry in view. On a phone, tap a paragraph.
- **Left margin (≥ 1241 px):** a contents rail by month and date with a count of unanswered asks; it
  follows the scroll. Narrower: the Contents button in the top line.
- **Review menu:** counts, previous/next, **unanswered asks** (click to jump), **tag filters**,
  Asks/Comments filters, Export, save status, keys.
- **Phone (≤ 760 px):** no margins; asks and comments open in the bottom sheet.
- Keys: `j`/`k` next/previous ask or comment, `1`–`9` choose, `c` comment, `t` contents, `m` menu, `Esc`.

Keep the doc-review design rules: one minimal top line, tools in the Review menu, bubbles in the margin,
colour never the only cue, text inserted as text.
