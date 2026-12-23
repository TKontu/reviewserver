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
                 "paragraphs, tables and figures dropped; backlog and tags dropped)")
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
        ents.append(n)
    out["entries"] = ents
    return out


# ---------------------------------------------------------------- checks
def check(d: dict):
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
    errs, warns = check(d)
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
    html = render(d, Path(a.template))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(html, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        sys.stdout.write(html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
