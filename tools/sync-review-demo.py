#!/usr/bin/env python3
"""Inline templates/_shared/review-demo.js into every answer-collecting template.

The templates are self-contained single files (a page is made by copying one file), so the shared
demo-mode / CLI-preview code is pasted in between markers instead of loaded with <script src>.
Edit templates/_shared/review-demo.js, then run:  tools/sync-review-demo.py [--check]
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "templates"
SRC = ROOT / "_shared" / "review-demo.js"
PAGES = ["doc-review/index.html", "doc-review/example-categories.html", "doc-review/example-dense.html",
         "label-review/index.html", "image-review/index.html", "compare/index.html",
         "dashboard/index.html", "diff-review/index.html", "devlog/index.html"]
BEGIN, END = "<!-- review-demo:begin (generated from templates/_shared/review-demo.js) -->", "<!-- review-demo:end -->"

def block() -> str:
    return f"{BEGIN}\n<script>\n{SRC.read_text().rstrip()}\n</script>\n{END}"

def main() -> int:
    check = "--check" in sys.argv
    stale = []
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    for rel in PAGES:
        p = ROOT / rel
        s = p.read_text()
        new = pat.sub(lambda m: block(), s) if BEGIN in s else s.replace("</head>", block() + "\n</head>", 1)
        if new != s:
            stale.append(rel)
            if not check:
                p.write_text(new)
    for rel in stale:
        print(("stale: " if check else "updated: ") + rel)
    return 1 if (check and stale) else 0

if __name__ == "__main__":
    sys.exit(main())
