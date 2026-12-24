# compare: decide between alternatives

One self-contained HTML file for choosing between **2–4 alternatives** (designs, approaches, models,
vendors, wordings) against criteria, ending in **one recorded decision**. Same family as `../doc-review/`:
the 52 px top line with one **Review** menu, Inter for the UI and text (serif only for figure captions), the same
colours, dark palette, theme toggle (stored under the shared `doc-review:theme` key), margin bubbles and
phone bottom sheets. No framework, no build step. The only external requests are the two
`@fontsource-variable` stylesheets from jsdelivr; offline the page uses system fonts.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Preview: open `/compare/` on the hub site that serves `templates/`.

## Page layout

On paper, top to bottom:

1. **Question and context**: the question as the title, one short context paragraph and the meta line.
   Longer material goes in a closed **Background** fold.
2. **Alternatives**: one column per alternative (2–4) with a letter badge, title, a one-paragraph summary,
   an optional image with a caption, and key facts. Each card has a quiet **Comment** button.
3. **Criteria matrix**: one row per criterion (grouped when `group` is set), with the weight under the
   label. A cell holds the value and its unit (or a short text), an optional pass/warn/fail chip
   (✓ / ! / ✕ glyph plus tint) and an optional 1–5 rating as dots. The best value per row is marked
   **◆ BEST**, in bold weight on a faint fill, never by colour alone. With weights, the footer shows the live
   **weighted score** per alternative.
4. **Decision**: choose an alternative, **None of these** or **Need more info**, write a rationale and
   set a confidence (low, medium or high). The chosen alternative is highlighted everywhere: its card gets a
   green outline and a "✓ Chosen" label, its matrix column is outlined, and the other cards step back.
   The optional model recommendation sits below, hidden until **Show recommendation** is pressed.

Comments live in the right margin (≥1100 px), level with the cell, row or card they belong to, as in
doc-review. They never overlap, the selected bubble sits level with its anchor, and a connector joins
them. Author notes (`note` on a cell, criterion or alternative) appear there as dashed bubbles and as a
¶ mark on the anchor. A ✎ mark shows where you have commented.

## Making a page

1. Copy `index.html` (and any images) into your review folder.
2. Replace the JSON in `<script type="application/json" id="review-data">`, or leave the block empty and put
   `review.json` next to the page (fetching needs HTTP).
3. `review link <name> <dir>`.

Don't edit the template part per project; add features here so every page gets them.

```python
import json, pathlib
tpl = pathlib.Path("templates/compare/index.html").read_text()
data = {
    "schema": "compare/1", "id": "sync-approach-r1", "title": "Sync approach for the field app",
    "question": "How should the field app sync with the server?",
    "context": "Crews work offline for up to two days; edits conflict on about 3 % of records.",
    "alternatives": [{"key": k, "title": t, "summary": s} for k, t, s in alts],
    "criteria": [{"key": c, "label": l, "unit": u, "better": b, "weight": w,
                  "cells": {k: {"value": v, "rating": r} for k, v, r in cells[c]}}
                 for c, l, u, b, w in crits],
}
blob = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")   # safe inside <script>
start = tpl.index('id="review-data">') + len('id="review-data">')
end = tpl.index("</script>", start)
out = pathlib.Path("review/sync-approach-r1/index.html"); out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(tpl[:start] + "\n" + blob + "\n" + tpl[end:])
```

## Schema `compare/1`

