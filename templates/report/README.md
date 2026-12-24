# report: technical report page template

The standard page for studies, analyses and the "report / technical overview" behind the Report link of a
3D review viewer (`../model-review-a/`). It looks like a technical-journal paper and belongs to the same
family as `../doc-review/` and `../model-review-a/`: the same 52 px top line, Inter for the UI and text (serif, Source Serif 4, only for captions and the subtitle)
for the text, the same colours, chips, callouts and theme toggle.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

```
report.css    paper column, blocks, phone layout, A4 print
report.js     numbering, contents popover / sheet, scroll-spy, cross-references, footnotes, lightbox, theme
index.html    example: a 6-section engineering study that uses every block
figs/         example figures (SVG)
mkreport.py   optional: Markdown + figure folder → report page (Python 3, no dependencies)
```

No build step and no framework. The only external requests are the two font stylesheets from jsdelivr
(`@fontsource-variable/inter@5`, `@fontsource-variable/source-serif-4@5`); offline the page falls back to
system fonts. Everything is relative, so a page works from any path and from `file://`.

## Making a page

1. Copy `report.css` and `report.js` next to your page (pages should work on their own).
2. Copy `index.html`, keep the top line and the `<main class="paper doc">` shell, and replace the content.
   Or write Markdown and run `mkreport.py` (below).
3. `review link <name> <dir>` to show it.

You write plain HTML. `report.js` adds every number: sections, subsections, figures, tables, equations,
references and footnotes, and fills in the cross-references and the contents. Never type a number by hand.

## Page shell

```html
<link rel="stylesheet" href="report.css">
…
<header id="bar"><div class="in">
  <div class="ttl"><h1>Short title</h1><p class="sub">Study type · Rev C · 2026-11-28</p></div>
  <div class="acts">
    <a class="ib" href="viewer.html" title="Back to the 3D view">…cube svg…<span class="t">3D view</span></a> <!-- optional -->
    <button class="ib" id="toc-btn" type="button" title="Contents (C)">…svg…<span class="t">Contents</span></button>
    <button class="ib" id="theme" type="button" aria-label="Theme: auto">…half-circle svg…</button>
  </div>
  <div id="progress"></div>   <!-- optional 2 px reading-progress line -->
</div></header>
<main class="paper doc"> … blocks … <p class="back"><a href="viewer.html">← Back to the 3D view</a></p></main>
<script src="report.js"></script>
```

Copy the SVG icons from `index.html`. Without `#toc-btn` there is no contents popover (the print list is
still made). The theme cycles auto → light → dark and is stored in `localStorage["report:theme"]`.

## Blocks

**Title block.** Kicker, title (the finding, not just the topic), one-sentence subtitle, optional authors,
and a meta row. Status is a chip.

```html
<header class="titleblock">
  <p class="kicker">Engineering study · ES-0417</p>
  <h1>Drive shaft DS-40: fatigue and first critical speed at the shoulder S1</h1>
  <p class="subtitle">The existing shaft passes in normal running but not with the start-up peaks.</p>
  <p class="authors">Mechanical design group</p>                       <!-- optional -->
  <dl><div><dt>Status</dt><dd><span class="chip warn">For review</span></dd></div>
      <div><dt>Revision</dt><dd>C</dd></div><div><dt>Date</dt><dd>2026-11-28</dd></div></dl>
</header>
```

**Abstract / summary.** `data-nonum` keeps it out of the numbering and the contents.

```html
<section class="abstract" data-nonum><h2>Summary</h2><p>…</p></section>
```

**Key figures.** A row of value cards. Optional `pass|warn|fail` colours the top rule.

```html
<div class="kpis">
  <div class="kpi warn"><span class="l">Fatigue margin, start-up</span><span class="v">1.31</span>required ≥ 1.5</div>
  <div class="kpi pass"><span class="l">First critical speed</span><span class="v">2 508<span class="u">rpm</span></span>2.8 × max speed</div>
</div>
```

**Sections and subsections.** A top-level `<section>` with an `<h2>` is numbered 1, 2, 3; a nested
`<section>` with an `<h3>` is 1.1, 1.2. `class="appendix"` sections are lettered A, B. Give each an `id`
(otherwise one is made from the heading) so it can be linked. The contents popover (desktop) / bottom
sheet (phone, ≤ 760 px) is built from them, with scroll-spy; key `C` opens it, `Esc` closes.

```html
<section id="sec-results"><h2>Results</h2>
  <section id="sec-fatigue"><h3>Fatigue at the shoulder</h3> … </section>
</section>
<section id="app-calc" class="appendix"><h2>Notch factor calculation</h2> … </section>
```

**Figures.** Numbered in order; "Figure N." is put in front of the caption. A click (or Enter) opens the
lightbox with previous/next (arrow keys, swipe). If the `<img>` is wrapped in `<a href="big.png">`, the
lightbox shows the link target. `class="wide"` lets a figure extend a little beyond the text column on
desktop. `data-nonum` skips numbering.

```html
<figure id="fig-haigh"><img src="figs/haigh.svg" alt="Haigh diagram …">
  <figcaption>Haigh diagram for S1. LC3 lies outside the required margin.</figcaption></figure>
```

**Tables.** Numbered; caption on top. Units go in the header as `<span class="u">`; number columns get
`class="n"` (right-aligned, tabular figures, no wrapping). Wrap every table in `.tw`: a wide table scrolls
inside its own box, never the page. `<tfoot>` for table notes.

