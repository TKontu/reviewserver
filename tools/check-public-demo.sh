#!/usr/bin/env bash
# Leak check for the public demo bundle: fails (exit 1) on any LAN domain, private IP, local path,
# personal name or email, or internal project name, in file names and in every file, text or binary
# (glTF JSON chunk, PNG text chunks, printable strings of other binaries).
#   tools/check-public-demo.sh [DIR]      (default: public-demo/ next to tools/)
set -euo pipefail
DIR=${1:-$(cd "$(dirname "$0")/.." && pwd)/public-demo}
[[ -d $DIR ]] || { echo "no bundle at $DIR (run tools/build-public-demo.py)"; exit 2; }
exec python3 -I - "$DIR" "$(cd "$(dirname "$0")" && pwd)/public-demo.private-terms" <<'PY'
import re, struct, subprocess, sys, zlib
from pathlib import Path
root = Path(sys.argv[1])
GENERIC = [
    r"[a-z0-9-]+\.lan\b", r"\.lan\.",
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b",
    r"/work/", r"/home/", r"/Users/",
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}",
]
# Your own names, domains and project names: one regex per line in tools/public-demo.private-terms
# (gitignored, so the list itself is never published).
priv = Path(sys.argv[2]) if len(sys.argv) > 2 else None
extra = []
if priv and priv.is_file():
    extra = [l.strip() for l in priv.read_text().splitlines() if l.strip() and not l.startswith("#")]
else:
    print("note: no tools/public-demo.private-terms; checking generic patterns only", file=sys.stderr)
PAT = re.compile("|".join(GENERIC + extra), re.I)

def png_text(b):
    out, i = [], 8
    while i + 8 <= len(b):
        n, t = struct.unpack(">I4s", b[i:i + 8]); d = b[i + 8:i + 8 + n]
        if t == b"tEXt": out.append(d.decode("latin-1"))
        elif t == b"zTXt": k, _, r = d.partition(b"\0"); out.append(k.decode("latin-1") + " " + zlib.decompress(r[1:]).decode("latin-1"))
        elif t == b"iTXt": out.append(d.decode("utf-8", "replace"))
        elif t == b"eXIf": out.append(re.sub(rb"[^ -~]+", b" ", d).decode())
        i += 12 + n
    return "\n".join(out)

def glb_text(b):
    out, i = [], 12
    while i + 8 <= len(b):
        n, t = struct.unpack("<I4s", b[i:i + 8])
        if t == b"JSON": out.append(b[i + 8:i + 8 + n].decode("utf-8", "replace"))
        i += 8 + n
    return "\n".join(out)

def text_of(p):
    b = p.read_bytes()
    if b.startswith(b"\x89PNG"): return png_text(b), "png text chunks"
    if b[:4] == b"glTF": return glb_text(b), "glb JSON chunk"
    if b"\0" not in b[:8192]: return b.decode("utf-8", "replace"), None
    return "\n".join(m.decode() for m in re.findall(rb"[ -~]{6,}", b)), "binary strings"

hits = 0
for p in sorted(root.rglob("*")):
    rel = p.relative_to(root).as_posix()
    if PAT.search(rel): print(f"{rel}: file name"); hits += 1
    if not p.is_file(): continue
    t, how = text_of(p)
    for ln, line in enumerate(t.splitlines(), 1):
        for m in PAT.finditer(line):
            print(f"{rel}:{ln}: {m.group(0)!r}" + (f" ({how})" if how else "")); hits += 1
if hits:
    print(f"LEAK CHECK FAILED: {hits} hit(s)"); sys.exit(1)
print(f"leak check passed: {sum(1 for p in root.rglob('*') if p.is_file())} files in the bundle")
PY
