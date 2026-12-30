# devlog: project dev log (`devlog/2`)

One page that answers four questions for the operator, in this order:

1. **Are we getting closer to the goal?** The north-star block: the goal, a facts list (current, target,
   change since the last measurement, baseline) and a chart with labelled axes, the target, the baseline
   and the expected path from baseline to target; the status as a word with its reason.
   Breached guardrails and metric-check warnings show under it; method and source sit behind "How measured".
2. **What do you need from me?** Open asks from all entries, collected at the top. Each is answered with
   a choice and an optional note, in the right margin on wide screens and under the question otherwise.
3. **What's blocked or at risk?** One line each, only when there is something.
4. **What changed?** The newest entries (2 by default) open: date and id, one headline sentence of
   outcome, at most 3 points, **up to 2 figures** (plots, renders, screenshots) and links to the evidence.
   Older entries fold to one line. Entries newer than the operator's previous visit are marked "new".

Same type and colours as the templates front page (`../index.html`): Inter, 52 px top line, paper on a
light background, dark mode from the system setting.

```
index.html           the template (one file; invented example data inside)
mkdevlog.py          devlog/2 or devlog/1 JSON, or Markdown -> page (Python 3.8+, no dependencies)
devlog.example.json  the example data as a file
example.md           the Markdown input form
../northstar/        the north-star schema (northstar/2), its rules and validator
```

## Making a page

```bash
python3 mkdevlog.py devlog.json -o review/devlog/index.html     # or devlog.md; --check to validate only
review link myproj-log review/devlog --kind log
```

`mkdevlog.py` checks the log, reads a north star given as a path, runs `../northstar/validate.py` on it and
embeds it together with its warnings. Warnings on the log itself (activity headlines, long points, more
than 3 points) are printed, not shown on the page.

## Schema (`devlog/2`)

```jsonc
{
  "schema": "devlog/2",
  "id": "myproj-devlog",               // answers page id and localStorage key: keep it stable
  "project": {"name": "myproj", "title": "…", "updated": "2026-12-14", "links": [{"label": "Repository", "href": "…"}]},
  "northstar": "docs/metrics/north-star.json",   // northstar/2 object, or a path to one
  "unfolded": 2,                       // newest entries shown open; the rest fold
  "earlier_max": 5,                    // folded one-line entries shown before "N older entries"
  "options": ["Yes", "No", "Discuss"], // default choices for asks
  "risks": [{"kind": "blocked", "text": "One line: what, waiting on whom.", "since": "2026-12-09", "entry": "r14"}],
                                       // kind: blocked | risk
  "asks": [],                          // optional asks not tied to an entry (same shape as below, plus "entry")
  "entries": [{
    "id": "r14", "date": "2026-12-14", "ref": "R14",
    "headline": "One sentence on the outcome, not the activity.",
    "points": ["At most three.", "Inline: **bold**, `code`, [label](https://…)."],
    "figures": [{"src": "figs/r14-result.png", "alt": "What the image shows", "caption": "One or two sentences.",
                 "width": 360}],       // at most 2 (two sit side by side); width: optional max display px
    "links": [{"label": "Review page", "href": "https://…"}, {"label": "PR 212", "href": "https://…"}],
    "asks": [{"id": "stale", "title": "Question?", "body": "One line of context.",
              "options": ["A", "B", {"label": "C", "hint": "tooltip"}], "status": "open"}]   // "decided" hides it
  }]
}
```

Written by mkdevlog: `northstar` (embedded, upgraded to northstar/2) and `northstar_checks` (warnings).

**Changed from `devlog/1`** (schema bumped): `title` + `tldr` + `body` became `headline` + `points`;
`backlog`, `tags`, `option_hints`, `kind`, paragraph comments and tables are gone; figures stay (as
`figures` on an entry, at most 2); `risks`, top-level `asks`, `unfolded` and `earlier_max` are new. `mkdevlog.py` still reads devlog/1: `title` (or the first sentence
of `tldr`) becomes the headline, the TL;DR and list items become points (first 3), and the rest is dropped.

### Markdown input

```
---
{"id": "myproj-devlog", "project": {"name": "myproj"}, "northstar": "docs/metrics/north-star.json"}
---
! Blocked: one line.                         (before the first entry; "! Risk: …" for a risk)
## 2026-12-14 · R14 · One sentence on the outcome.
- a point
![Caption under the figure](figs/r14-result.png)
Links: [Review page](https://…), [PR 212](https://…)
? Question? [Option A | Option B | Later]
  Optional context line.
```

## Figures

Entries carry figures; a dev log without them is only half a record. At most 2 per entry, shown in open
entries after the points: one at full paper width, or two side by side (stacked on the phone). The
caption sits under each in the serif (the one place the page uses it); click opens the full-size image,
Esc closes it. Folded and archived entries show none.

- Plots need labelled axes with units, and the context to read them (target, baseline, before/after).
  Draw an SVG at the size it is shown (about 360 px wide for one of a pair, 760 alone) so labels land
  at 11–12 px; figures are never scaled up past their natural size; never put `var()` inside SVG attributes (Firefox ignores it).
- Renders and screenshots: crop to what the entry is about; `alt` says what the image shows.
- `mkdevlog.py` warns about a missing file, missing alt text or more than 2 figures.
- More results than two figures carry: put them on a `../report/` page (KPI tables, 2D/3D figures) and
  link it from the entry.

## Long logs

The page stays short however long the log gets: open asks capped at 5 ("+N more"; answered ones collapse
to one line), risks at 3, evidence links at 3 per entry, and `earlier_max` (default 5) folded entries. Past
that, older entries expand in place, or, past 20, go to `archive.html`, which `mkdevlog.py -o` writes next
to the page (same style, month headings, one line per entry). `mkdevlog.py` warns at more than 50 entries
and at risks not updated for 30 days.

## Answers

Kept in `localStorage["devlog:<id>"]`. On the review hub the page also probes `GET /api/answers/<id>` and
sends every change with `POST /api/submit/<id>`; read them with `review answers NAME <id>`. **Export
answers** in the top line downloads the same object:

```json
{"schema": "devlog-answers/1", "devlog_id": "…", "exported_at": "…", "comments": {},
 "answers": {"a:r14:stale": {"entry": "r14", "ask": "stale", "title": "…", "status": "decided",
                             "choice": "Flag separately", "note": "…", "at": "…"}}}
```

Keys are `a:<entry id>:<ask id>` (`a:_:<ask id>` for top-level asks), as in devlog/1.

## Design rules

- Inter throughout, tabular figures for numbers; the serif only for figure captions. The front page's colours. No pills, badges, icons or
  coloured boxes; status is a word, colour only repeats it.
- Nothing on the page that does not answer one of the four questions. Source paths, method and guardrails
  within their limits go behind "How measured".
- Text is inserted as text; the only markup is the inline set above (links: http(s), relative and `#`).

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and a line under the asks says so. With the meta tag it makes no `/api` request at all. "CLI preview" (header button) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
