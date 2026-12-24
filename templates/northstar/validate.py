#!/usr/bin/env python3
"""Validate a north-star file (schema "northstar/2", also reads "northstar/1"), derive its status and
check the metric-quality rules. Python 3.8+, no dependencies.

    python3 validate.py north-star.json [more.json ...]   # errors exit 1; warnings are printed, exit 0
    python3 validate.py --strict north-star.json          # warnings also exit 1

As a module:
    errs = validate(obj)            # schema errors
    warns = warnings(obj)           # metric-quality warnings (the rules in README.md)
    ns = upgrade(obj)               # northstar/1 -> northstar/2 (no-op for /2)
    status, reason = derive_status(obj)
    s = summary(obj)                # current, previous, change, status, breached guardrails: what the page shows
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

SCHEMA = "northstar/2"
STATUSES = ("met", "on_track", "at_risk", "off_track", "unknown")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][0-9:.]+Z?)?$")
# Words that make a metric name read as activity (work done) rather than outcome (goal reached).
ACTIVITY_RE = re.compile(
    r"\b(rows?|records?|documents? processed|items?|rounds?|runs?|trials?|iterations?|PRs?|pull requests?|commits?|"
    r"merged|processed|ingested|tasks?|tickets?|issues?|backlog|lines of code|LOC|hours (?:spent|worked|logged)|builds?|experiments?|"
    r"deploys?|deployments?|story points|velocity)\b", re.I)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _date(x):
    return isinstance(x, str) and bool(DATE_RE.match(x))


def value_of(p, unit="%"):
    """A point's value: value, else numerator/denominator (x100 when the unit is %)."""
    if not isinstance(p, dict):
        return None
    if _num(p.get("value")):
        return float(p["value"])
    if _num(p.get("numerator")) and _num(p.get("denominator")) and p["denominator"]:
        r = p["numerator"] / p["denominator"]
        return r * 100.0 if unit == "%" else r
    return None


# ---------------------------------------------------------------- northstar/1 -> /2
def upgrade(o):
    """Return a northstar/2 view of a northstar/1 object. The /1 fields that /2 dropped move into
    `measured` (basis, sources) or are noted in `_v1` so that warnings() can name them."""
    if not isinstance(o, dict) or o.get("schema") != "northstar/1":
        return o
    n = {k: o[k] for k in ("goal", "target", "baseline", "history", "guardrails", "extra") if k in o}
    n["schema"] = SCHEMA
    m = dict(o.get("metric") or {})
    m.pop("short", None)
    n["metric"] = m
    hist = [dict(p) for p in (o.get("history") or []) if isinstance(p, dict)]
    cur = o.get("current")
    v1 = {}
    if isinstance(cur, dict):
        last = hist[-1] if hist else None
        same = last is not None and value_of(last) == value_of(cur) and (last.get("date") == cur.get("date") or not cur.get("date"))
        if not same:
            hist.append({k: cur[k] for k in ("date", "ref", "value", "numerator", "denominator", "label") if k in cur})
            v1["current_by_hand"] = True
    n["history"] = hist
    b = o.get("basis") or {}
    meas = {}
    if b.get("method"):
        meas["method"] = b["method"]
    if b.get("by"):
        meas["by"] = b["by"] + (f", {b['experts']} expert(s)" if b.get("experts") else "") + (f", confidence {b['confidence']}" if b.get("confidence") else "")
    srcs = o.get("sources") or []
    if srcs:
        meas["source"] = ", ".join(s.get("ref", "") for s in srcs if isinstance(s, dict))
    if meas:
        n["measured"] = meas
    if o.get("slices"):
        v1["slices"] = len(o["slices"])
    st = o.get("status") or {}
    if st.get("mode") == "explicit":
        n["status"] = {"override": st.get("value"), "reason": st.get("reason", "")}
    if v1:
        n["_v1"] = v1
    return n


# ---------------------------------------------------------------- schema errors
def _point(p, ctx, errs, need_when=True):
    if not isinstance(p, dict):
        errs.append(f"{ctx}: must be an object")
        return
    if need_when and not _date(p.get("date")) and not isinstance(p.get("ref"), str):
        errs.append(f"{ctx}: a date (YYYY-MM-DD) or, for undated runs, a ref is required")
    if "date" in p and p["date"] is not None and not _date(p["date"]):
        errs.append(f"{ctx}.date: YYYY-MM-DD")
    frac = "numerator" in p or "denominator" in p
    if frac and not (_num(p.get("numerator")) and _num(p.get("denominator")) and p["denominator"] > 0):
        errs.append(f"{ctx}: numerator and denominator must be numbers, denominator > 0")
    if "value" in p and not _num(p["value"]):
        errs.append(f"{ctx}.value: number")
    if "value" not in p and not frac:
        errs.append(f"{ctx}: give value, or numerator and denominator")


