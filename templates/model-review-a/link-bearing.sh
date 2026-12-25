#!/bin/sh
# Builds the gitignored bearing/ example: symlinks to the private bearing review
# ($BEARING_REVIEW, or the first argument) with style-a/ pointing at THIS template's CSS and JS.
# Without the bearing project the folder is not made and index.html shows the flange fallback.
set -e
SRC=${1:-${BEARING_REVIEW:?usage: link-bearing.sh DIR  (or set BEARING_REVIEW)}}
cd "$(dirname "$0")"
[ -f "$SRC/index.html" ] || { echo "no bearing review at $SRC; skipped"; exit 0; }
rm -rf bearing && mkdir -p bearing/style-a
for f in "$SRC"/*; do [ "$(basename "$f")" = style-a ] || ln -s "$f" bearing/; done
ln -s ../../model-review.css ../../model-review.js bearing/style-a/
ln -s "$SRC/style-a/model-report.css" bearing/style-a/
echo "linked $SRC -> $(pwd)/bearing"
