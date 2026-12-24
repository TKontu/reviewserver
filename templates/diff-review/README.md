# diff-review: review what changed between two versions of a text

One self-contained HTML file in the doc-review family (`../doc-review/`): same top line, Inter for
the UI and text (serif only for captions and the subtitle), the same colours, theme toggle (stored under
`doc-review:theme`, shared with the family), margin bubbles, dense mode, option hints and Esc
behaviour. Use it for a revised draft, a spec, a prompt, a generated text or a config written as
prose: it works like suggestion mode in a word processor, for reviewing an agent's or a colleague's
revision. No framework, no build step, no diff library: the word-level diff (LCS) is computed in
the page.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Preview: `review link review-templates /work/reviewserver/templates`, then open `/diff-review/`.

## Making a page

1. Copy `index.html` into your review folder, or run the helper:
   `python3 mkdiffreview.py old.md new.md -o review/spec-r3/index.html --id spec-r2-r3 --title "Spec r3"`.
2. Otherwise, replace the JSON inside `<script type="application/json" id="review-data">`, or empty
   that block and put a `review.json` next to the page (needs HTTP).
3. `review link <name> <dir>`.

Don't fork the template per project. If it needs a feature, change it here.

## JSON schema (`diff-review/1`)

Three ways to give the two versions; use one.

```jsonc
{
  "schema": "diff-review/1",
  "id": "spec-r2-r3",                  // localStorage key and server page id; keep it stable
  "title": "…", "subtitle": "…",       // subtitle optional
  "meta": {"Old": "r2", "New": "r3"},  // optional, shown in the top line and the paper header
  "labels": {"old": "Revision 2", "new": "Revision 3"},   // optional column heads (side by side)
  "author": "Drafting agent",          // optional default author shown in left-margin notes
  "option_hints": {"Accept": "…"},     // optional, by label: Accept | Reject | Revise

  // (A) blocks aligned by id (preferred). Order = the new version's order; a block only in the
  //     old version sits where it was. "text" = unchanged block.
  "blocks": [
    {"id": "p1", "type": "p", "old": "Old paragraph.", "new": "New paragraph."},
    {"id": "h1", "type": "h2", "text": "1. Unchanged heading"},
    {"id": "p4", "type": "p", "new": "Inserted paragraph."},          // no "old": inserted block
    {"id": "p5", "type": "p", "old": "Deleted paragraph."},           // no "new": deleted block
    // pre-computed changes instead of old/new: ops are [op, text, optional change id]
    // op "=" unchanged, "-" deleted, "+" inserted. Adjacent "-"/"+" form one change.
    {"id": "p6", "type": "p", "ops": [["=", "Keep "], ["-", "old", "c1"], ["+", "new", "c1"], ["=", " end."]]}
  ],
  // type: p | h2 | h3 | abstract | quote | li | code | caption (as doc-review)

  // (B) two block lists, aligned by id:   "old": {"blocks": [{"id","type","text"}]}, "new": {"blocks": [...]}
  // (C) two plain texts: "old": "…", "new": "…"  (blank-line blocks; "# "/"## " heading, "### "
  //     subheading, "- " list item; paragraphs aligned by an LCS on whole blocks, ids b1, b2, …)

  // Optional author metadata for changes. Each entry finds one computed change by
  //   "id" (a change id, see below, or an ops change id), or
  //   "block" plus one of: "ins" (inserted text, exact or substring), "del" (deleted text), "n" (nth change in the block).
  "changes": [
    {"block": "p3", "ins": "250", "group": "limits",            // same group = one bubble, one decision
     "title": "Bucket size 100 → 250",                           // otherwise "Insertion", "Replacement", …
     "why": "Author rationale, shown in the bubble.",
     "hints": {"accept": "Use 250", "reject": "Keep 100", "revise": "…"},  // per-change option meanings
     "author": "Drafting agent", "source": "Review comment on r1",
     "links": [{"label": "Trace", "url": "https://example.org/…"}]}       // author/source/links → left margin
  ]
}
```

**How changes are found.** Each block is tokenised into words, numbers (`2.5`, `40-ms`), punctuation
and whitespace, then diffed with an LCS. Equalities that are only whitespace or one word of up to
three letters between two edits are absorbed, so "a b c" → "x y z" is one replacement. A change is a
run of deletions and insertions. A pure deletion and a pure insertion with the same words (three or
more, ignoring edge punctuation) anywhere in the document become one **move**.

**Change ids** are `<block id>.<n>` (nth change in the block, in reading order), or the ops change id.
A group's key is the group name. Answers are keyed by these, so regenerating a page from the same two
texts keeps the answers. If a block's text changes, its numbering may shift; give important changes an
explicit group or ops id.

## Marks: never colour alone

| Change | In the text | Glyph |
|---|---|---|
| Insertion | underlined, green tint | square `+` |
| Deletion | struck through, vermilion tint (can be hidden: `d`) | square `−` |
| Replacement | struck old text, then underlined new text | round `±` |
| Move | double strike where it was, double underline where it is | wide `⇄` |
| Group | each member marked as above; one bubble | diamond `∑` |

