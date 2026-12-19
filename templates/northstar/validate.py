#!/usr/bin/env python3
"""Validate a north-star file (schema "northstar/1") and derive its status. Python 3.8+, no dependencies.

    python3 validate.py north-star.json [more.json ...]     # exit 1 on any error
    python3 validate.py --derive north-star.json            # also print the derived status

As a module:  errors = validate(obj);  status, reason = derive_status(obj)
See README.md next to this file for the format.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

SCHEMA = "northstar/1"
STATUSES = ("met", "on_track", "at_risk", "off_track", "unknown")
BY = ("llm", "expert", "mixed", "automated", "human")
CONFIDENCE = ("low", "medium", "high")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][0-9:.]+Z?)?$")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _date(x):
    return isinstance(x, str) and bool(DATE_RE.match(x))


def _point(p, ctx, errs, need_date=True):
    if not isinstance(p, dict):
        errs.append(f"{ctx}: must be an object")
        return
    if need_date and not _date(p.get("date")) and not (p.get("date") is None and isinstance(p.get("ref"), str)):
        errs.append(f"{ctx}.date: YYYY-MM-DD required (or, for undated runs, a ref)")
    has_frac = "numerator" in p or "denominator" in p
    if has_frac:
        if not (_num(p.get("numerator")) and _num(p.get("denominator")) and p["denominator"] > 0):
            errs.append(f"{ctx}: numerator and denominator must be numbers, denominator > 0")
    if "value" in p and not _num(p["value"]):
        errs.append(f"{ctx}.value: must be a number")
    if "value" not in p and not has_frac:
        errs.append(f"{ctx}: give value, or numerator and denominator")


def value_of(p, unit="%"):
    """The plotted value of a point: value, else numerator/denominator (x100 when the unit is %)."""
    if p is None:
        return None
    if _num(p.get("value")):
        return float(p["value"])
    if _num(p.get("numerator")) and _num(p.get("denominator")) and p["denominator"]:
        r = p["numerator"] / p["denominator"]
        return r * 100.0 if unit == "%" else r
    return None


def validate(o) -> list[str]:
    errs: list[str] = []
    if not isinstance(o, dict):
        return ["top level must be an object"]
    if o.get("schema") != SCHEMA:
        errs.append(f'schema: must be "{SCHEMA}"')
    for k in ("goal",):
        if not isinstance(o.get(k), str) or not o[k].strip():
            errs.append(f"{k}: non-empty string required")
    m = o.get("metric")
    if not isinstance(m, dict) or not isinstance(m.get("name"), str):
        errs.append("metric: object with a name required")
    else:
        if m.get("direction", "up") not in ("up", "down"):
            errs.append('metric.direction: "up" or "down"')
        if "unit" in m and not isinstance(m["unit"], str):
            errs.append("metric.unit: string")
    t = o.get("target")
    if not isinstance(t, dict) or not _num(t.get("value")):
        errs.append("target.value: number required")
    elif "by" in t and not _date(t["by"]):
        errs.append("target.by: YYYY-MM-DD")
    if "baseline" in o:
        _point(o["baseline"], "baseline", errs, need_date=False)
    if "current" not in o:
        errs.append("current: required")
    else:
        _point(o["current"], "current", errs)
    hist = o.get("history", [])
    if not isinstance(hist, list):
        errs.append("history: list")
    else:
        prev = ""
        for i, p in enumerate(hist):
            _point(p, f"history[{i}]", errs)
            d = p.get("date") if isinstance(p, dict) else None
            if isinstance(d, str) and d < prev:
                errs.append(f"history[{i}]: dates must be oldest first")
            prev = d if isinstance(d, str) else prev
    seen = set()
    for i, s in enumerate(o.get("slices", []) or []):
        ctx = f"slices[{i}]"
        if not isinstance(s, dict):
            errs.append(f"{ctx}: object")
            continue
        if not isinstance(s.get("id"), str) or not isinstance(s.get("label"), str):
            errs.append(f"{ctx}: id and label required")
        if s.get("id") in seen:
            errs.append(f"{ctx}: duplicate id {s.get('id')}")
        seen.add(s.get("id"))
        _point(s, ctx, errs, need_date=False)
    b = o.get("basis")
    if not isinstance(b, dict) or not isinstance(b.get("method"), str):
        errs.append("basis.method: string required (how it was measured)")
    else:
        if b.get("by") not in BY:
            errs.append(f"basis.by: one of {', '.join(BY)}")
        if "confidence" in b and b["confidence"] not in CONFIDENCE:
            errs.append(f"basis.confidence: one of {', '.join(CONFIDENCE)}")
        if "experts" in b and not (isinstance(b["experts"], int) and b["experts"] >= 0):
            errs.append("basis.experts: integer >= 0")
    for i, r in enumerate(o.get("sources", []) or []):
        if not isinstance(r, dict) or not isinstance(r.get("ref"), str):
            errs.append(f"sources[{i}]: object with ref required")
    st = o.get("status")
    if st is not None:
        if not isinstance(st, dict) or st.get("mode") not in ("derived", "explicit"):
            errs.append('status.mode: "derived" or "explicit"')
        elif st["mode"] == "explicit" and st.get("value") not in STATUSES:
            errs.append(f"status.value: one of {', '.join(STATUSES)} (required when explicit)")
        elif "value" in st and st["value"] not in STATUSES:
            errs.append(f"status.value: one of {', '.join(STATUSES)}")
    return errs


def derive_status(o) -> tuple[str, str]:
    """Status from the numbers. Explicit status wins. Rules (also in README.md and the devlog page):
    met       current has reached the target;
    with target.by: progress since the baseline against the share of time used:
              on_track if progress >= time share - 0.10, at_risk if >= time share - 0.25, else off_track;
    without target.by: off_track if the last two history points moved away from the target,
              on_track if progress >= 0.5 and not falling, else at_risk;
    unknown   no current value."""
    st = o.get("status") or {}
    if st.get("mode") == "explicit":
        return st.get("value", "unknown"), st.get("reason", "set explicitly")
    unit = (o.get("metric") or {}).get("unit", "%")
    up = (o.get("metric") or {}).get("direction", "up") == "up"
    cur, tgt = value_of(o.get("current"), unit), (o.get("target") or {}).get("value")
    if cur is None or not _num(tgt):
        return "unknown", "no current value or target"
    sign = 1 if up else -1
    if sign * (cur - tgt) >= 0:
        return "met", "the target is reached"
    hist = o.get("history") or []
    base = value_of(o.get("baseline"), unit)
    if base is None and len(hist) >= 2:
        base = value_of(hist[0], unit)
    if base is None:
        base = 0.0 if up else cur
    span = tgt - base
    prog = (cur - base) / span if span else 0.0
    by = (o.get("target") or {}).get("by")
    if by:
        start = (o.get("baseline") or {}).get("date") or (hist[0]["date"] if hist else None)
        now = (o.get("current") or {}).get("date")
        if start and now:
            d = lambda s: dt.date.fromisoformat(s[:10])
            total = (d(by) - d(start)).days or 1
            share = min(1.0, max(0.0, (d(now) - d(start)).days / total))
            if prog >= share - 0.10:
                return "on_track", f"{prog:.0%} of the way with {share:.0%} of the time used"
            if prog >= share - 0.25:
                return "at_risk", f"{prog:.0%} of the way with {share:.0%} of the time used"
            return "off_track", f"{prog:.0%} of the way with {share:.0%} of the time used"
    falling = False
    if len(hist) >= 2:
        a, b = value_of(hist[-2], unit), value_of(hist[-1], unit)
        falling = a is not None and b is not None and sign * (b - a) < 0
    if falling:
        return "off_track", "the last point moved away from the target"
    if prog >= 0.5:
        return "on_track", f"{prog:.0%} of the way, not falling"
    return "at_risk", f"{prog:.0%} of the way from baseline to target"


def main(argv) -> int:
    derive = "--derive" in argv
    files = [a for a in argv if a != "--derive"]
    if not files:
        print(__doc__)
        return 2
    bad = 0
    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                o = json.load(fh)
        except Exception as e:  # noqa: BLE001
            print(f"{f}: cannot read JSON: {e}")
            bad += 1
            continue
        errs = validate(o)
        for e in errs:
            print(f"{f}: {e}")
        bad += bool(errs)
        if not errs:
            s, r = derive_status(o)
            print(f"{f}: ok" + (f" · status {s} ({r})" if derive else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
