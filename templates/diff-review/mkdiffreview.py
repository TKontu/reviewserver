#!/usr/bin/env python3
"""Make a diff-review page from two versions of a text. No dependencies.

    mkdiffreview.py OLD NEW -o review/spec-r3/index.html --id spec-r2-r3 --title "Spec, r3 against r2"
                    [--subtitle TEXT] [--meta Key=Value ...] [--changes changes.json]

OLD and NEW are plain-text or Markdown-ish files: blocks are separated by blank lines;
"# " / "## " starts a heading, "### " a subheading, "- " a list item. The page computes the
word-level diff itself, so this script only embeds the two texts. --changes is an optional JSON
list of change metadata (see README: "changes"), e.g. rationales written by the author.
"""
import argparse
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
START = '<script type="application/json" id="review-data">'


def build(data: dict, template: pathlib.Path = HERE / "index.html") -> str:
    html = template.read_text(encoding="utf-8")
    a = html.index(START) + len(START)
    b = html.index("</script>", a)
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return html[:a] + "\n" + payload + "\n" + html[b:]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--id", required=True, help="stable page id (answers are stored under it)")
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle")
    ap.add_argument("--meta", nargs="*", default=[], metavar="KEY=VALUE")
    ap.add_argument("--changes", help="JSON file with a list of change metadata")
    ap.add_argument("--labels", nargs=2, metavar=("OLD", "NEW"), help="column labels for side by side")
    args = ap.parse_args()

    data = {
        "schema": "diff-review/1",
        "id": args.id,
        "title": args.title,
        "old": pathlib.Path(args.old).read_text(encoding="utf-8"),
        "new": pathlib.Path(args.new).read_text(encoding="utf-8"),
    }
    if args.subtitle:
        data["subtitle"] = args.subtitle
    if args.meta:
        data["meta"] = dict(kv.split("=", 1) for kv in args.meta)
    if args.labels:
        data["labels"] = {"old": args.labels[0], "new": args.labels[1]}
    if args.changes:
        data["changes"] = json.loads(pathlib.Path(args.changes).read_text(encoding="utf-8"))

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(data), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
