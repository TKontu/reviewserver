# northstar: the goal-metric file (`northstar/1`)

One small JSON file per project that states the one number the project steers by. The devlog page
(`../devlog/`) shows it as its top card; anything else (CI, dashboards, planners) can read it too.
Keep it in the repository next to the code that measures it, for example `docs/metrics/north-star.json`.

```
validate.py    checks a file and derives its status (Python 3.8+, no dependencies)
example.json   an invented example
```

```bash
python3 validate.py --derive docs/metrics/north-star.json
```

## Schema

```jsonc
{
  "schema": "northstar/1",
  "goal": "One sentence: what success means.",
  "metric": {"name": "Correct sourced answers", "unit": "%", "direction": "up", "short": "Answered"},
                                   // unit: "%" (fractions are shown ×100), or any label ("κ", "count", "ms")
                                   // direction: "up" (higher is better, default) or "down"
  "target":   {"value": 90, "by": "2027-03-31", "label": "optional text, e.g. 8 / 8 gates"},
  "baseline": {"value": 41, "date": "2026-10-01", "note": "optional"},          // optional; date or ref
  "current":  {"date": "2026-12-14", "numerator": 158, "denominator": 220, "label": "optional"},
                                   // a point: value, or numerator + denominator
  "history":  [{"date": "2026-10-01", "value": 41}, {"ref": "MV-84", "value": 0.72}],
                                   // oldest first; each point has a date, or (undated runs) a ref
  "slices":   [{"id": "billing", "label": "Billing", "numerator": 71, "denominator": 84,
                "target": 90, "source_ref": "runs/14.json", "note": "optional"}],     // optional breakdowns
  "basis":    {"method": "How it was measured.", "by": "llm", "experts": 0, "confidence": "medium"},
                                   // by: llm | expert | mixed | automated | human; confidence: low | medium | high
  "sources":  [{"label": "Benchmark run 14", "ref": "runs/bench-14/summary.json", "href": "optional URL"}],
  "status":   {"mode": "derived"}  // or {"mode": "explicit", "value": "at_risk", "reason": "…"}
                                   // values: met | on_track | at_risk | off_track | unknown
  // "extra": {...}                // anything project-specific; ignored by the tools
}
```

### Derived status

`status.mode: "explicit"` wins (give a reason). Otherwise, in this order:

1. **met**: the current value has reached the target (in the metric's direction).
2. With `target.by`: progress = (current − baseline) / (target − baseline), against the share of the
   time from the baseline date to `by` that has passed. **on track** if progress ≥ share − 0.10,
   **at risk** if ≥ share − 0.25, else **off track**.
3. Without a date: **off track** if the last history point moved away from the target, **on track** if
   progress ≥ 0.5, else **at risk**. The baseline is `baseline`, else the first of two or more history
   points, else 0.
4. **unknown**: no current value or no target.

The same rules are implemented in `validate.py` and in the devlog page.

Use an explicit status when the number alone misleads, for example when the metric has reached its bar
but the goal it stands for has not.
