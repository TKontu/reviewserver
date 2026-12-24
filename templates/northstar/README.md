# northstar: the goal metric (`northstar/2`)

One small JSON file per project with the one number the project steers by. The dev log (`../devlog/`)
shows it as a single line at the top; CI and other pages can read it too. Keep it in the repository next to
the code that measures it, for example `docs/metrics/north-star.json`, and have that code append to
`history`; never type the current value by hand.

```
validate.py    schema check, derived status and the metric-quality warnings (Python 3.8+, no dependencies)
example.json   an invented example
```

```bash
python3 validate.py docs/metrics/north-star.json            # errors exit 1, warnings are printed
python3 validate.py --strict docs/metrics/north-star.json   # warnings exit 1 too (for CI)
```

## Metric rules

`validate.py` checks each rule and prints a warning when one is broken; the dev log page shows the same
warnings under the north star, so a weak metric stays visible.

1. **Exactly one north-star metric**, and it measures the user-visible goal, not activity. Rows processed,
   rounds run, PRs merged, experiments finished are work done, not goals reached. The validator warns on
   `metric.kind: "activity"` and on names that read as activity; if such a name really is an outcome, set
   `metric.kind: "outcome"`.
2. **It has a target and a baseline.** Without a target there is no status; without a baseline, no progress.
3. **The current value is computed, not set by hand.** It is the last point of `history`, written by the
   code that measures it. There is no `current` field.
4. **The status is derived** from target and trend (below). An override (`status.override`) needs a
   `reason`, and the page says that it was set by hand and what the numbers alone would say.
5. **At most 3 guardrails**, each with a threshold. A guardrail is a number that must not get worse while
   chasing the north star (latency, cost, wrong answers). The page shows a guardrail only when it is
   breached.

How it is measured (method, source file, who judged) goes in `measured`; the page keeps it behind a
"How measured" disclosure.

### Bad and good

```jsonc
// Bad: counts work done. It rises every week whether or not users get better answers.
{"goal": "Better support answers.", "metric": {"name": "Benchmark runs completed", "unit": "count"},
 "history": [{"date": "2026-12-14", "value": 14}]}
// validate.py: possible activity metric ("runs"); no target; no baseline; one measurement only; how measured

// Good: measures what the user gets, has a target with a date, a baseline and a measured history.
{"goal": "Nine out of ten support questions get a correct, sourced answer without a hand-off.",
 "metric": {"name": "Questions answered correctly, with a source, without hand-off", "unit": "%", "kind": "outcome"},
 "target": {"value": 90, "by": "2027-03-31"}, "baseline": {"value": 41, "date": "2026-10-01"},
 "history": [{"date": "2026-10-01", "value": 41}, {"date": "2026-12-14", "numerator": 158, "denominator": 220}],
 "measured": {"method": "Frozen benchmark of 220 real questions, LLM judge, 10 % expert spot check", "source": "runs/bench-14/summary.json"}}
```

## Schema

```jsonc
{
  "schema": "northstar/2",
  "goal": "One sentence: what success means for the user.",
  "metric": {"name": "…", "unit": "%", "direction": "up", "kind": "outcome"},
        // unit: "%" (numerator/denominator are shown ×100) or any label ("κ", "ms")
        // direction: "up" (default) or "down"; kind: "outcome" (default) or "activity" (warned)
  "target":   {"value": 90, "by": "2027-03-31"},             // by is optional but gives the pace check
  "baseline": {"value": 41, "date": "2026-10-01"},           // date, or ref for an undated run
  "history":  [{"date": "2026-12-14", "numerator": 158, "denominator": 220, "ref": "run 14"}],
        // oldest first; each point has a date or a ref, and value or numerator + denominator.
        // The last point is the current value; the one before it gives the change shown on the page.
  "measured": {"method": "…", "source": "runs/bench-14/summary.json", "by": "LLM judge plus expert spot check"},
  "guardrails": [{"name": "Answer time, 95th percentile", "value": 470, "threshold": 500, "limit": "max", "unit": "ms"}],
        // at most 3; limit "max" = must stay at or below the threshold, "min" = at or above
  "status": {"override": "at_risk", "reason": "…"}           // optional; omit to derive
}
```

`northstar/1` files are still read: `current` becomes the last history point (warned as set by hand when
it is not already there), `basis` and `sources` become `measured`, `slices` are warned as extra metrics,
`status.mode: "explicit"` becomes an override. Changed from /1: `current`, `slices`, `basis`, `sources`,
`metric.short` and `status.mode` are gone; `measured`, `guardrails` and `metric.kind` are new.

### Derived status

1. **met**: the last value has reached the target (in the metric's direction).
2. With `target.by`: progress = (current − baseline) / (target − baseline), against the share of the time
   from the baseline date to `by` that has passed. **On track** if progress ≥ share − 0.10 and the last
   change was not away from the target; **at risk** if progress ≥ share − 0.25; else **off track**.
3. Without a date: **off track** if the last change moved away from the target, **on track** if progress
   ≥ 0.5, else **at risk**. Without a baseline, the first of two or more history points is used.
4. **unknown**: no measured value, no target, or neither a baseline nor two points.

The same rules run in `validate.py` and in the dev log page.
