# label-review: labelling and batch-decision page template

One self-contained HTML file for answering many short items quickly: pick a label, accept or reject,
choose among options, rate 1–5, add an optional note. It is built for a phone or tablet first. It belongs to
the same family as `../doc-review/` and `../model-review-a/`: the same 52 px top line with one **Review**
menu, Inter for the UI and passages (serif only for figure captions), the same colours, dark palette, theme toggle
(and the same stored theme preference), and the same bottom sheets on phones. No framework, no build step.
The only external requests are the two `@fontsource-variable` stylesheets from jsdelivr. Offline, the page
uses the system fonts.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Preview: `https://review-templates.<hub>/label-review/` (the hub serves `templates/` as `review-templates`).

## Making a page

1. Copy `index.html` into your project's review folder, for example `review/<batch-id>/index.html`.
2. Replace the JSON inside `<script type="application/json" id="label-data">`, or leave that block empty
   and put `items.json` next to the page (fetching it needs HTTP, not `file://`).
3. `review link <name> <dir>`.

Don't edit the template part per project. If it needs a feature, add it here so every project gets it.

```python
import json, pathlib
tpl = pathlib.Path("templates/label-review/index.html").read_text()
data = {
    "schema": "label-review/1", "id": "svc703-moves-r2", "title": "Sentence moves, round 2",
    "instructions": ["Pick the move the highlighted sentence makes.", "Skip when unsure; flag to come back."],
    "option_sets": {"move": {"type": "single", "question": "Which move?",
        "options": [{"value": v, "label": v.title()} for v in ("background", "gap", "aim", "result")]}},
    "items": [{"key": f"{doc}:{i}", "options": "move", "text": s, "before": prev, "after": nxt}
              for doc, i, s, prev, nxt in rows],
}
blob = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")   # safe inside <script>
start = tpl.index('id="label-data">') + len('id="label-data">')
end = tpl.index("</script>", start)
out = pathlib.Path("review/svc703-moves-r2/index.html"); out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(tpl[:start] + "\n" + blob + "\n" + tpl[end:])
```

## Schema `label-review/1`

```jsonc
{
  "schema": "label-review/1",
  "id": "batch-id-v1",              // localStorage key and server page id. Keep it stable across regenerations.
  "previous_ids": ["batch-id-v0"],  // optional: carry answers (by item key) from older page ids in this browser
  "title": "…", "subtitle": "…",    // top line; subtitle hidden on phones
  "source_sha256": "…",             // optional, copied into the export (what the page reviews)
  "instructions": ["paragraph", "…"],  // shown once as a dismissable intro; Review → Instructions reopens it
  "defaults": {"options": "move", "note": true, "confidence": false, "question": "…"},
  "option_sets": {                  // defined once, referenced by name; exported as the declarations
    "move":    {"type": "single",   "question": "…", "options": [{"value": "aim", "label": "Aim", "hint": "small second line"}]},
    "verdict": {"type": "decision", "options": [{"value": "accept", "label": "Accept", "tone": "good"},
                                                {"value": "reject", "label": "Reject", "tone": "bad"},
                                                {"value": "skip",   "label": "Skip",   "tone": "neutral"}]},
    "faith":   {"type": "scale", "min_label": "Unsupported", "max_label": "Fully supported",
                "options": [{"value": 1, "label": "1"}, …, {"value": 5, "label": "5"}]},
    "issues":  {"type": "multi",  "options": [ … ]},
    "text":    {"type": "text",   "question": "…", "placeholder": "…"}   // free text only
  },
  "items": [{
    "key": "doc7:s3",               // unique and stable: answers are keyed by it
    "options": "move",              // a set name, an inline set object, or omitted (defaults.options, else free text)
    "question": "…",                // optional; else the set's question, else defaults.question
    "group": "Abstract 2",          // optional small context in the card header
    "title": "Extracted claim",     // optional eyebrow above the passage
    "text": "The quoted passage.",
    "highlights": [{"quote": "exact substring", "occurrence": 1, "note": "optional remark"}],
    "before": "…", "after": "…",    // optional context, collapsed behind "Show context"
    "image": {"src": "fig.png", "alt": "…", "caption": "…"},
    "fields": {"Claim": "…", "Source": "…"},   // small muted metadata; a "Claim" field is shown prominently
    "suggestion": {"answer": "aim", "text": "reasoning"},  // hidden until "Show model suggestion"
    "confidence": true,             // show Low / Medium / High
    "note": true                    // show the note box (default true)
  }]
}
```

All text is inserted as text, never as HTML. Option `value`s can be strings or numbers.

### Export `label-review-answers/1`

Review → Export downloads `<id>-answers.json`:

