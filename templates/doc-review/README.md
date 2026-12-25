# doc-review: document review page template

One self-contained HTML file. It matches the 3D review templates (`../model-review-a/`): same top line, Inter for the UI and text (serif only for captions and the subtitle), the same chrome colours and theme toggle. The reviewer reads the document on "paper" in the middle. Sources and
metadata sit in the left margin. Questions and decisions sit in the right margin, level with the passage
they are about, as in Google Docs comment mode. No framework or build step. The only external requests are the two font stylesheets from jsdelivr (`@fontsource-variable/inter@5`, `@fontsource-variable/source-serif-4@5`), the same as the 3D template. Offline, the page falls back to system fonts and still works.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Preview: `review link review-templates /work/reviewserver/templates`, then open `/doc-review/` on that site.

## Making a page

1. Copy `index.html` into your project's review folder, for example `review/<doc-id>/index.html`.
2. Replace the JSON inside `<script type="application/json" id="review-data">` with your data.
   Alternatively, leave that block empty and put a `review.json` next to the page. The page then
   fetches it, which needs HTTP, not `file://`.
3. Register the folder with `review link <name> <dir>`. That is all.

Generate the JSON from your own pipeline (Python, jq, anything). Do not edit the template part of the
file per project. If the template needs a feature, change it here so that every project gets it.

## JSON schema (`doc-review/1`)

```jsonc
{
  "schema": "doc-review/1",
  "id": "unique-doc-id-v3",          // localStorage key and server page id. Change it when the text changes.
  "title": "…", "subtitle": "…",     // subtitle optional
  "meta": {"Revision": "v3", "Date": "2026-12-10"},  // optional, shown under the title, insertion order
  "options": ["Accept", "Reject", "Revise"],         // default choice set for right-side items
  "blocks": [
    {"id": "p1", "type": "p", "text": "Plain text. No HTML; it is inserted as text."}
    // type: p | h2 | h3 | abstract | quote | li | code | caption
  ],
  "annotations": [
    {
      "id": "a1",                      // unique, stable: answers are keyed by it
      "side": "right",                 // "right" = question/decision bubble, "left" = metadata callout
      "kind": "question",              // right: issue | question | decision | note
                                       // left:  source | measure | citation | id (anything else → "Info")
      "block": "p1",                   // block the anchor lies in (anchors never cross blocks)
      "quote": "exact text in the block",  // anchor by text (preferred) …
      "occurrence": 1,                 // … nth match, default 1
      // "start": 10, "end": 42,       // … or by character offsets [start, end)
      // neither: the whole block
      "title": "Short title",
      "body": "One to three sentences.",
      "status": "open",                // right only: open | decided (initial state from the author)
      "options": ["Yes", "No"],        // right only: overrides the default set; [] = free text only
      "fields": {"Ticket": "X-1"}      // optional key/value rows (mostly for left items), shown in monospace
    }
  ]
}
```

Several annotations may cover the same or overlapping text. The text is split at every anchor boundary,
and a click on shared text cycles through the items on it.

### Optional categories (sentence roles, groups)

Both fields are optional and backward compatible. A page without them renders exactly as before.

```jsonc
"categories": [                         // top level, ordered: the order gives the index number and palette slot
  {"key": "explain", "label": "Explain"},
  {"key": "report",  "label": "Report", "color": "#0077BB"}   // color optional: one hex, used for fill and accent
],
"annotations": [ {"id": "a1", "category": "explain", ...} ]  // annotation field, any side or kind
```

- **Rendering:** the highlight fill takes the category tint, while the kind keeps its underline style
  and glyph. The margin note gets a category-coloured left edge and a small label "`n · Label`".
  The number matches the legend, so the category can still be read when the tints are hard to tell
  apart.
- **Legend:** shown only when `categories` exists, in a slim sticky strip (34 px) directly under the top
  line, as part of the page tools. It holds one row of swatches, "n Label count", and scrolls sideways
  with faded edges instead of wrapping. Clicking a swatch toggles that category: its highlights dim
  and its notes hide. "Show all" appears only while something is filtered. The × hides the strip
  completely. It comes back from the legend icon in the top line (next to the theme toggle, present
  only with categories), from the Review menu, or with the `l` key. The shown or hidden state is stored
  in `localStorage["doc-review:legend"]`; the strip is shown by default, on phones too. The same
  filters are in the Review menu under "Categories".
