# image-review: image review page template

One self-contained HTML file in the doc-review family: the same 52 px top line, Inter for the UI and
serif (Source Serif 4) only for captions, the same colours, dark palette, theme toggle (`doc-review:theme`), category
legend strip, option hints, Review menu and answers contract. The image is the "paper": it sits centred
on a sheet with a figure title and caption. Comments are **pinned to points or regions on the image**
and their bubbles sit in the right margin, level with the pin. Metadata (source, scale, file,
revision) sits in the left margin. No framework or build step; the only external requests are the two
font stylesheets from jsdelivr, with system fallbacks offline.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Files: `index.html` (template + example data), `figs/` (example figures, invented), `mkimagereview.py`
(fills the data block).

## Making a page

1. Copy `index.html` into your review folder, with the images next to it (paths are relative to the page).
2. Replace the JSON in `<script type="application/json" id="review-data">`, or empty that block and put
   `review.json` next to the page (needs HTTP). Or: `python3 mkimagereview.py review.json out/index.html`.
3. `review link <name> <dir>`.

Do not edit the template part per project; add features here so that every project gets them.

## JSON schema (`image-review/1`)

```jsonc
{
  "schema": "image-review/1",
  "id": "unique-page-id-r2",            // localStorage key and server page id; change it when the images change
  "title": "…", "subtitle": "…",        // subtitle optional
  "meta": {"Revision": "r2", "Date": "2026-12-12"},     // optional, muted line in the top bar
  "options": ["Accept", "Reject", "Revise"],            // default choice set for right-side pins
  "option_hints": {"Accept": "…"},                      // optional, as doc-review
  "categories": [{"key": "fit", "label": "Fit and tolerance", "hint": "…", "color": "#0077BB"}],  // optional, as doc-review
  "images": [
    {
      "id": "housing",                  // stable; also the URL hash (#housing)
      "src": "figs/housing-rev-b.svg",  // SVG, PNG, JPG, WebP; SVG stays sharp at any zoom
      "width": 1400, "height": 900,     // intrinsic size (pixels or viewBox units); read from the file if missing
      "mat": "white",                   // sheet behind the image: white (default, stays white in dark theme) | neutral | dark
      "title": "Controller housing, rev A → rev B",
      "caption": "Plain text under the image, prefixed with 'Figure n.'",
      "alt": "Text alternative for screen readers",
      "label": "Rev B",                 // optional: name of this image in compare mode ("After" by default)
      "compare_with": {"src": "figs/housing-rev-a.svg", "label": "Rev A", "alt": "…"}  // optional: the "before"; same size and framing
    }
  ],
  "pins": [
    {
      "id": "h-screw",                  // unique, stable: answers are keyed by it
      "image": "housing",               // image id (default: the first image)
      "side": "right",                  // right = question/decision bubble, left = metadata
      "kind": "issue",                  // right: issue | question | decision | note
                                        // left:  source | measure | scale | file | revision | citation | id (else "Info")
      "category": "mfg",                // optional
      // the anchor, all coordinates normalised 0–1 from the top-left of the image:
      "x": 0.556, "y": 0.68,            // a point …
      // "rect": [x, y, w, h],          // … or a rectangle (marker at its top-left corner) …
      // "polygon": [[x,y], [x,y], …],  // … or a region (marker at its topmost vertex) …
      // none of them: unanchored, left side only: an image-level note at the top of the left margin
      "title": "Short title",
      "body": "One to three sentences.",
      "status": "open",                 // right only: open | decided (author's initial state)
      "options": ["Yes", {"label": "No", "hint": "…"}],   // right only: overrides the default set; [] = note only
      "fields": {"File": "MB-04_revC.step"}               // optional key/value rows, monospace
    }
  ]
}
```

Right-side pins are numbered per image in data order (1, 2, 3 …). Anchored left pins show their kind
glyph. The reviewer's own pins are numbered R1, R2 … Markers keep three cues, never colour alone: the
kind's shape (issue square, question circle, decision diamond, note tab-square, metadata outlined), the
number, and the category or kind colour. Regions use the kind's stroke style (question dashed,
metadata dotted).

## Answers

Kept in `localStorage["image-review:<id>"]`. **Export** (Review menu) downloads, and the server submit
sends, the same envelope:

```json
{"schema": "image-review-answers/1", "page_id": "…", "template": "image-review", "template_version": "1.0.0",
 "saved_at": "…",
 "answers": {
   "h-screw": {"image": "housing", "title": "…", "kind": "issue", "category": "mfg",
               "status": "decided", "choice": "Reject", "note": "…", "at": "…"},
   "r-m1x2y3abc": {"origin": "reviewer", "image": "housing", "x": 0.2, "y": 0.2,
                   "note": "Reviewer's own comment", "created": "…", "at": "…"}
 }}
```

Every right-side author pin is listed, answered or not. Reviewer pins are stored in the same map with
`origin: "reviewer"` and their coordinates. Choosing an option marks a pin decided; a note alone leaves
it open.

**Optional answers backend.** Over HTTP the page probes `GET /api/answers/<page>` (`<page>` from a
`/p/<page>` path, else the data `id`). `204`, or `200` with JSON, means a server is there: local
answers are flushed at once and every change is sent with `POST /api/submit/<page>`. Stored answers
that are newer than the local ones are merged in on load (including reviewer pins). Otherwise the page
stays local-only; the 404 is the only console noise.