```json
{"schema": "label-review-answers/1", "page_id": "…", "page_schema": "label-review/1", "source_sha256": "…",
 "exported_at": "2026-…Z", "declarations": {"option_sets": {…}, "defaults": {…}},
 "rows": [{"key": "doc7:s3", "option_set": "move", "type": "single", "answer": "aim", "label": "Aim",
           "note": "", "flag": false, "confidence": "high", "saw_suggestion": "before_answer",
           "answered": true, "answered_at": "2026-…Z"}]}
```

There is one row per item, answered or not. `answer` is a value, a list of values (multi), or `null`.
`saw_suggestion` records whether the reviewer opened the model suggestion `before_answer` or
`after_answer` (or `null`), so biased answers can be told apart.

**Persistence.** The state is in `localStorage["label-review:<id>"]`, keyed by item key, so regenerating the page with the
same `id` keeps every answer for the keys that still exist. **Optional review server (iknos-style):** over
HTTP the page tries `GET /api/answers/<page>` (`<page>` from a `/p/<page>` path, else `id`). A `204`, or a
`200` with JSON, enables `POST /api/submit/<page>` with the export object after each change (debounced).
A `200` body in the export format is merged in when its `answered_at` is newer. On the static hub the GET is a 404, and the page
stays local-only without saying anything.

## Controls

| | |
|---|---|
| `1`–`9` | pick option n (the scale value on a 1–5 scale); pressing it again unpicks |
| `Enter`, `→` | next item (`Finish` on the last jumps to the first unanswered) |
| `←` | previous item |
| `n` | focus the note (`Esc` leaves it) |
| `f` | flag for later |
| `u` | undo the last change (also jumps back to that item) |
| `s` | show the model suggestion |
| `l` | all items (list), `m` Review menu, `?` instructions, `Esc` close |
| Touch | tap to choose, tap again to undo; swipe left for the next item, right for the previous |

After a single, decision or scale answer, the page moves to the next item after 260 ms. Turn this off with
Review → "Advance after answering". Multi-choice items, notes and text never auto-advance. The page opens
at the first unanswered item; `#item=<key>` in the URL opens a given item.

**List view** (`l`, or Review → All items) shows every item with its answer and flag. The chips filter it:
All, Unanswered, Flagged, Answered, and one chip for each label in use. On wide screens (≥1100 px) Review →
"Keep list open on the left" turns it into a left rail. On phones it is a bottom sheet.

## Layout

- Phone (≤760 px): the card is the screen. The question, choices, note and Back/Next sit in a sticky dock
  at the bottom (thumb reach). The menu, list and intro are bottom sheets. There is no horizontal scroll.
- Tablet: a centred card 720 px wide, and the list as a popover.
- Desktop: the same card centred, with an optional list rail on the left.

## Design rules

Do:
- Show **one item in focus**. The passage comes first (quoted with a thin rule), then the question,
  then the choices. Metadata goes in small muted fields.
- Make the choices large (≥48 px) with a key number on each. The selected state is filled in ink with a ✓.
  Accept, reject and skip also get a glyph (✓ ✕ –) and a tint, never colour alone.
- Keep the progress in the top line: a 2 px bar under it and `n/total` on the Review button.
- Keep everything else (navigation, filters, toggles, export, keys) in the Review menu.
- Hide model suggestions until they are asked for, and record that they were seen.
- Define option sets once and reference them. Keep item keys stable.

Don't:
- Don't put several cards on one long scrolling page (what the iknos svc703 page and the embed-write
  `labels-first`/flag pages do). It loses the place, and the reviewer cannot see progress.
- Don't put multi-paragraph explanations, "how this was built" sections, legends, or recommendation boxes
  above the items (as embed-write's `choice-*` and genre pages do). Put them in `instructions`, which are
  shown once.
- Don't show the model's answer or a "basis" next to the choices by default. It anchors the reviewer.
- Don't use ad-hoc styles (`#ccc` borders, grey blockquote fills, fixed status pills in a corner) or a
  second status bar. Use the shared tokens.
- Don't put chips, counters or buttons in the top line.

What was kept from the existing pages: tap to choose and tap again to undo, answers keyed by item key and
carried across regenerated pages (iknos `carry`), the export with declarations, `source_sha256` and one row per
item (svc703), the optional `/api/answers` + `/api/submit` sync, and a Skip/defer choice (iknos `DEFER`).

## Limitations

- One question per item. To ask two things about one passage, make two items with keys such as `k:move`
  and `k:verdict`.
- Number keys reach only the first 9 options.
- Confidence has three fixed levels and no keyboard shortcut.
- The model suggestion's `saw_suggestion` is recorded per browser. It is not reset when an answer is undone.

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
