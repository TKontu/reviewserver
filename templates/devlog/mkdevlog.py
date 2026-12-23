#!/usr/bin/env python3
"""Turn a dev log (devlog/2 JSON, older devlog/1 JSON, or Markdown) into a devlog page.
Python 3.8+, no dependencies.

    python3 mkdevlog.py devlog.json -o out/index.html
    python3 mkdevlog.py devlog.md   -o out/index.html
    python3 mkdevlog.py devlog.md   --json          # print the normalised devlog/2 JSON instead
    python3 mkdevlog.py devlog.json --check         # validate only; errors exit 1, warnings are printed

The page is index.html next to this script with its data block replaced. A "northstar" given as a path is
read (relative to the input file), checked with ../northstar/validate.py and embedded, together with the
metric-quality warnings, which the page shows under the north star. devlog/1 input is converted (see README).

Markdown input:

    ---
    {"id": "myproj-devlog", "project": {"name": "myproj", "title": "…"}, "northstar": "docs/north-star.json"}
    ---
    ! Blocked: one line on what is blocked and on whom.       (before the first entry: page-level)
    ## 2026-12-14 · R14 · One sentence on the outcome
    - at most three points
    Links: [Review page](https://…), [PR 212](https://…)
    ? Question for the operator? [Option A | Option B | Later]
      Optional one-line context.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "index.html"
DATA_RE = re.compile(r'(<script type="application/json" id="devlog-data">)(.*?)(</script>)', re.S)
SCHEMA = "devlog/2"
sys.path.insert(0, str(HERE.parent / "northstar"))
try:
    import validate as nsv  # type: ignore
except ImportError:  # the page still renders; status is derived in the browser
    nsv = None

ACTIVITY_HEAD = re.compile(r"^(ran|run|worked|working|started|continued|added|implemented|refactored|merged|"
                           r"updated|wrote|investigated|looked|tried|round \d+|increment \d+)\b", re.I)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "x"


def _first_sentence(s: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", s.strip())
    return (m.group(1) if m else s).strip()


# ---------------------------------------------------------------- Markdown -> devlog/2
def _ask_line(q: str, n: int) -> dict:
    opts = None
    mo = re.search(r"\[([^\]]*\|[^\]]*)\]\s*$", q)
    if mo:
        opts = [o.strip() for o in mo.group(1).split("|") if o.strip()]
        q = q[: mo.start()].strip()
    a = {"id": f"q{n}", "title": q}
    if opts:
        a["options"] = opts
    return a


def _risk_line(s: str) -> dict:
    m = re.match(r"^!\s*(blocked|risk)\s*:\s*(.*)$", s, re.I)
    if m:
        return {"kind": m.group(1).lower(), "text": m.group(2).strip()}
    return {"kind": "risk", "text": s[1:].strip()}


def parse_markdown(text: str) -> dict:
    fm: dict = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if m:
        raw = m.group(1).strip()
        if raw.startswith("{"):
            fm = json.loads(raw)
        else:  # flat "key: value" lines; dotted keys make objects (project.name: x)
            for line in raw.splitlines():
                if ":" in line and not line.lstrip().startswith("#"):
                    k, v = line.split(":", 1)
                    cur = fm
                    parts = k.strip().split(".")
                    for p in parts[:-1]:
                        cur = cur.setdefault(p, {})
                    cur[parts[-1]] = v.strip()
        text = text[m.end():]
    doc = {"schema": SCHEMA, **fm}
    chunks = re.split(r"^## ", text, flags=re.M)
    risks = list(doc.get("risks") or [])
    for ln in chunks[0].splitlines():
        if ln.strip().startswith("!"):
            risks.append(_risk_line(ln.strip()))
    if risks:
        doc["risks"] = risks
    entries = []
    for chunk in chunks[1:]:
        head, _, rest = chunk.partition("\n")
        parts = [p.strip() for p in head.split("·")]
        ref = parts[1] if len(parts) > 2 else ""
        e: dict = {"id": _slug(ref or parts[0] + "-" + parts[-1][:20]), "date": parts[0],
                   "headline": parts[-1] if len(parts) > 1 else "", "points": [], "links": [], "asks": []}
        if ref:
            e["ref"] = ref
        lines = rest.splitlines()
        i = 0
        while i < len(lines):
            s = lines[i].strip()
            if s.lower().startswith("id:"):
                e["id"] = s[3:].strip()
            elif s.lower().startswith("links:"):
                e["links"] += [{"label": lab, "href": h} for lab, h in re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", s)]
            elif s.startswith("? "):
                a = _ask_line(s[2:], len(e["asks"]) + 1)
                if i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip():
                    a["body"] = lines[i + 1].strip()
                    i += 1
                e["asks"].append(a)
            elif s.startswith("!"):
                doc.setdefault("risks", []).append(dict(_risk_line(s), entry=e["id"]))
            elif re.match(r"^!\[[^\]]*\]\([^)\s]+\)$", s):
                cap, fsrc = re.match(r"^!\[([^\]]*)\]\(([^)\s]+)\)$", s).groups()
                e.setdefault("figures", []).append({"src": fsrc, "alt": cap, "caption": cap})
            elif s.startswith("- ") or s.startswith("* "):
                e["points"].append(s[2:])
            elif s and not e["points"] and not e.get("headline"):
                e["headline"] = s
            i += 1
        for k in ("links", "asks", "points"):
            if not e[k]:
                del e[k]
        entries.append(e)
    doc["entries"] = entries
    return doc


# ---------------------------------------------------------------- devlog/1 -> devlog/2
def upgrade(d: dict, notes: list) -> dict:
    if d.get("schema") != "devlog/1":
        return d
    notes.append("input is devlog/1: converted (title -> headline; TL;DR and list items -> points; "
                 "figures -> figures (first 2); paragraphs and tables dropped; backlog and tags dropped)")
    out = {k: v for k, v in d.items() if k not in ("backlog", "tags", "option_hints", "entries")}
    out["schema"] = SCHEMA
    ents = []
    for e in d.get("entries", []):
        n = {k: e[k] for k in ("id", "date", "ref", "links", "asks") if k in e}
        tl = (e.get("tldr") or "").strip()
        n["headline"] = e.get("title") or _first_sentence(tl)
        pts = []
        if tl and e.get("title"):
            pts.append(tl)
        pts += [b.get("text", "") for b in e.get("body", []) if b.get("type") == "li"]
        if pts:
            n["points"] = pts[:3]
        figs = [{k: b[k] for k in ("src", "alt", "caption") if b.get(k)} for b in e.get("body", []) if b.get("type") == "figure" and b.get("src")]
        if figs:
            n["figures"] = figs[:2]
        ents.append(n)
    out["entries"] = ents
    return out


# ---------------------------------------------------------------- checks
def check(d: dict, base: Path = None):
    """Return (errors, warnings). Warnings cover the log; north-star warnings are under northstar_checks."""
    errs, warns = [], []
    if d.get("schema") != SCHEMA:
        errs.append(f'schema: must be "{SCHEMA}"')
    if not re.match(r"^[A-Za-z0-9._-]{1,128}$", str(d.get("id", ""))):
        errs.append("id: required, [A-Za-z0-9._-] (it is the answers page id)")
    if not isinstance(d.get("project"), dict) or not d["project"].get("name"):
        errs.append("project.name: required")
    seen = set()
    for i, e in enumerate(d.get("entries", [])):
        ctx = f"entries[{i}] {e.get('id', '')}"
        if not re.match(r"^[A-Za-z0-9_.-]+$", str(e.get("id", ""))):
            errs.append(f"{ctx}: id required, [A-Za-z0-9_.-]")
        if e.get("id") in seen:
            errs.append(f"{ctx}: duplicate id")
        seen.add(e.get("id"))
        if not re.match(r"^\d{4}-\d{2}-\d{2}", str(e.get("date", ""))):
            errs.append(f"{ctx}.date: YYYY-MM-DD")
        h = e.get("headline", "")
        if not h:
            errs.append(f"{ctx}: headline required")
        elif len(h) > 160:
            warns.append(f"{ctx}: headline is {len(h)} characters; one sentence of outcome")
        elif ACTIVITY_HEAD.match(h):
            warns.append(f'{ctx}: headline reads as activity ("{h[:40]}…"); state what changed for the goal')
        for k, pt in enumerate((e.get("points") or [])[:3]):
            if len(pt) > 280:
                warns.append(f"{ctx}: point {k + 1} is {len(pt)} characters; keep points to one line of outcome")
        figs = e.get("figures") or []
        if len(figs) > 2:
            warns.append(f"{ctx}: {len(figs)} figures; the page shows the first 2")
        for k, f in enumerate(figs):
            if not isinstance(f, dict) or not f.get("src"):
                errs.append(f"{ctx}.figures[{k}]: src required")
                continue
            if not f.get("alt"):
                warns.append(f"{ctx}.figures[{k}]: no alt text")
            src_ = f["src"]
            if base is not None and not re.match(r"^(https?:|data:|/)", src_) and not (base / src_.split("#")[0].split("?")[0]).exists():
                warns.append(f"{ctx}.figures[{k}]: file not found: {src_} (relative to {base})")
        if len(e.get("points") or []) > 3:
            warns.append(f"{ctx}: {len(e['points'])} points; the page shows the first 3")
        ids = set()
        for j, a in enumerate(e.get("asks", [])):
            if not a.get("id") or a["id"] in ids:
                errs.append(f"{ctx}.asks[{j}].id: required and unique in the entry")
            ids.add(a.get("id"))
            if not a.get("title"):
                errs.append(f"{ctx}.asks[{j}].title: required")
    for j, a in enumerate(d.get("asks", []) or []):
        if not a.get("id") or not a.get("title"):
            errs.append(f"asks[{j}]: id and title required")
    for j, r in enumerate(d.get("risks", []) or []):
        if not isinstance(r, dict) or not r.get("text"):
            errs.append(f"risks[{j}]: text required")
        elif r.get("kind", "risk") not in ("blocked", "risk"):
            errs.append(f'risks[{j}].kind: "blocked" or "risk"')
    n = len(d.get("entries", []))
    if n > 50:
        warns.append(f"{n} entries: move old ones out of the input (the page archives them, but the file keeps growing)")
    ref = str((d.get("project") or {}).get("updated") or __import__("datetime").date.today().isoformat())[:10]
    for j, r in enumerate(d.get("risks", []) or []):
        last = str(r.get("updated") or r.get("since") or "")[:10] if isinstance(r, dict) else ""
        if re.match(r"^\d{4}-\d{2}-\d{2}$", last) and re.match(r"^\d{4}-\d{2}-\d{2}$", ref):
            import datetime as _dt
            age = (_dt.date.fromisoformat(ref) - _dt.date.fromisoformat(last)).days
            if age > 30:
                warns.append(f"risks[{j}]: {age} days without an update; resolve it, or set risks[{j}].updated")
    for k in ("unfolded", "earlier_max"):
        if k in d and not (isinstance(d[k], int) and d[k] >= 0):
            errs.append(f"{k}: integer >= 0")
    ns = d.get("northstar")
    if isinstance(ns, dict) and nsv:
        errs += [f"northstar: {x}" for x in nsv.validate(ns)]
    return errs, warns


def resolve_northstar(d: dict, base: Path) -> None:
    ns = d.get("northstar")
    if isinstance(ns, str):
        d["northstar"] = json.loads((base / ns).resolve().read_text(encoding="utf-8"))


def prepare(d: dict, base: Path = Path(".")):
    """Normalise to devlog/2, embed the north star (as northstar/2) and its checks. Returns (doc, errors, warnings)."""
    notes: list = []
    d = upgrade(d, notes)
    resolve_northstar(d, base)
    errs, warns = check(d, base)
    warns = notes + warns
    ns = d.get("northstar")
    if isinstance(ns, dict) and nsv and not any(e.startswith("northstar:") for e in errs):
        d["northstar_checks"] = nsv.warnings(ns)
        d["northstar"] = {k: v for k, v in nsv.upgrade(ns).items() if k != "_v1"}
    return d, errs, warns


def render(d: dict, template: Path = TEMPLATE) -> str:
    html = template.read_text(encoding="utf-8")
    data = json.dumps(d, ensure_ascii=False, indent=1).replace("</", "<\\/")
    out, n = DATA_RE.subn(lambda m: m.group(1) + "\n" + data + "\n" + m.group(3), html, count=1)
    if n != 1:
        raise SystemExit("template has no devlog-data block")
    title = re.sub(r"[<&]", "", (d.get("project") or {}).get("name", "Development log")) + " · dev log"
    return out.replace("<title>Development log</title>", f"<title>{title}</title>", 1)


MON = "January February March April May June July August September October November December".split()


def archive_html(d: dict) -> str:
    """Older entries (past unfolded + earlier_max), one line each under month headings, in the page's style."""
    import html as H
    es = sorted(d.get("entries", []), key=lambda e: e.get("date", ""), reverse=True)
    old = es[int(d.get("unfolded", 2)) + int(d.get("earlier_max", 5)):]
    name = H.escape((d.get("project") or {}).get("name", "Dev log"))
    rows, month = [], None
    for e in old:
        m = e.get("date", "")[:7]
        if m != month:
            month = m
            y, mo = (m.split("-") + ["", ""])[:2]
            rows.append(f"<h2>{MON[int(mo) - 1] if mo.isdigit() else ''} {y}</h2>")
        lk = (e.get("links") or [{}])[0]
        a = f' <a href="{H.escape(lk["href"])}">{H.escape(lk.get("label", "evidence"))}</a>' if lk.get("href", "").startswith(("http", "/", ".")) or (lk.get("href") and ":" not in lk["href"]) else ""
        rows.append(f'<p><span class="w">{H.escape(e.get("date", ""))}{" · " + H.escape(e["ref"]) if e.get("ref") else ""}</span>'
                    f'<span>{H.escape(e.get("headline", ""))}{a}</span></p>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} · dev log archive</title><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource-variable/inter/index.css">
<style>:root{{--bg:#eef0f3;--paper:#fffefb;--ink:#1d2228;--muted:#5b6570;--line:#dde1e6;--rule:#e6e3dc;--chrome:#fff;--link:#0b57a3}}
@media (prefers-color-scheme:dark){{:root{{--bg:#15181c;--paper:#1f2329;--ink:#e4e7eb;--muted:#9aa4ae;--line:#2c323a;--rule:#2c323a;--chrome:#1c2026;--link:#8cc0ff}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Inter Variable",system-ui,sans-serif}}a{{color:var(--link);font-weight:600;text-decoration:none}}
header{{height:52px;display:flex;align-items:center;gap:12px;padding:0 16px;background:var(--chrome);border-bottom:1px solid var(--line);font-weight:650}}
main{{max-width:760px;margin:24px auto 48px;background:var(--paper);padding:28px 36px;border-radius:4px;box-shadow:0 1px 3px #0001}}
h1{{font-size:22px;margin:0 0 4px}}h2{{font-size:17px;font-weight:650;margin:32px 0 8px;padding-top:14px;border-top:1px solid var(--ink)}}
p{{margin:0;padding:7px 0;border-bottom:1px solid var(--rule);display:grid;grid-template-columns:9em 1fr;gap:12px;font-size:14px}}
.w{{color:var(--muted);font-size:13px;font-weight:600;font-variant-numeric:tabular-nums}}.meta{{display:block;border:0;color:var(--muted);font-size:13.5px}}
@media (max-width:760px){{main{{margin:0;padding:20px 16px}}p{{grid-template-columns:1fr;gap:0}}}}</style></head>
<body><header>{name} <span style="color:var(--muted);font-weight:400;font-size:13.5px">dev log archive</span></header><main>
<h1>Older entries</h1><p class="meta"><a href="index.html">← Back to the dev log</a> · {len(old)} entries</p>
{"".join(rows)}</main></body></html>
"""


def write_page(d: dict, out: Path, template: Path = TEMPLATE) -> None:
    """Write the page, and archive.html next to it when more than 20 entries are past the Earlier cap."""
    older = len(d.get("entries", [])) - int(d.get("unfolded", 2)) - int(d.get("earlier_max", 5))
    out.parent.mkdir(parents=True, exist_ok=True)
    if older > 20:
        d["archive"] = "archive.html"
        (out.parent / "archive.html").write_text(archive_html(d), encoding="utf-8")
        print(f"wrote {out.parent / 'archive.html'} ({older} entries)")
    out.write_text(render(d, template), encoding="utf-8")
    print(f"wrote {out}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("-o", "--out", help="output HTML (default: stdout)")
    ap.add_argument("--json", action="store_true", help="print the normalised devlog/2 JSON")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--template", default=str(TEMPLATE))
    a = ap.parse_args(argv)
    src = Path(a.input)
    text = src.read_text(encoding="utf-8")
    d = json.loads(text) if src.suffix == ".json" else parse_markdown(text)
    d, errs, warns = prepare(d, src.parent)
    for e in errs:
        print(f"{src}: error: {e}", file=sys.stderr)
    for w in warns + [f"north star: {x}" for x in d.get("northstar_checks", [])]:
        print(f"{src}: warning: {w}", file=sys.stderr)
    if errs:
        return 1
    if a.check:
        print(f"{src}: ok ({len(d.get('entries', []))} entries)")
        return 0
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0
    if a.out:
        write_page(d, Path(a.out), Path(a.template))
    else:
        sys.stdout.write(render(d, Path(a.template)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