## Interaction

- **Layout:** desktop (≥ 1241 px) left margin | sheet | right margin. Each bubble's top is level with
  its pin, bubbles never overlap and keep top-to-bottom order; the selected bubble stays exactly level
  and others fold into "+N earlier / later" stubs; dense mode folds bubbles to one line when a column
  needs more than 1.15× the sheet height (all as doc-review). Mid width (761–1240): one right column;
  left items join it with a dashed look. Phone (≤ 760): the image fills the width, tapping a pin opens
  a bottom sheet (with previous/next), image-level metadata is listed under the caption.
- **Linking:** hovering a pin outlines its bubble and draws a dashed connector; hovering a bubble
  enlarges its pin. Selecting either draws a solid connector in the focus colour. Selecting a bubble
  whose pin is outside the zoomed view re-centres the view on it.
- **Zoom and pan:** wheel or trackpad pinch zooms about the cursor, touch pinch, drag to pan when
  zoomed, double-click or double-tap toggles 2.5× and fit. Tools under the image: zoom out, level,
  zoom in, Fit, 100 % (one image pixel per CSS pixel). Pins keep their size at any zoom. At fit, a
  vertical swipe on the image still scrolls the page on phones.
- **Your own pins:** click the image (long-press on touch), or press **Comment** / `c` for the centre of
  the view, type, then **Add comment** (Ctrl/⌘+Enter). Clicking elsewhere on the image moves the
  new pin; arrow keys nudge it when it has focus. Clicking the image while a pin is selected only
  deselects. Saved comments stay editable and have a Delete link.
- **Several images:** filmstrip under the caption (with open counts), ‹ › in the figure header, or ← →.
  `j`/`k` walk through every pin across all images.
- **Compare** (images with `compare_with`): **Slider** shows before on the left and after on the right
  of a draggable divider (keyboard: arrows, Home, End); **Side by side** shows both with zoom and pan
  linked. Pins always belong to the "after" image; in slider mode they dim while "before" is under them.
- **Keys:** `j`/`k` next/previous pin, `←`/`→` image, `1`–`9` choose an option (set only; holding or
  repeating changes nothing; click the chosen option to clear), `+`/`−`/`0` zoom and fit, arrows pan
  when the image has focus and is zoomed, `c` comment, `s` compare mode, `l` category strip, `m` Review
  menu, `Esc` closes the help, menu or new comment, then deselects.
- **Print:** the current figure with its pins, its metadata, then every pin of every image as numbered
  notes with status, choice and reviewer note.

## Design rules

Do:
- Keep the image the largest thing on the page: one sheet, a figure title above and a caption
  below, quiet tools in one row under it.
- Keep drawings and plots on a white mat even in the dark theme (`"mat": "white"`); use `neutral` for
  renders and photos with their own background.
- Put questions in right-margin bubbles level with their pin, and provenance (source, scale, file,
  revision) in the left margin.
- Use regions (`rect`, `polygon`) for areas and points for details; keep one question per pin.
- Give compare pairs the same size and framing so the slider lines up.
- Keep pin and image ids stable across regenerated pages.

Don't:
- Don't draw labels, legends or callout text onto the image; the pin number and the bubble carry it.
- Don't put a list of pins in a sidebar or under the image; the margin and prev/next are the navigation.
- Don't draw connectors for every pin at once, and don't rely on colour alone.
- Don't put chips, counters or buttons in the top line; tools live in the Review menu or under the image.
- Don't use more than about 12 pins per image; split the image or crop details into their own image.

## Generator snippet

```python
import json, subprocess
data = {
    "schema": "image-review/1", "id": "pcb-rev3-layout", "title": "Driver board rev 3",
    "options": ["Accept", "Reject", "Revise"],
    "images": [{"id": "top", "src": "top.png", "width": 3200, "height": 2400, "mat": "neutral",
                "title": "Top copper", "caption": "Rev 3 against rev 2.",
                "label": "Rev 3", "compare_with": {"src": "top-rev2.png", "label": "Rev 2"}}],
    "pins": [{"id": "top:c14", "image": "top", "kind": "question", "x": 0.41, "y": 0.62,
              "title": "C14 placement", "body": "Move closer to U3 pin 7?"},
             {"id": "top:gnd", "image": "top", "kind": "issue", "rect": [0.1, 0.7, 0.2, 0.15],
              "title": "Ground pour split", "body": "The return path crosses the gap."},
             {"id": "top:src", "image": "top", "side": "left", "kind": "file",
              "title": "Export", "fields": {"File": "board-r3.kicad_pcb", "Layer": "F.Cu"}}],
}
json.dump(data, open("review.json", "w"), indent=1)
subprocess.run(["python3", "mkimagereview.py", "review.json", "review/pcb-rev3/index.html"], check=True)
```

## Limitations

- One image is shown at a time; pins on other images are reached with the filmstrip, ← → or `j`/`k`.
- Compare assumes both images share framing; there is no alignment step.
- Reviewer pins are points only (no reviewer-drawn regions) and have no options, just a comment.
- Example figures in `figs/` are invented.

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