def validate(o) -> list:
    if not isinstance(o, dict):
        return ["top level must be an object"]
    if o.get("schema") not in (SCHEMA, "northstar/1"):
        return [f'schema: must be "{SCHEMA}" (or the older "northstar/1")']
    if o.get("schema") == "northstar/1" and "current" in o:
        _point(o["current"], "current", e1 := [])
        if e1:
            return e1
    o = upgrade(o)
    errs = []
    if not isinstance(o.get("goal"), str) or not o["goal"].strip():
        errs.append("goal: one sentence required")
    m = o.get("metric")
    if isinstance(m, list):
        errs.append("metric: exactly one north-star metric (an object, not a list)")
    elif not isinstance(m, dict) or not isinstance(m.get("name"), str):
        errs.append("metric: object with a name required")
    else:
        if m.get("direction", "up") not in ("up", "down"):
            errs.append('metric.direction: "up" or "down"')
        if "unit" in m and not isinstance(m["unit"], str):
            errs.append("metric.unit: string")
        if m.get("kind", "outcome") not in ("outcome", "activity"):
            errs.append('metric.kind: "outcome" or "activity"')
    if "current" in o:
        errs.append("current: not allowed in northstar/2; the current value is the last history point")
    t = o.get("target")
    if t is not None:
        if not isinstance(t, dict) or not _num(t.get("value")):
            errs.append("target.value: number")
        elif "by" in t and not _date(t["by"]):
            errs.append("target.by: YYYY-MM-DD")
    if "baseline" in o:
        _point(o["baseline"], "baseline", errs, need_when=False)
    hist = o.get("history")
    if not isinstance(hist, list):
        errs.append("history: list of measured points, oldest first")
    else:
        prev = ""
        for i, p in enumerate(hist):
            _point(p, f"history[{i}]", errs)
            d = p.get("date") if isinstance(p, dict) else None
            if isinstance(d, str):
                if d < prev:
                    errs.append(f"history[{i}]: dates must be oldest first")
                prev = d
    for i, g in enumerate(o.get("guardrails") or []):
        ctx = f"guardrails[{i}]"
        if not isinstance(g, dict) or not isinstance(g.get("name"), str):
            errs.append(f"{ctx}: object with a name required")
            continue
        if "value" in g and not _num(g["value"]):
            errs.append(f"{ctx}.value: number")
        if "threshold" in g and not _num(g["threshold"]):
            errs.append(f"{ctx}.threshold: number")
        if g.get("limit", "max") not in ("max", "min"):
            errs.append(f'{ctx}.limit: "max" (value must stay at or below) or "min"')
    st = o.get("status")
    if st is not None:
        if not isinstance(st, dict):
            errs.append("status: object")
        elif "override" in st and st["override"] not in STATUSES:
            errs.append(f"status.override: one of {', '.join(STATUSES)}")
    if "measured" in o and not isinstance(o["measured"], dict):
        errs.append("measured: object")
    return errs


# ---------------------------------------------------------------- derived status and summary
def _d(s):
    return dt.date.fromisoformat(s[:10])


def derived_status(o):
    """Status from target and trend, ignoring any override."""
    o = upgrade(o)
    m = o.get("metric") or {}
    unit, up = m.get("unit", "%"), m.get("direction", "up") == "up"
    hist = [p for p in (o.get("history") or []) if value_of(p, unit) is not None]
    tgt = (o.get("target") or {}).get("value")
    if not hist or not _num(tgt):
        return "unknown", "no measured value" if not hist else "no target"
    cur = value_of(hist[-1], unit)
    sign = 1 if up else -1
    if sign * (cur - tgt) >= 0:
        return "met", "the target is reached"
    base = value_of(o.get("baseline"), unit)
    if base is None:
        base = value_of(hist[0], unit) if len(hist) >= 2 else None
    if base is None:
        return "unknown", "no baseline and only one measurement"
    span = tgt - base
    prog = (cur - base) / span if span else 0.0
    falling = len(hist) >= 2 and sign * (cur - value_of(hist[-2], unit)) < 0
    by = (o.get("target") or {}).get("by")
    start = (o.get("baseline") or {}).get("date") or hist[0].get("date")
    now = hist[-1].get("date")
    if by and start and now:
        total = (_d(by) - _d(start)).days or 1
        share = min(1.0, max(0.0, (_d(now) - _d(start)).days / total))
        why = f"{prog:.0%} of the way with {share:.0%} of the time used"
        if falling:
            why += ", last change away from the target"
        if prog >= share - 0.10 and not falling:
            return "on_track", why
        if prog >= share - 0.25:
            return "at_risk", why
        return "off_track", why
    if falling:
        return "off_track", "the last change moved away from the target"
    if prog >= 0.5:
        return "on_track", f"{prog:.0%} of the way, not falling"
    return "at_risk", f"{prog:.0%} of the way from baseline to target"