```html
<div class="tw"><table id="tab-loads"><caption>Load cases.</caption>
  <thead><tr><th>Case</th><th class="n">Torque<span class="u">kN·m</span></th></tr></thead>
  <tbody><tr><td>LC1</td><td class="n">0.42</td></tr></tbody></table></div>
```

**Chips.** Same as the viewer's chips: dot plus tint, readable without colour.
`<span class="chip pass">Pass</span>`, `chip warn`, `chip fail`, plain `chip` for neutral.

**Callouts.** `note`, `warning`, `revision`. The label is text, so the kind never relies on colour alone.

```html
<div class="callout warning"><span class="ct">Warning</span><p>…</p></div>
<div class="callout revision"><span class="ct">Changes in revision C</span><p>…</p></div>
```

**Equations.** Plain text, Unicode and `<sub>`/`<sup>`, set in monospace with a right-hand number. No
MathJax. A following `<p class="eq-where">` explains the symbols.

```html
<div class="eq" id="eq-margin">S<sub>F</sub> = σ<sub>W,S1</sub> · (1 − σ<sub>m</sub>/R<sub>m</sub>) / σ<sub>a</sub>  ≥  1.5</div>
```

Inline symbols in the text: `<i class="v">σ</i><sub>a</sub>` (italic).

**Cross-references.** An empty link to a numbered thing is filled in: `<a href="#fig-haigh"></a>` →
"Figure 4", `#tab-…` → "Table 2", `#sec-…` → "Section 3" / "Appendix A", `#eq-…` → "(2)", `#ref-…` →
"[1]". If the link has text with a `#`, the number replaces it: `<a href="#fig-a">Fig. #</a>`. Links with
any other text are left alone. Add your own brackets: `(<a href="#tab-loads"></a>)`.

**Footnotes.** Write the note where it belongs; it becomes a superscript number and moves to a notes list
at the end (with a back link): `…documents.<span class="fn">Hub fit: study ES-0402.</span>`

**References.** A numbered list; cite with `<a href="#ref-fkm"></a>` → "[1]".

```html
<section id="sec-refs"><h2>References</h2><ol class="references"><li id="ref-fkm">…</li></ol></section>
```

**Downloads.**

```html
<ul class="downloads"><li><a href="results.json" download>results.json</a><span class="d">Margins per case</span><span class="sz">3 kB</span></li></ul>
```

**Appendix.** See sections: `<section class="appendix">`. In print each appendix starts on a new page.

`report.js` also exposes `window.report = { labels, toc, openFigure(i) }`.

## Markdown generator (optional)

```
python3 mkreport.py study.md -o out/ --figs figs/ [--back ../viewer.html] [-n report.html]
```

Writes the page, copies `report.css`/`report.js` and the figure folder next to it. The supported Markdown
(front matter with `title`, `heading`, `subtitle`, `kicker`, `authors`, `status: For review | warn`,
`revision`, `date`, repeatable `kpi: Label | value | unit | note | pass`; `## Summary` → abstract;
`## Appendix: …`; `![caption](img){#fig-id}`; `Table: caption {#tab-id}` + pipe table with `(unit)` in
headers; `$$ … $$ {#eq-id}`; `> [!NOTE]`/`[!WARNING]`/`[!REVISION]`; `@fig-id` cross-references; `^[footnote]`;
`[[pass: text]]` chips; `[^ref-x]: …` references; a list under `## Downloads`) is documented at the top of
the script. Generate projects' reports from their own pipeline with it, or write HTML directly.

## Phone and print

- **≤ 760 px:** 48 px top line with icons only, edge-to-edge paper, 17.5 px text, two key figures per row,
  tables scroll sideways inside `.tw`, contents as a bottom sheet. No horizontal page scroll at 390 px.
- **Print (A4):** no top line, lightbox or back link; 10.5 pt Inter; the contents print as a two-column
  list after the key figures; figures, tables, callouts and equations do not split across pages; headings
  stay with their text; each appendix starts a page; download links print their file name.

## Design rules: keep these

- **The paper dominates.** One centred column, Inter at 15/1.6, a measure of about 70 characters,
  on the muted `#eef0f3` background. Inter only for UI, captions, tables, key figures and labels.
- **One minimal top line.** Title, muted meta, quiet icon buttons (3D view, Contents, theme). No chips,
  counters, tabs or second toolbars. Same values as doc-review and model-review-a; change them there too.
- **The title states the finding.** The subtitle and summary say the answer before the method.
- **Key figures are few (2–5) and carry units and a reference** (limit, case). Status by chip or kpi rule.
- **Every figure and table is numbered, captioned and referenced from the text.** Captions say what to see.
- **Numbers:** tabular figures, units in table headers (not in every cell), a real minus (−), thin groups
  (`2 508`), sensible precision.
- **Status uses three cues:** chip tint, dot and the word. Never colour alone.
- **Figures are drawn on white** (also in dark mode), so plots from any tool look right.
- **Callouts are rare:** one or two per report. A note, a warning, a revision summary.
- Both themes must work; check the page at 1440 and 390 px and in print preview.

## Don't

- Don't add a sidebar contents list, floating panels or a second header. The contents live in the popover.
- Don't number things by hand or write "Figure 3" as text; use cross-references.
- Don't load MathJax, chart libraries or other fonts. Equations are text; charts are images or SVG.
- Don't put whole tables or plots into callouts, or stack callouts.
- Don't use new colours. Use the tokens in `report.css` (`--accent`, `--pass`, `--warn`, `--fail`, greys).
- Don't let a table or equation widen the page; wrap tables in `.tw`.