- **Default palette** (when `color` is missing, assigned in order and repeating after 12): Paul Tol
  "muted" (rose, indigo, sand, green, cyan, wine, teal, olive, purple), plus orange `#EE7733` and blue
  `#0077BB` from Tol "vibrant", plus grey. Each entry is `[fill base, accent light, accent dark]`
  (`PALETTE` in the script). Fills are `color-mix(base 30 %)` in light and `color-mix(accent-dark 30 %)`
  in dark; accents are darkened for light and lightened for dark, so edges stay readable.
- **Unknown key:** an annotation's unknown `category` gets the normal neutral look and a console warning.
- **Rules:** up to 12 categories are supported; beyond that, group them. Colour is never the only cue:
  the kind keeps its underline and glyph, and the category keeps its number and label. A legend lives in
  a hideable strip under the top line, never on the paper.
- Examples: `example-categories.html` (10 categories), `example-dense.html` (150 one-sentence questions with nine hinted options: the layout stress test). It is the same template with different data.

### Optional option hints (what each choice means)

Backward compatible; the stored answer is always the label string, and the export and submit shape are
unchanged.

```jsonc
"options": ["Accept", {"label": "Describe", "hint": "States what something is or how it is set up"}],
"option_hints": {"Describe": "…"},                       // top level: applies by label on every bubble
"categories": [{"key": "explain", "label": "Explain", "hint": "Gives a reason or mechanism"}]
```

- `options` entries (top level or per annotation) may be strings or `{label, hint}`. A per-option hint
  wins over `option_hints[label]`.
- Hints take no space until they are asked for:
  - **Desktop:** hovering or keyboard-focusing an option shows a small tooltip; the hint is also its
    `aria-description`.
  - **Help button:** when a bubble has hints, its kind glyph (for example "?") becomes a help button
    ("What the options mean"). It opens a popover over the bubble listing every option with its hint.
    Esc, an outside click or a second click closes it. It never changes the bubble's height or the layout.
  - **Phone bottom sheet:** the options become a vertical list with the hint as a second line under each label.
  - **Review menu:** an "Option meanings" section lists every hinted label once.
- Category `hint`: the tooltip of the legend swatch, and a second muted line in the Review menu's category list.
- Pages without hints render exactly as before.

### Answers

Answers are kept in `localStorage["doc-review:<id>"]`. **Export** downloads:

```json
{"schema":"doc-review-answers/1","doc_id":"…","exported_at":"…",
 "answers":{"a1":{"title":"…","kind":"question","status":"decided","choice":"Yes","note":"…","at":"…"}}}
```

Choosing an option marks an item decided. A note alone leaves it open.

**Optional review server (iknos-style).** When the page is served over HTTP, it tries
`GET /api/answers/<page>`, where `<page>` is taken from a `/p/<page>` path or else is the document `id`.
A `204`, or a `200` with JSON, means a server is present. From then on, every change is also sent with
`POST /api/submit/<page>` (the export object plus `page_id`). Server answers that are newer than the
local ones are merged in on load. On the static hub the GET returns 404, and the page quietly stays
local-only. That 404 is the only console noise.

## Interaction

- Top line: title, meta, theme toggle, Review menu (see design rules).
- Desktop (≥1241 px): left margin | paper | right margin. Each bubble's top is level with its passage.
  Bubbles stack and are pushed down when they would collide, keeping text order.
- **The selected bubble always sits exactly level with its passage**, however many bubbles there are.
  The others give way above and below it. Those that no longer fit between it and the top or bottom of
  the paper fold into a "+N earlier" / "+N later" stub; clicking the stub opens the nearest folded item.
  The active bubble is never moved to make room.
- **Dense mode** switches on by itself when the bubbles of a column need more than about 1.15× the
  paper's height. Unselected bubbles then fold to one line: glyph, title and status, plus the chosen
  answer if there is one. Pages that fit look exactly as before.
- Mid width (761–1240 px): one right column. Left-side items stay in it with a dashed, transparent look.
- Phone (≤760 px): no margins. Tapping a highlight opens a bottom sheet with every item on that text,
  plus previous/next and Close. No horizontal scroll.
