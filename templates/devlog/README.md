# devlog: project dev log (`devlog/2`)

One page that answers four questions for the operator, in this order:

1. **Are we getting closer to the goal?** One north-star line: the goal, the current value against the
   target with the change since the last measurement, a small trend line and the status as a word.
   Breached guardrails and metric-check warnings show under it; method and source sit behind "How measured".
2. **What do you need from me?** Open asks from all entries, collected at the top. Each is answered with
   a choice and an optional note, in the right margin on wide screens and under the question otherwise.
3. **What's blocked or at risk?** One line each, only when there is something.
4. **What changed?** The newest entries (2 by default) open: date and id, one headline sentence of
   outcome, at most 3 points, links to the evidence. Older entries fold to one line. Entries newer than the
   operator's previous visit are marked "new".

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
  "options": ["Yes", "No", "Discuss"], // default choices for asks
  "risks": [{"kind": "blocked", "text": "One line: what, waiting on whom.", "since": "2026-12-09", "entry": "r14"}],
                                       // kind: blocked | risk
  "asks": [],                          // optional asks not tied to an entry (same shape as below, plus "entry")
  "entries": [{
    "id": "r14", "date": "2026-12-14", "ref": "R14",
    "headline": "One sentence on the outcome, not the activity.",
    "points": ["At most three.", "Inline: **bold**, `code`, [label](https://…)."],
    "links": [{"label": "Review page", "href": "https://…"}, {"label": "PR 212", "href": "https://…"}],
    "asks": [{"id": "stale", "title": "Question?", "body": "One line of context.",
              "options": ["A", "B", {"label": "C", "hint": "tooltip"}], "status": "open"}]   // "decided" hides it
  }]
}
```

Written by mkdevlog: `northstar` (embedded, upgraded to northstar/2) and `northstar_checks` (warnings).

**Changed from `devlog/1`** (schema bumped): `title` + `tldr` + `body` became `headline` + `points`;
`backlog`, `tags`, `option_hints`, `kind`, paragraph comments, figures and tables are gone; `risks`,
top-level `asks` and `unfolded` are new. `mkdevlog.py` still reads devlog/1: `title` (or the first sentence
of `tldr`) becomes the headline, the TL;DR and list items become points (first 3), and the rest is dropped.

### Markdown input

```
---
{"id": "myproj-devlog", "project": {"name": "myproj"}, "northstar": "docs/metrics/north-star.json"}
---
! Blocked: one line.                         (before the first entry; "! Risk: …" for a risk)
## 2026-12-14 · R14 · One sentence on the outcome.
- a point
Links: [Review page](https://…), [PR 212](https://…)
? Question? [Option A | Option B | Later]
  Optional context line.
```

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

- Sans only (Inter), tabular figures for numbers; the front page's colours. No pills, badges, icons or
  coloured boxes; status is a word, colour only repeats it.
- Nothing on the page that does not answer one of the four questions. Source paths, method and guardrails
  within their limits go behind "How measured".
- Text is inserted as text; the only markup is the inline set above (links: http(s), relative and `#`).

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and a line under the asks says so. With the meta tag it makes no `/api` request at all. "CLI preview" (header button) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
