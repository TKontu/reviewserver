#!/usr/bin/env python3
"""Fill the image-review template with a JSON object (stdlib only).

    python3 mkimagereview.py review.json out/index.html [--template path/to/index.html]

The data block between the DATA markers is replaced; nothing else is changed.
Image `src` paths are relative to the output page, so copy the images next to it.
"""
import json, re, sys
from pathlib import Path

def build(data: dict, template: Path) -> str:
    if data.get("schema") != "image-review/1":
        raise SystemExit("schema must be image-review/1")
    ids = [p["id"] for p in data.get("pins", [])]
    if len(ids) != len(set(ids)):
        raise SystemExit("pin ids must be unique")
    body = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    html = template.read_text(encoding="utf-8")
    new, n = re.subn(r'(<script type="application/json" id="review-data">)(.*?)(</script>)',
                     lambda m: m.group(1) + "\n" + body + "\n" + m.group(3), html, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("data block not found in template")
    return new

if __name__ == "__main__":
    args = sys.argv[1:]
    tpl = Path(__file__).with_name("index.html")
    if "--template" in args:
        i = args.index("--template"); tpl = Path(args[i + 1]); del args[i:i + 2]
    if len(args) != 2:
        raise SystemExit(__doc__)
    out = Path(args[1]); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(json.loads(Path(args[0]).read_text(encoding="utf-8")), tpl), encoding="utf-8")
    print("wrote", out)
