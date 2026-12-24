# Model review, style A: viewer-first, settings left, results right

A page format for reviewing 3D models and simulated systems. The 3D view is the centre of the screen.
**Settings** (inputs) sit in a collapsible panel on the left, **Results** (live outputs) in a collapsible
panel on the right, and the **report** (prose, figures, tables, assumptions, downloads) is a separate page
behind a link. The top bar holds no controls. No build step, no framework.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

```
model-review.css    viewer: tokens (light + dark), top bar, side panels / phone sheets, controls, results primitives
model-review.js     createReview(config): shell, three.js + orbit controls, picking, legend, help, theme
index.html          opens the bearing example (bearing/) when present; otherwise, or with ?demo, a minimal
                    public fallback with a procedural model (bolted flange, illustrative numbers)
report-example.html report page for the flange fallback; uses the shared report template in ../report/
link-bearing.sh     builds bearing/ (gitignored): symlinks to the bearing review folder ($BEARING_REVIEW), with
                    bearing/style-a/ pointing at this folder's model-review.css and model-review.js
```

**Reference example: the spherical roller bearing review** (`bearing/`, served at `model-review-a/`).
It is a real project, so its model and data are never committed to this repo; `bearing/` is in
`.gitignore` and holds only symlinks, so the hub serves the live project files with the *current*
template CSS and JS. Rebuild it with `./link-bearing.sh` after the bearing review adds files. Its report
still uses the bearing project's own `style-a/model-report.css`, not `../report/`.

## Quick start

1. Copy `model-review.css`, `model-review.js`, `../report/report.css` and `../report/report.js` next to your pages (for example
   into `review/style-a/`) so they work on their own.
2. Viewer page: add the stylesheet and an importmap (keep the same three.js version across pages):

```html
<link rel="stylesheet" href="style-a/model-review.css">
<script type="importmap">
{ "imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/" } }
</script>
```

3. Create the page from a config object, then add your model to `ctx.scene`:

```js
import { createReview } from "./style-a/model-review.js";
const ctx = createReview({
  title: "Part name", meta: "short context line", reportUrl: "report.html",
  settings: (el, ctx) => { /* build groups of inputs into el */ },
  results:  (el, ctx) => { /* build key figures, checks, selection, chart, legend into el */ },
});
const gltf = await ctx.loadGLTF("model.glb");   // progress bar on the stage; errors shown there too
ctx.scene.add(gltf.scene); ctx.fit(); ctx.progress(null);
```

4. Report page: use the report template in `../report/` (its README documents every block; its
   `mkreport.py` turns Markdown into a page). `report-example.html` is a short report for this viewer.

## Config

| key | what it does |
|---|---|
| `title`, `meta` | Top bar: bold title (cut with an ellipsis when narrow) and a muted context line (hidden below 1000 px). |
| `reportUrl` | Adds the "Report" link to the top bar and, if you do not place `ui.reportLink()`, at the end of the results panel. |
| `settings(el, ctx)` | Builds the left panel. Use `ui.group()` per topic, in this order: case/scenario → the main variable (slider, sweep) → secondary inputs → display (colour mode, layers) → animation → camera presets. |
| `results(el, ctx)` | Builds the right panel, in this order: key figures (`mr-kpis`) → checks (`mr-check` with chips) → `ui.selection()` → charts / live tables → `ui.legend()` → `ui.reportLink()`. |
| `views: { name: { label, dir:[x,y,z], dist, target?, up? } }` | Camera presets. The first is home (reset). Keys 1 to 9; buttons with `data-view="name"` show as pressed. |
| `section: { label, onToggle(on) }` | Adds the section/clip button to the view toolbar (key S). |
| `pick: { targets(), resolve?(obj), describe(obj), highlight?(obj, selected), emptyText? }` | Desktop hover shows a small preview tooltip; click or tap pins the part into `ui.selection()` in the results panel (and opens it). `describe` returns `{ title, rows: [[label, value, unit]], note }` or HTML. |
| `shortcuts: [{ key, keys?, label, run(e) }]` | Extra keys; listed in the help popover automatically. |
| `onTheme(theme, ctx)`, `onResize(w, h)`, `fitObject()` | Hooks. Recolour scene items that depend on the background in `onTheme`. |
| `settingsLabel`, `resultsLabel` | Rename the panels (default "Settings" / "Results"). |
| `fov`, `near`, `far`, `exposure`, `maxPixelRatio`, `viewAspect` | Camera and renderer details (pixel ratio capped at 2, 1.5 on touch devices). |

