# doc-review: document review page template

One self-contained HTML file. It matches the 3D review templates (`../model-review-a/`): same top line, Inter for the UI and Source Serif 4 for the text, the same chrome colours and theme toggle. The reviewer reads the document on "paper" in the middle. Sources and
metadata sit in the left margin. Questions and decisions sit in the right margin, level with the passage
they are about, as in Google Docs comment mode. No framework or build step. The only external requests are the two font stylesheets from jsdelivr (`@fontsource-variable/inter@5`, `@fontsource-variable/source-serif-4@5`), the same as the 3D template. Offline, the page falls back to system fonts and still works.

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
  Bubbles stack and are pushed down when they would collide. The selected bubble sits exactly level
  with its passage; the bubbles above move up and those below move down.
- Mid width (761–1240 px): one right column. Left-side items stay in it with a dashed, transparent look.
- Phone (≤760 px): no margins. Tapping a highlight opens a bottom sheet with every item on that text,
  plus previous/next and Close. No horizontal scroll.
- Hovering a highlight draws a dashed connector and outlines its bubbles. Selecting one draws a solid
  connector in the focus colour.
- Keys: `j`/`n` next, `k`/`p` previous, `Enter` on a highlight opens it and focuses the first choice,
  `Esc` closes. Highlights are in the tab order. `m` opens the Review menu (filters, Export, shortcuts). Arrow keys step through items while the menu is open.
- Print: paper only. Highlights get superscript numbers, and all items are listed as numbered notes,
  with status, choice and reviewer note.

## Design rules: keep these

- **The paper dominates.** One centred sheet, Source Serif 4 at 18.5/1.6 (headings 600–650 weight), a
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
answer buttons directly on the card; a one-line sticky status bar; serif body text; and a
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
