#!/usr/bin/env python3
"""Build the static public demo of the review templates into public-demo/ (gitignored).

    tools/build-public-demo.py [BEARING_REVIEW_DIR]     # then: tools/check-public-demo.sh

- copies templates/ (pages, figures, example data; no READMEs, generators or private symlinks);
- adds <meta name="review:mode" content="demo"> to every HTML page, so the pages run in demo mode
  and make no /api request;
- writes the gallery front page (index.html);
- copies the spherical bearing model-review-a example (only what its viewer and report load) from
  BEARING_REVIEW_DIR (default: $BEARING_REVIEW; without it the 3D page shows the flange demo),
  scrubbing source paths; without it, model-review-a shows the flange demo only.
Plain static files: host the folder at the root of any static host.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TPL = REPO / "templates"
OUT = REPO / "public-demo"
GITHUB = "https://github.com/TKontu/reviewserver"
META = '<meta name="review:mode" content="demo">'

# template files that are not part of the public pages
SKIP_NAMES = {"README.md", "link-bearing.sh", "example.md", "index.html.orig"}
SKIP_SUFFIX = {".py", ".md", ".sh", ".gz", ".orig"}
SKIP_DIRS = {"_shared", "bearing"}  # bearing/ is rebuilt below from the source, as real files

# bearing review: what the viewer (index.html) and its report (style-a-report.html) load
BEARING_PAGES = ["index.html", "style-a-report.html"]
BEARING_NEVER = {"bearing_24148.step", "classic.html", "README.md", "report.html"}
# (old, new) text replacements in the bearing pages: source paths and the STEP file are not shipped
BEARING_SCRUB = [
    (re.compile(r'<li><a href="bearing_24148\.step"[^>]*>bearing_24148\.step</a>\s*<span>[^<]*</span></li>'), ""),
    (re.compile(r'\s*<a href="bearing_24148\.step">STEP model</a>'), ""),
    (re.compile(r"Source: /\S+ \("), "Source: the model scripts ("),
    (re.compile(r'(href|src)="[^"]*\.step"'), r'\1="#"'),
]

GALLERY = [
    ("doc-review/", "Document review", "Paper with comment and question bubbles in the margin"),
    ("doc-review/example-dense.html", "Document review: dense example", "150 questions on one page"),
    ("doc-review/example-categories.html", "Document review: categories", "Colour-coded categories with a legend"),
    ("label-review/", "Labelling review", "Batch decisions, one item at a time"),
    ("report/", "Report", "Numbered technical report or study"),
    ("model-review-a/bearing/", "3D model review", "Settings left, results right, report on its own page · example: spherical roller bearing"
        ' (<a href="model-review-a/?demo">simpler flange demo</a>)'),
    ("image-review/", "Image review", "Pins on drawings, renders and plots; before/after slider"),
    ("compare/", "Option comparison", "Alternatives against criteria, one recorded decision"),
    ("dashboard/", "Dashboard", "Key figures, charts, runs; comments and flags on panels"),
    ("diff-review/", "Change review", "Accept, reject or revise each change between two versions"),
    ("devlog/", "Dev log", "One north-star line, open questions, blockers, latest entries"),
]


def index_html(has_bearing: bool) -> str:
    items = []
    for href, name, desc in GALLERY:
        if href.startswith("model-review-a/") and not has_bearing:
            href, desc = "model-review-a/?demo", "Settings left, results right, report on its own page · example: bolted flange"
        items.append(f'<li><a href="{href}">{name}</a><span>{desc}</span></li>')
    li = "\n".join(items)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">{META}<meta name="viewport" content="width=device-width,initial-scale=1"><title>reviewserver · review page templates</title>
<meta name="description" content="Review agent output on clean pages, not in the terminal.">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource-variable/inter/index.css">
<style>body{{margin:0;background:#eef0f3;font:15px/1.5 "Inter Variable",Inter,system-ui,sans-serif;color:#1d2228}}header{{height:52px;display:flex;align-items:center;gap:12px;padding:0 16px;background:#fff;border-bottom:1px solid #dde1e6;font-weight:650}}header .sp{{flex:1}}header a{{font-weight:500;font-size:13.5px}}main{{max-width:760px;margin:24px auto;background:#fffefb;padding:28px 36px;border-radius:4px;box-shadow:0 1px 3px #0001}}h1{{font-size:22px;line-height:1.3;margin:0 0 6px;letter-spacing:-.01em}}.lede{{margin:0 0 6px;color:#3c444d}}.small{{margin:0 0 22px;color:#5b6570;font-size:13.5px}}ul{{padding-left:20px}}a{{color:#0b57a3;font-weight:600;text-decoration:none}}a:hover{{text-decoration:underline}}li{{margin:0 0 12px}}li span{{display:block;color:#5b6570;font-size:13.5px}}li span a{{font-weight:500}}code{{font:13px ui-monospace,'SF Mono',Menlo,Consolas,monospace;background:#eef0f3;padding:1px 5px;border-radius:3px}}@media(max-width:600px){{main{{margin:0;border-radius:0;padding:20px 18px}}}}@media(prefers-color-scheme:dark){{body{{background:#15181c;color:#e4e7eb}}header{{background:#1c2026;border-color:#2c323a}}main{{background:#1f2329}}.lede{{color:#c9ced4}}a{{color:#8cc0ff}}li span,.small{{color:#9aa4ae}}code{{background:#15181c}}}}</style></head>
<body><header>reviewserver<span class="sp"></span><a href="{GITHUB}">GitHub</a></header><main>
<h1>Review agent output on clean pages, not in the terminal</h1>
<p class="lede">Static page templates for reviewing what coding agents produce: documents, labels, reports, 3D models, images, options, dashboards, diffs and dev logs. Answer on the page; the agent reads your answers back as JSON with <code>review answers</code>.</p>
<p class="small">This is a static demo: answers stay in your browser. Open “Agent CLI preview” in a page's Review menu to see what an agent would get. Source and the self-hosted review server: <a href="{GITHUB}">{GITHUB.replace("https://", "")}</a></p>
<ul>
{li}
</ul></main></body></html>
"""