## ctx (returned)

`THREE, scene, camera, controls, renderer`, `requestRender()` (rendering is on demand: call it after
changing the scene), `loop(fn(dt)) → stop()` for animations, `setView(name)`, `fit(obj?)`,
`openPanel("left" | "right", on)`, `panels`, `setLegend({ title, ramp:[css colours], labels:[lo, hi], items:[[colour, text, isLine]] } | null)`,
`select(obj, info)`, `refreshSelection()` (call after the state changed), `progress(fraction | -1 | null, text)`,
`fail(msg)`, `loadGLTF(url)`, `lightbox(items, i)`, `toggleSection(on)`, `theme`, `ui`.

`ctx.ui`: `group(title, { open, collapsible })` (returns an element with `.body`; open state remembered),
`slider({label, min, max, step, value, unit, format, hint, onInput})` (with `.set(v, fire)`),
`select({label, options, value, unit, onChange})` (`.input` is the select), `segmented`,
`switches([{label, value, onChange}])`, `button(label, onClick, {iconName, pressed})` (with `.setLabel`),
`chip(label, "pass"|"warn"|"fail", value)`, `kvTable(rows | {group})`, `selection()`, `legend()`, `reportLink(text)`.

Classes for your own HTML: `mr-kpis`/`mr-kpi`, `mr-check` (check × variant grid), `mr-chip pass|warn|fail`,
`mr-st pass|warn|fail`, `mr-hint`, `u` (unit), `mr-inline`.

## Layout behaviour

- **≥ 1200 px:** both panels can be open side by side (300 px left, 340 px right); the canvas resizes. State remembered.
- **761–1199 px:** one panel at a time (opening one closes the other), so the model keeps most of the width.
- **≤ 760 px (phones):** each panel is a bottom sheet (half / full, drag the handle, tap it to toggle), only
  one open at a time, opened from the top-bar buttons. The model is shrunk into the free area above the sheet.

## Design rules (keep the page uncluttered)

1. **Settings left, results right, report on a separate page.** Inputs only in the left panel, live outputs
   only in the right panel. Prose, figures, assumptions, decisions and downloads go to the report page.
2. **The top bar holds no controls.** Only title, meta line, and quiet icon buttons: Settings, Results,
   Report, help, theme. It must fit without wrapping at 1440, 1100, 768 and 390 px.
3. **Nothing floats over the model** except the small view toolbar (reset, fit, section, fullscreen), the
   transient hover preview and the loading indicator. No floating cards, legends, charts or info boxes.
4. **Panels push the view, never cover it** (on desktop); every panel can be closed (button, Esc, A / D keys).
5. **Selection:** hover previews, click or tap pins the data into the results panel. Never a fixed box over the model.
6. **Results first as status:** key figures, then pass / warn / fail chips (green < 0.7 of the limit,
   amber 0.7 to 1, red ≥ 1, unless the project defines otherwise), then detail.
7. **Numbers:** tabular figures, units always shown (`<span class="u">kN</span>`), sensible precision, a real minus (−).
8. **Visual language:** Inter for UI and report text; serif only for captions and special highlights, neutral greys and one accent
   (`--accent`), spacing scale `--s1`…`--s6`, no ad-hoc colours. Data colours must appear in the legend.
9. **Both themes must work.** Scene items drawn in white on dark must switch colour in `onTheme`.
10. **Performance:** render on demand (`requestRender`), animate only through `ctx.loop`, keep the
    pixel-ratio cap, load large data after the model.
11. **Keyboard:** Esc closes the topmost thing; list every custom key in `shortcuts`.

## Default keys

Esc close · A settings · D results · R reset view · F fit · S section · T theme · 1 to 9 views · ? help.