def derive_status(o):
    o = upgrade(o)
    st = o.get("status") or {}
    if st.get("override") in STATUSES:
        return st["override"], st.get("reason") or "set by hand (no reason given)"
    return derived_status(o)


def breached(o):
    out = []
    for g in upgrade(o).get("guardrails") or []:
        if not (_num(g.get("value")) and _num(g.get("threshold"))):
            continue
        hi = g.get("limit", "max") == "max"
        if (g["value"] > g["threshold"]) if hi else (g["value"] < g["threshold"]):
            out.append(g)
    return out


def summary(o):
    o = upgrade(o)
    unit = (o.get("metric") or {}).get("unit", "%")
    hist = [p for p in (o.get("history") or []) if value_of(p, unit) is not None]
    cur = value_of(hist[-1], unit) if hist else None
    prev = value_of(hist[-2], unit) if len(hist) >= 2 else None
    s, why = derive_status(o)
    return {"current": cur, "current_point": hist[-1] if hist else None, "previous": prev,
            "previous_point": hist[-2] if len(hist) >= 2 else None,
            "change": None if cur is None or prev is None else cur - prev,
            "status": s, "reason": why, "derived": derived_status(o)[0], "breached": breached(o)}


# ---------------------------------------------------------------- metric-quality warnings
def warnings(o) -> list:
    """The metric-quality rules of README.md. Each is a warning, not an error: a page still renders."""
    o0, o = o, upgrade(o)
    w = []
    m = o.get("metric") or {}
    v1 = o.get("_v1") or {}
    if o0.get("schema") == "northstar/1":
        w.append("schema northstar/1: upgrade to northstar/2 (one metric, computed current value)")
    if v1.get("slices"):
        w.append(f"one north star: {v1['slices']} slices are extra metrics; keep the one that is the goal and drop the rest (or make up to 3 guardrails)")
    name = m.get("name", "")
    hit = ACTIVITY_RE.search(name) if isinstance(name, str) else None
    if m.get("kind") == "activity":
        w.append(f'activity metric: "{name}" counts work done, not the goal reached; measure the user-visible outcome')
    elif hit and m.get("kind") != "outcome":
        w.append(f'possible activity metric: "{name}" ("{hit.group(0)}"); a north star measures the user-visible outcome. '
                 'If it does, set metric.kind: "outcome"')
    if not _num((o.get("target") or {}).get("value")):
        w.append("no target: give target.value (and target.by), or the status cannot be derived")
    if value_of(o.get("baseline"), m.get("unit", "%")) is None:
        w.append("no baseline: give baseline.value with a date or ref, so progress can be measured")
    hist = [p for p in (o.get("history") or []) if value_of(p, m.get("unit", "%")) is not None]
    if not hist:
        w.append("no measured value: the current value is the last history point and there is none")
    elif len(hist) < 2:
        w.append("one measurement only: no trend and no change since the last entry")
    if v1.get("current_by_hand"):
        w.append("current value set by hand: it is not in the history; write measured points to history and let the tools take the last")
    if hist and not any(k in (o.get("measured") or {}) for k in ("method", "source")):
        w.append("how measured: give measured.method and measured.source, so the value can be recomputed")
    st = o.get("status") or {}
    if st.get("override"):
        if not (st.get("reason") or "").strip():
            w.append("status override without a reason")
        d = derived_status(o)[0]
        if d != st["override"]:
            w.append(f"status overridden: {st['override'].replace('_', ' ')} by hand, derived from the numbers: {d.replace('_', ' ')}"
                     + (" (the metric may not measure the goal)" if d == "met" else ""))
    g = o.get("guardrails") or []
    if len(g) > 3:
        w.append(f"{len(g)} guardrails: at most 3")
    for i, x in enumerate(g):
        if isinstance(x, dict) and not _num(x.get("threshold")):
            w.append(f"guardrails[{i}] {x.get('name', '')}: no threshold")
    return w


def main(argv) -> int:
    strict = "--strict" in argv
    files = [a for a in argv if not a.startswith("--")]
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
            print(f"{f}: error: {e}")
        if errs:
            bad += 1
            continue
        ws = warnings(o)
        for x in ws:
            print(f"{f}: warning: {x}")
        s = summary(o)
        print(f"{f}: ok · status {s['status'].replace('_', ' ')} ({s['reason']})" + (f" · {len(ws)} warning(s)" if ws else ""))
        bad += bool(strict and ws)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
