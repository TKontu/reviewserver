# dashboard: read-mostly status page with side comments

One self-contained `index.html` in the doc-review family: the same 52 px top line, Inter (serif only for the subtitle),
colours, dark palette and theme toggle (stored under `doc-review:theme`). The paper holds a KPI row and
panels (line and bar charts, sortable tables, status lists, notes). Comments sit in the right margin level
with their panel; any panel can be flagged for attention. No framework, no chart library, no build step.

**Type rule (all templates):** Inter is the default for everything (body, headings, UI, tables, margin notes). Serif (Source Serif 4) only for figure/table captions and one or two special highlights such as a subtitle; load its stylesheet only where used.

Preview: `review link review-templates /work/reviewserver/templates`, then open `/dashboard/`.

## Making a page

1. Copy `index.html` into your folder.
2. Replace the JSON in `<script type="application/json" id="review-data">`, or empty that block and put
   `dashboard.json` next to the page (needs HTTP).
3. For live data set `source.url` (same origin, relative is fine). The page re-fetches it every
   `source.refresh_s` seconds while the tab is visible, and on the refresh button or `r`.
   The JSON at that URL must keep the same `id`.

`example.json` is the same data as the embedded example (it is the example's `source.url`).

## JSON schema (`dashboard/1`)

```jsonc
{
  "schema": "dashboard/1",
  "id": "batch-queue",                 // localStorage key and server page id; keep it stable across refreshes
  "title": "…", "subtitle": "…",
  "meta": {"Cluster": "cluster-a", "Times": "UTC"},   // shown in the top meta and under the title
  "generated_at": "2026-12-18T14:05:00Z",              // the data's "now": ranges, ages and staleness use it
  "source": {"url": "dashboard.json", "refresh_s": 60}, // optional; no url = no refresh button
  "stale_after_s": 600,                // optional; default 3 × refresh_s, else 1 h. Older data shows a stale warning
  "ranges": ["24h", "7d", "30d", "all"], "default_range": "7d",
  "sections": [
    {"id": "overview", "title": "Overview", "panels": [
      {"id": "kpis", "type": "kpis", "title": "Last 24 hours", "items": [
        {"id": "jobs", "label": "Jobs completed", "value": 1284, "unit": "jobs", "dp": 0,
         "prev": 1190, "period": "previous 24 h", "good": "up",      // delta vs prev; good: up | down
         "spark": [1100, 1180, …], "status": "ok", "status_label": "On track"}]},
      {"id": "throughput", "type": "line", "title": "…", "unit": "jobs/h", "caption": "…", "span": "full",
       "series": [{"key": "a100", "label": "A100 pool", "points": [["2026-12-18T13:00:00Z", 41.2], …]}]},
      {"id": "gpuh", "type": "bar", "span": "half", "unit": "GPU-h",
       "series": [{"key": "gpuh", "label": "GPU-hours", "points": [[iso, value], …]}]},  // one series, summed into bins
      {"id": "runs", "type": "table", "time_key": "started", "sort": {"key": "started", "dir": "desc"},
       "columns": [{"key": "run", "label": "Run"},
                   {"key": "state", "label": "State", "type": "state"},
                   {"key": "started", "label": "Started", "type": "time"},
                   {"key": "duration_min", "label": "Duration", "unit": "min", "type": "num", "dp": 0}],
       "rows": [{"run": "r-4810", "state": "failed", "started": "…", "duration_min": 42}]},
      {"id": "workers", "type": "status", "items": [
        {"id": "w1", "name": "eval-nightly", "state": "running", "detail": "…", "started": iso, "duration_s": 1840}]},
      {"id": "notes", "type": "notes", "text": ["Paragraph.", "Paragraph."]}
    ]}
  ]
}
```

- Panel `span`: `full` (default) or `half` (two per row on wide screens).
- States (status chips, table `state` columns, KPI `status`): `ok succeeded done passed` (✓), `running` (▶),
  `queued pending` (○), `cancelled` (–), `warn degraded` (!), `failed error bad` (✕), `info` (i).
  Each has a glyph and a word, never colour alone.
- Times are ISO UTC and shown in UTC. Ages ("started 9 h ago") are relative to `generated_at`.
- Range selector: line charts clip to the range; bar charts bin per hour (≤ 2 d), day (≤ 62 d) or week;
  tables with `time_key` filter rows. KPIs are a snapshot and do not change with the range.
- Column types: `text` (default), `num` (right-aligned, `dp`), `time`, `dur` (seconds), `state`. Put units in `unit`; the header shows them.
- Up to 4 series per line chart (fixed order: blue, orange, aqua, violet; validated for CVD). More: split the chart.

## Answers (`dashboard-answers/1`)

Stored in `localStorage["dashboard:<id>"]`; the range and hidden series in `dashboard:<id>:view`.
Review → Export downloads `<id>-answers.json`. With the shared answers backend
(`GET /api/answers/<page>` answers 200/204) every change is also `POST`ed to `/api/submit/<page>`
and local answers are flushed once the server is detected; otherwise the page stays local-only.

```json
{"schema":"dashboard-answers/1","page_id":"batch-queue","template":"dashboard","template_version":"1.0.0",
 "saved_at":"…","data_generated_at":"…",
 "answers":{
  "panel:gpuh":{"kind":"comment","panel":"gpuh","panel_title":"Completed GPU-hours","text":"…","at":"…"},
  "point:throughput:2026-12-16T01:00:00Z":{"kind":"comment","panel":"throughput","text":"…","at":"…",
     "point":{"t":"2026-12-16T01:00:00Z","label":"16 Dec 01:00 UTC","values":{"a100":29.8,"h100":18.5}}},
  "flag:runs":{"kind":"flag","panel":"runs","panel_title":"Recent runs","flagged":true,"at":"…"}}}
```

Keys depend only on panel ids and timestamps, so regenerated or refreshed data keeps its comments.
Bar-point comments also carry `bin_s`. An emptied comment is removed.

## Interaction

- Hover a chart: dashed crosshair and a tooltip with every visible series. Click (or tap) pins the point;
  the pinned tooltip offers **Comment** and **Unpin**. Point comments show as small rings on the chart's top edge.
- Legend buttons toggle series (`aria-pressed`); the last visible one cannot be hidden.
- Panel header: speech-bubble button (comment on the panel, with count) and flag button. A flagged panel
  gets a "⚑ Flagged" chip and a left edge; flagged panels are listed in the Review menu.
- Desktop: comments sit in the right margin level with their panel, never overlapping; the selected
  one stays level with its panel. ≤ 900 px: no margin; comments open in a bottom sheet. KPIs go to
  2 columns at ≤ 980 px, tables scroll inside their box, charts redraw to width.
- Top meta: "Updated x ago" (turns red with ⚠ when stale); the strip under the top line holds the range
  selector and a stale chip. A failed refresh keeps the old data and says so in the meta.
- Keys: `←`/`→`/`Home`/`End` move along a focused chart, `Enter` pins, `c` comments on the pinned
  point or focused panel, `f` flags the focused panel, `j`/`k` next/previous comment, `r` refresh,
  `m` menu, `Esc` unpin / close.
- Print: A4 landscape, paper only, comments and flags listed at the end.

## Design rules

Do:
- Keep the paper: sections with section headings, panels separated by hairlines, not boxed cards.
- One KPI row of at most 4–6 tiles: value, unit, delta with direction (▲/▼, coloured by good or bad), sparkline, status chip.
- Title charts with what they show; put caveats in `caption`.
- Thin 2 px lines, recessive grid, one y-axis, direct end labels for multi-series lines.

Don't:
- Don't add a chart library, dual axes, pie charts or a number on every point.
- Don't put legends, filters or banners on the paper beyond each chart's own series toggles; range and
  staleness live in the strip under the top line.
- Don't reuse status colours for series, and don't use colour as the only cue for a state.
- Don't put comments in a list at the end or in a sidebar list; they sit in the margin by their panel.

## Generator snippet

```python
import json, pathlib, datetime as dt
tpl = pathlib.Path("templates/dashboard/index.html").read_text()
data = {"schema": "dashboard/1", "id": "my-queue", "title": "My queue",
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {"url": "dashboard.json", "refresh_s": 60},
        "sections": [{"id": "s", "title": "Overview", "panels": [
            {"id": "notes", "type": "notes", "title": "Notes", "text": ["All quiet."]}]}]}
head, rest = tpl.split('<script type="application/json" id="review-data">', 1)
_, tail = rest.split("</script>", 1)
out = pathlib.Path("review/my-queue"); out.mkdir(parents=True, exist_ok=True)
(out / "index.html").write_text(head + '<script type="application/json" id="review-data">\n'
                                + json.dumps(data) + "\n</script>" + tail)
(out / "dashboard.json").write_text(json.dumps(data))   # rewrite this file to update the live page
```

## Demo mode and the Agent CLI preview

The page needs no server. With `?demo=1` in the URL, a `<meta name="review:mode" content="demo">` tag, or a failed `/api/answers` probe (404, network error, non-JSON reply), it runs in demo mode: answers stay in localStorage and the Review menu says so. With the meta tag it makes no `/api` request at all. "Agent CLI preview" (Review menu; also a small link in the top line in demo mode) shows `review answers <site> --latest` and the exact JSON the page submits, updated live. The code is shared with the other templates: edit `templates/_shared/review-demo.js` and run `tools/sync-review-demo.py`, which inlines it between the `review-demo:begin`/`end` markers.