def inject_meta(html: str) -> str:
    if re.search(r'<meta\s+name="review:mode"', html):
        return html
    m = re.search(r"<meta charset=[^>]*>", html, re.I) or re.search(r"<head[^>]*>", html, re.I)
    if not m:
        return META + "\n" + html
    return html[: m.end()] + META + html[m.end():]


def copy_templates() -> None:
    for src in sorted(TPL.rglob("*")):
        rel = src.relative_to(TPL)
        if any(p in SKIP_DIRS for p in rel.parts) or src.is_dir():
            continue
        if rel == Path("index.html") or src.name.startswith(".") or src.name in SKIP_NAMES or src.suffix in SKIP_SUFFIX:
            continue
        dst = OUT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)


def bearing_refs(src: Path) -> set[str]:
    refs: set[str] = set()
    for page in BEARING_PAGES:
        text = (src / page).read_text(encoding="utf-8")
        for m in re.finditer(r'''(?:src|href)="([^"#?:]+)"|fetch\(\s*["'`]([^"'`$]+)["'`]''', text):
            refs.add(m.group(1) or m.group(2))
    out = set()
    for r in refs:
        r = r.lstrip("./") if r.startswith("./") else r
        if r.startswith("style-a/") or r in BEARING_NEVER or r.endswith((".step", ".gz")):
            continue
        if (src / r).is_file():
            out.add(r)
    return out


def copy_bearing(src: Path) -> bool:
    if not all((src / p).is_file() for p in BEARING_PAGES):
        print(f"no bearing review at {src}; the 3D demo is the flange only", file=sys.stderr)
        return False
    dst = OUT / "model-review-a" / "bearing"
    (dst / "style-a").mkdir(parents=True, exist_ok=True)
    files = bearing_refs(src) | set(BEARING_PAGES)
    # grid/<key>.json is fetched by a computed name: ship every grid JSON (not the .gz duplicates)
    files |= {f"grid/{p.name}" for p in (src / "grid").glob("*.json")}
    for rel in sorted(files):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, dst / rel)
    # the template's current CSS and JS, not the bearing's style-a copies; its report CSS from the source
    shutil.copyfile(TPL / "model-review-a" / "model-review.css", dst / "style-a" / "model-review.css")
    shutil.copyfile(TPL / "model-review-a" / "model-review.js", dst / "style-a" / "model-review.js")
    shutil.copyfile(src / "style-a" / "model-report.css", dst / "style-a" / "model-report.css")
    for page in BEARING_PAGES:
        p = dst / page
        t = p.read_text(encoding="utf-8")
        for pat, rep in BEARING_SCRUB:
            t = pat.sub(rep, t)
        p.write_text(t, encoding="utf-8")
    print(f"bearing: {len(files)} files from the source + 3 style files")
    return True


def main() -> int:
    default = os.environ.get("BEARING_REVIEW") or ""
    bearing_src = Path(sys.argv[1] if len(sys.argv) > 1 else default)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    copy_templates()
    has_bearing = copy_bearing(bearing_src)
    (OUT / "index.html").write_text(index_html(has_bearing), encoding="utf-8")
    for p in OUT.rglob("*.html"):
        t = p.read_text(encoding="utf-8")
        p.write_text(inject_meta(t), encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    n = sum(1 for p in OUT.rglob("*") if p.is_file())
    print(f"built {OUT} : {n} files, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