Decided changes step back: the tint goes, the decoration stays, the glyph becomes an outline.
Rejected ones also fade.

## Views (Review menu, or keys)

- **Suggestions** (`s`, default): the new version with changes inline; deletions toggle with `d`.
- **Side by side** (`b`): old | new, one row per block, so headings and paragraphs line up; inserted
  and deleted blocks leave a dashed gap on the other side. Bubbles anchor in the new column (old
  column for pure deletions).
- **Final** (`f`): clean new text with rejected changes reverted, the text you would export.
- **Original** (`o`): the old text, clean.

Final and original hide the margins. The view and the deletions toggle are stored in
`localStorage["diff-review:view"]` and `["diff-review:deletions"]`. Phones always use Suggestions.

## Bubbles and decisions

Right margin, level with the change, as in doc-review (no overlap, active bubble pinned, `+N earlier
/ later` stubs, dense one-line mode when a column overflows). Each bubble shows the glyph and title,
a status (Open, Accepted, Rejected, Revise), a `−`/`+` preview, the author's `why`, and Accept /
Reject / Revise with a note. The glyph is a help button with what each option means (per-change
`hints`, then `option_hints`, then defaults). Left margin (wide screens, suggestions view): a quiet
note with author, source and links; at narrower widths and in side by side those appear inside the
active bubble.

**Bulk** (Review menu): accept all open changes, accept the open ones in one section (an `h2` and what
follows it), reject all open. Decided changes are never overwritten. Each bulk action can be undone
(toast button, menu, or `u`). The menu shows decided / total with a bar; the top line shows
`decided/total`. "Next open" (`n`) jumps to the next undecided change.

## Keys

`j`/`k` next / previous change · `n` next undecided · `1` Accept, `2` Reject, `3` Revise (only set;
clear by clicking the chosen option) · `s` `b` `f` `o` views · `d` deleted text · `u` undo bulk ·
`Enter` on a mark opens it · `Esc` closes or deselects · `m` menu. Marks are in the tab order.

## Answers and export (`diff-review-answers/1`)

Kept in `localStorage["diff-review:<id>"]`. Export downloads, and the review server receives:

```jsonc
{"schema": "diff-review-answers/1", "page_id": "…", "doc_id": "…", "template": "diff-review",
 "template_version": "1.0", "saved_at": "…",
 "counts": {"total": 15, "decided": 9, "accept": 7, "reject": 1, "revise": 1, "open": 6},
 "answers": {"limits": {"n": 6, "kind": "grp", "title": "…", "blocks": ["p3"],
             "old": "100 … 10", "new": "250 … 25", "decision": "revise", "note": "…", "at": "…"}},
 "result": {"policy": "accept, revise and undecided keep the new text; reject restores the old text",
            "blocks": [{"id": "p1", "type": "p", "text": "…"}],
            "text": "## 1. Problem\n\n…",          // Markdown-flavoured, blocks joined by blank lines
            "unresolved": [{"key": "limits", "decision": "revise"}]}}   // undecided and revise
```

`result.text` / `result.blocks` are ready to use: accepted changes applied, rejected ones reverted.
Check `unresolved` before you treat it as final.

**Review server.** Over HTTP the page probes `GET /api/answers/<page>` (`<page>` from a `/p/<page>`
path, else `id`). 200 or 204 means a server: every change is then sent with `POST /api/submit/<page>`,
answers given before the probe returned are flushed, and newer server answers are merged in on load.
On a static host the probe 404s and the page stays local.

## Design rules (keep)

- The paper dominates; marks are inline, decisions in the margin, level with the change.
- One top line: title, meta, theme, Review. Views, bulk actions, export, legend of marks and keys
  live in the Review menu. No toolbars, chips or counters in the bar beyond `decided/total`.
- Change types differ by decoration and glyph, not only colour.
- Text is inserted with `textContent`, never as HTML. No requests beyond the two font stylesheets and
  the optional same-origin `/api/…`.

## Don't

- Don't put a legend or a change list on the paper or in a sidebar; prev/next and the margin are the
  navigation.
- Don't colour whole paragraphs for block changes; the mark is on the text.
- Don't make number keys toggle; they only set.

## Python

```python
import json, pathlib
from mkdiffreview import build          # or copy index.html and replace the data block yourself
data = {"schema": "diff-review/1", "id": "prompt-v4-v5", "title": "System prompt v5",
        "old": pathlib.Path("v4.md").read_text(), "new": pathlib.Path("v5.md").read_text(),
        "changes": [{"block": "b3", "ins": "cite the source", "why": "Graders asked for sources."}]}
pathlib.Path("review/prompt/index.html").write_text(build(data))
# later: decisions = json.load(open("prompt-v4-v5-decisions.json")); new_text = decisions["result"]["text"]
```

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