```jsonc
{
  "schema": "compare/1",
  "id": "page-id-r1",                 // localStorage key and server page id; keep it stable across regenerations
  "previous_ids": ["page-id-r0"],     // optional: carry answers from an older id in this browser
  "title": "…", "subtitle": "…",      // top line
  "meta": {"Owner": "…", "Date": "…"},// optional, top line and under the question
  "question": "Which … should we use?",  // the paper's title (falls back to title)
  "context": "One short paragraph.",
  "background": ["paragraph", "…"],   // optional, in a closed fold
  "scoring": "score",                 // reviewer input per criterion: "score" (1–5 per cell, default),
                                      //   "pick" (which alternative is better, per row) or "none"
  "score_scale": {"min": 1, "max": 5, "labels": {"1": "Poor", "5": "Excellent"}},  // labels = option hints
  "decision_prompt": "…",             // optional sentence above the decision buttons
  "alternatives": [                   // 2–4; extra ones are ignored
    {"key": "a",                      // stable, no ":"; answers are keyed by it
     "letter": "A",                   // optional, default A–D in order
     "title": "…", "summary": "One paragraph.",
     "image": {"src": "figs/a.svg", "alt": "…", "caption": "…"},   // optional, relative path
     "facts": {"Bearings": "6312 + NU 312"},                       // optional key facts, in order
     "note": "…"}                     // optional author note (margin bubble)
  ],
  "criteria": [
    {"key": "life",                   // stable, no ":"
     "label": "Bearing life, L10", "sub": "how it was measured",   // sub optional
     "group": "Function",             // optional; consecutive rows with the same group get a header
     "unit": "h",                     // default unit for the row's values
     "better": "higher",              // "higher" | "lower" (from numeric values) | "none" (from ratings)
     "weight": 25,                    // optional; see weighted score
     "note": "…",                     // optional author note on the row
     "cells": {
       "a": {"value": 41000,          // number (formatted, thin-space grouping from 10 000) …
             "text": "…",             // … or a short text instead of value
             "unit": "h",             // optional override
             "chip": "pass",          // optional: pass | warn | fail; "chip_label" overrides the word
             "rating": 4,             // optional author rating on the score scale
             "note": "…"}             // optional author note (margin bubble, ¶ mark)
     }}
  ],
  "recommendation": {                 // optional; hidden until asked for
    "alternative": "a", "confidence": "medium", "by": "Model", "text": "…"}
}
```

### Best value per row

- `better: "higher"` or `"lower"`: the extreme numeric `value` wins. Ties all get the mark. When every
  value is equal, or fewer than two cells have numbers, nothing is marked.
- `better: "none"`, or no numeric values: the highest author `rating` wins, with the same tie rules.

### Weighted score, ties and missing values

Shown only when at least one criterion has a `weight`. Criteria without a weight then count as weight 1.

- A cell's score is **your score** if you gave one, otherwise the author's `rating`.
- Total = Σ(weight × score) / Σ(weight) over the criteria **that have a score for that alternative**, on the
  same 1–5 scale.
- **Missing values** are left out of that alternative's total (numerator and denominator), never counted as 0.
  The footer then says "* 86 % of weight scored", and the export lists the missing criterion keys.
- **Ties**: totals are compared rounded to two decimals. Equal leaders are all marked "◆ TIED HIGHEST";
  a single leader is marked "◆ HIGHEST". The score informs the decision but never makes it.
- In `pick` mode, picks don't change the totals; they are exported per row.

## Reviewer interaction

- Click (or Enter on) a **cell** to open its bubble: in `score` mode, a 1–5 score (labels as tooltips), and a
  comment. Your score replaces the dots with a "You 4" tag.
- Click a **criterion** label to open the row bubble: in `pick` mode, "Which is better here?" (each
  alternative or Tie), and a comment.
- **Comment** on a card for a comment on the whole alternative.
- **Decision** section: one choice (click again to clear), rationale, confidence.
- **Show recommendation** reveals the model's suggestion. The first opening is recorded with
  `seen_before_decision`, so anchored decisions can be told apart. It stays recorded if you hide it again.

### Keys

| | |
|---|---|
| `j` / `k` | next / previous anchor (cards, then each row and its cells) |
| `Enter` | open the focused cell, row or card |
| `1`–`9` | score the open cell, or pick for the open row (only sets; click the chosen option to clear) |
| `c` | focus the comment of the open item |
| `d` | go to the decision |
| `m` | Review menu (counts, previous/next, go to decision, Export, save status, keys) |
| `Esc` | leave a text field, close the menu, or deselect |