- Hovering a highlight draws a dashed connector and outlines its bubbles. Selecting one draws a solid
  connector in the focus colour.
- Keys: `j`/`n` next, `k`/`p` previous, `1`–`9` choose an option of the open item (they only set; pressing the chosen number again or holding the key changes nothing; clearing is a click on the chosen option; in the note field the keys type normally), `Enter` on a highlight opens it and focuses the first choice,
  `Esc` closes. Highlights are in the tab order. `l` shows or hides the category strip, `m` opens the Review menu (filters, Export, shortcuts). Arrow keys step through items while the menu is open.
- Print: paper only. Highlights get superscript numbers, and all items are listed as numbered notes,
  with status, choice and reviewer note.

## Design rules: keep these

- **The paper dominates.** One centred sheet, Inter at 15/1.6 (headings 600–650 weight), a
  measure of 65–75 characters, generous margins, and a muted background (`#eef0f3`, as in the 3D pages).
- **One minimal top line; tools live in the Review menu.** The 52 px white strip holds the bold title
  (Inter 15/650), a muted meta line (13 px) and two quiet buttons on the right: the theme toggle
  (auto → light → dark) and **Review**. Review shows a save-status dot and the open count. Its menu (a
  popover on desktop, a bottom sheet on a phone) holds the counts, previous/next, the kind filters with
  counts, Export, the save status and the keyboard shortcuts. Don't put chips, counters or buttons
  back in the bar.
- **Bubbles live in the margin, level with their text.** Not in a sidebar list, a separate panel or
  a list at the end.
- **Never overlap; never reorder.** Stacking keeps text order. Only the selected item is pinned to its line.
- **Kinds are told apart by three cues, never colour alone:** a tint (Okabe-Ito based), an underline
  style (issue wavy, question dashed, decision double, note solid, metadata dotted) and a glyph shape
  (square !, circle ?, diamond ✓, square ¶, outlined letters for metadata).
- **Metadata is quieter than questions.** Left callouts have no card, only a thin rule, until selected.
- **Decided items step back.** Their tint is removed and only the underline remains.
- Text comes in as text (`textContent`), never as HTML.
- No requests beyond the two font stylesheets and the optional same-origin `/api/…` probe. It works from
  any path, since nothing is absolute.

## Don't

- Don't add legends, explanation banners, score panels or "how good are these?" boxes above the text.
  If a page needs a caveat, put it in `subtitle` or `meta`.
- Don't put a legend on the paper. The paper holds only document content; the legend lives in the hideable strip under the top line (and in the Review menu).
- Don't add a second navigation list in a sidebar. Prev/next and the margin are the navigation.
- Don't stack several colour bands on one passage or mark whole paragraphs with side bars. Highlight
  only the passage an item is about.
- Don't put a thick left border on inline highlights (it breaks across lines), and don't draw
  connectors for every item at once.
- Don't hide the choices behind a separate inspector; the answer controls are in the bubble.

## Why the embed-write version was good, and what not to repeat

The best version in embed-write was the **FL-02 comment page**
(`service/review_pages_assets/flag_comments.{html,js}`, commit `375e95b`). It was good because:
paper in the centre with comment cards in a margin column, each card absolutely positioned level with
its highlight; a simple collision pass (`top = max(want, previousBottom + gap)`) so cards never
overlapped; a thin connector from the end of the highlight to the card; a single focus state shared by
the highlight and the card (clicking either one focuses both and scrolls the other into view);
answer buttons directly on the card; a one-line sticky status bar; Inter body text; and a
narrow-screen fallback that placed cards after their paragraph.

What made it, and the placement demos, worse:

- The follow-up polish (`fcd7f62`) gave inline highlights a 3 px left border (it renders as a stray
  bar wherever the span breaks) and made the resting connectors dashed but still drew all of them.
- The placement pages (`demo-r313-de12` … `de22`, `placement.html`) never aligned anything to the
  text: suggestions sat in a scrolling sidebar list with "the paragraph directly above". Each version
  added chrome: two legend boxes, then a caveat banner, then several colour bands per sentence and
  paragraph side bars. By de22 the text started a third of the way down the screen, and a sentence
  could carry three tints at once. More explanation took away from the reading.
- Colour was the only cue for the zone and score kinds, and the margin marks did not distinguish
  them by shape.

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
