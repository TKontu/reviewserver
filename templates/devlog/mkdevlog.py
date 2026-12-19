#!/usr/bin/env python3
"""Turn a devlog/1 file (JSON, or Markdown with front matter) into a devlog page. Python 3.8+, no dependencies.

    python3 mkdevlog.py devlog.json  -o out/index.html
    python3 mkdevlog.py devlog.md    -o out/index.html
    python3 mkdevlog.py devlog.md    --json           # print the devlog/1 JSON instead
    python3 mkdevlog.py devlog.json  --check          # validate only

The page is index.html next to this script with the data block replaced. A "northstar" given as a path is
read (relative to the input file), checked with ../northstar/validate.py when it is there, and embedded,
so the page works on its own. Figures are not copied: put them next to the output page yourself.

Markdown input (see README.md):

    ---
    {"id": "myproj-devlog", "project": {"name": "myproj", "title": "…"}, "northstar": "docs/north-star.json",
     "backlog": {"open": 12, "done": 40}}
    ---
    ## 2026-12-14 · R14 · Headline that states the finding
    tags: eval, retrieval
    TL;DR: One or two sentences.

    Body paragraphs, "- " list items, ![caption](figs/x.svg), Markdown tables, ### subheads.
    Links: [Review page](https://…), [Another](…)
    ? Question for the operator? [Option A | Option B | Later]
      Optional one-line context for the question.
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


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "x"


# ---------------------------------------------------------------- Markdown → devlog/1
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
    doc = {"schema": "devlog/1", **fm}
    entries = []
    for chunk in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, rest = chunk.partition("\n")
        parts = [p.strip() for p in head.split("·")]
        date = parts[0]
        ref = parts[1] if len(parts) > 2 else ""
        title = parts[-1] if len(parts) > 1 else ""
        e: dict = {"id": _slug(ref or date + "-" + title[:20]), "date": date, "title": title, "body": [], "asks": [], "links": []}
        if ref:
            e["ref"] = ref
        lines = rest.splitlines()
        i, para = 0, []

        def flush():
            if para:
                e["body"].append({"type": "p", "text": " ".join(para)})
                para.clear()

        while i < len(lines):
            ln = lines[i]
            s = ln.strip()
            low = s.lower()
            if not s:
                flush()
            elif re.match(r"^(id|kind|tags):", low):
                k, v = s.split(":", 1)
                k = k.lower()
                e[k] = [t.strip() for t in v.split(",") if t.strip()] if k == "tags" else v.strip()
            elif low.startswith("tl;dr:"):
                flush()
                e["tldr"] = s[6:].strip()
            elif low.startswith("links:"):
                flush()
                for lab, href in re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", s):
                    e["links"].append({"label": lab, "href": href})
            elif s.startswith("? "):
                flush()
                q = s[2:]
                opts = None
                mo = re.search(r"\[([^\]]*\|[^\]]*)\]\s*$", q)
                if mo:
                    opts = [o.strip() for o in mo.group(1).split("|") if o.strip()]
                    q = q[: mo.start()].strip()
                ask = {"id": f"q{len(e['asks']) + 1}", "title": q}
                if opts:
                    ask["options"] = opts
                if i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip():
                    ask["body"] = lines[i + 1].strip()
                    i += 1
                e["asks"].append(ask)
            elif s.startswith("### "):
                flush()
                e["body"].append({"type": "h3", "text": s[4:]})
            elif s.startswith("- ") or s.startswith("* "):
                flush()
                e["body"].append({"type": "li", "text": s[2:]})
            elif s.startswith("> "):
                flush()
                e["body"].append({"type": "quote", "text": s[2:]})
            elif re.match(r"^!\[[^\]]*\]\([^)]+\)$", s):
                flush()
                cap, src = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s).groups()
                e["body"].append({"type": "figure", "src": src, "caption": cap, "alt": cap})
            elif s.startswith("|"):
                flush()
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                    i += 1
                i -= 1
                align = []
                if len(rows) > 1 and all(re.match(r"^:?-+:?$", c) for c in rows[1]):
                    align = ["right" if c.endswith(":") and not c.startswith(":") else "left" for c in rows[1]]
                    rows.pop(1)
                tb = {"type": "table", "columns": rows[0], "rows": rows[1:]}
                if any(a == "right" for a in align):
                    tb["align"] = align
                e["body"].append(tb)
            elif s.startswith("```"):
                flush()
                code = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    code.append(lines[i])
                    i += 1
                e["body"].append({"type": "code", "text": "\n".join(code)})
            else:
                para.append(s)
            i += 1
        flush()
        if not e["asks"]:
            del e["asks"]
        if not e["links"]:
            del e["links"]
        entries.append(e)
    doc["entries"] = entries
    return doc


# ---------------------------------------------------------------- checks
def check(d: dict) -> list[str]:
    errs = []
    if d.get("schema") != "devlog/1":
        errs.append('schema: must be "devlog/1"')
    if not re.match(r"^[A-Za-z0-9._-]{1,128}$", str(d.get("id", ""))):
        errs.append("id: required, [A-Za-z0-9._-] (it is the answers page id)")
    if not isinstance(d.get("project"), dict) or not d["project"].get("name"):
        errs.append("project.name: required")
    b = d.get("backlog")
    if b is not None:
        for k in ("open", "in_progress", "blocked", "done"):
            if k in b and not isinstance(b[k], int):
                errs.append(f"backlog.{k}: integer")
    seen = set()
    for i, e in enumerate(d.get("entries", [])):
        ctx = f"entries[{i}]"
        if not re.match(r"^[A-Za-z0-9_-]+$", str(e.get("id", ""))):
            errs.append(f"{ctx}.id: required, [A-Za-z0-9_-]")
        if e.get("id") in seen:
            errs.append(f"{ctx}.id: duplicate {e.get('id')}")
        seen.add(e.get("id"))
        if not re.match(r"^\d{4}-\d{2}-\d{2}", str(e.get("date", ""))):
            errs.append(f"{ctx}.date: YYYY-MM-DD")
        if not e.get("title") and not e.get("tldr"):
            errs.append(f"{ctx}: title or tldr required")
        for j, blk in enumerate(e.get("body", [])):
            if blk.get("type", "p") not in ("p", "h3", "li", "quote", "code", "figure", "table"):
                errs.append(f"{ctx}.body[{j}].type: unknown {blk.get('type')}")
        ids = set()
        for j, a in enumerate(e.get("asks", [])):
            if not a.get("id") or a["id"] in ids:
                errs.append(f"{ctx}.asks[{j}].id: required and unique in the entry")
            ids.add(a.get("id"))
            if not a.get("title"):
                errs.append(f"{ctx}.asks[{j}].title: required")
    ns = d.get("northstar")
    if isinstance(ns, dict):
        try:
            sys.path.insert(0, str(HERE.parent / "northstar"))
            import validate as nsv  # type: ignore

            errs += [f"northstar: {x}" for x in nsv.validate(ns)]
        except ImportError:
            pass
    return errs


def resolve_northstar(d: dict, base: Path) -> None:
    ns = d.get("northstar")
    if isinstance(ns, str):
        p = (base / ns).resolve()
        d["northstar"] = json.loads(p.read_text(encoding="utf-8"))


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
    ap.add_argument("--json", action="store_true", help="print the devlog/1 JSON")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--template", default=str(TEMPLATE))
    a = ap.parse_args(argv)
    src = Path(a.input)
    text = src.read_text(encoding="utf-8")
    d = json.loads(text) if src.suffix == ".json" else parse_markdown(text)
    resolve_northstar(d, src.parent)
    errs = check(d)
    for e in errs:
        print(f"{src}: {e}", file=sys.stderr)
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