## Phone (≤760 px) and tablet

- The alternatives become **swipeable cards** (scroll snap inside the section, never the page). A sticky
  **switcher** under the top line shows A/B/C. It follows the swipe, and tapping it scrolls to that card.
  The chosen alternative gets a ✓ in it.
- The matrix becomes a list: **One** shows each criterion for the alternative in the switcher; **Compare two**
  shows two side by side, with a "vs" picker. The choice is remembered (`compare:phone`).
- Bubbles open in a bottom sheet with previous/next and Close. There is no horizontal page scroll.
- Between 761 and 1099 px the full table shows and bubbles use the same bottom sheet.

## Answers

Kept in `localStorage["compare:<id>"]`. **Export** (Review menu) downloads `<id>-compare-answers.json`:

```jsonc
{"schema": "compare-answers/1", "page_id": "…", "template": "compare", "template_version": "1.0.0",
 "saved_at": "2026-…Z",
 "answers": {
   "source_schema": "compare/1", "question": "…",
   "decision": {"choice": "a",            // alternative key | "none" | "more_info" | null
                "label": "…", "rationale": "…", "confidence": "medium", "at": "…"},
   "recommendation": {"present": true, "alternative": "a", "seen": true, "seen_at": "…",
                      "seen_before_decision": true, "decision_when_seen": null, "decision_matches": true},
                                          // {"present": false} when the page has none
   "scoring": "score",
   "scores": {"life": {"c": 2}},          // criterion -> alternative -> your score
   "picks": {"life": "b"},                // criterion -> alternative key | "tie"
   "comments": {"cell:thermal:b": {"target": "cell", "alternative": "b", "criterion": "thermal",
                                    "text": "…", "at": "…"}},   // keys: alt:<a>, crit:<c>, cell:<c>:<a>
   "totals": {"a": {"total": 4.091, "coverage": 1, "missing": [], "lead": "top"}},  // null without weights
   "weights": {"life": 25}}}
```

**Review server.** Over HTTP the page probes `GET /api/answers/<page>` (`<page>` from a `/p/<page>` path,
else `id`). A `204`, or a `200` with JSON, means a server is there. Answers given before the probe returned are
flushed, and every change is then sent (debounced) with `POST /api/submit/<page>` and the export envelope. A
stored `compare-answers/1` envelope with a newer `saved_at` than the browser's replaces the local state.
Without a server the GET is a 404 and the page stays local-only.

## Design rules

Do:
- Keep the paper calm: question, alternatives, matrix, decision, in that order. Context short; the rest in
  Background.
- Give every cell a unit and, where a limit exists, a chip. Put the limit in the criterion `sub`.
- Mark the best value with the ◆ glyph and weight; chips carry ✓ ! ✕. Colour is never the only cue.
- Put explanations of single numbers in cell `note`s (margin bubbles), not in the cells.
- Keep the recommendation hidden by default and record when it was seen.
- Keep alternative and criterion keys stable so regenerated pages keep their answers.

Don't:
- Don't add a score panel, ranking banner or "winner" box above the alternatives. The weighted score belongs
  in the matrix footer and is advisory.
- Don't put a legend, toolbar or counters on the paper or in the top line; tools live in the Review menu.
- Don't show the recommendation next to the decision buttons by default.
- Don't use more than four alternatives or long prose in cells; split the decision instead.
- Don't let the table scroll the page sideways on phones; use the list views.

## Limitations

- At most 4 alternatives; number keys reach only the first 9 options (in `pick` mode, 3 alternatives + Tie fit).
- One scoring mode per page (`score` or `pick`), set by the data.
- Comments are one free-text note per anchor, not threads.
- The category legend strip of doc-review is not used; criterion `group` headers play that role.
- Images are shown on a light figure background in both themes.

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
