#!/usr/bin/env python3
"""Turn a Markdown file (plus a figure folder) into a report page that uses report.css / report.js.

    python3 mkreport.py study.md -o out/ [--figs figs/] [--back ../viewer.html]

No dependencies. Writes out/index.html (or -n NAME.html), copies report.css and report.js next to it,
and copies the figure folder to out/<figs-name>/ when --figs is given. Supported Markdown (a small,
predictable subset; anything else is passed through as HTML):

  ---                              front matter (first lines), one "key: value" per line:
  title: Short title               top line + page title           kicker: Study · ES-1
  heading: Long report title       subtitle: one-sentence finding   authors: …
  status: For review | warn        revision: C   date: 2026-11-28   (any other key → meta row)
  kpi: Label | 1.31 | unit | note | pass|warn|fail   (repeatable)
  ---
  ## Summary                       first "## Summary" / "## Abstract" becomes the abstract box
  ## Section  /  ### Subsection    numbered; "## Appendix: Title" starts lettered appendices
  ![Caption text](figs/a.png){#fig-a}        figure (id optional)
  Table: Caption {#tab-x}          line directly before a pipe table gives it a caption and id
  | a | b (kN) |  …               pipe table; numeric columns are right-aligned; "(unit)" in a
                                   header becomes the unit line
  $$ σ = F / A $$ {#eq-s}          equation (plain text / Unicode)
  > [!NOTE] / [!WARNING] / [!REVISION] text    callout (following "> " lines join it)
  @fig-a  @tab-x  @eq-s  @sec-id  @ref-x     cross-reference (number filled in by report.js)
  ^[footnote text]                 footnote
  [[pass: Text]] [[warn: …]] [[fail: …]]     chip
  [^ref-x]: Author, Title, 2020.   reference list entry (collected into "References")
  - [file.json](file.json) — description     inside "## Downloads" becomes the downloads list
  **bold**, *italic*, `code`, [text](url), H~2~O subscript, x^2^ superscript
"""
import argparse, html, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
esc = lambda s: html.escape(s, quote=True)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "s"


def inline(s):
    codes = []
    s = re.sub(r"`([^`]+)`", lambda m: codes.append(esc(m.group(1))) or f"\x00{len(codes)-1}\x00", s)
    s = esc(s).replace("&#x27;", "'").replace("&quot;", '"')
    s = re.sub(r"\^\[(.+?)\]", r'<span class="fn">\1</span>', s)
    s = re.sub(r"\[\[(pass|warn|fail):\s*(.+?)\]\]", r'<span class="chip \1">\2</span>', s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"(?<![\w&])@((?:fig|tab|eq|sec|ref|app)-[\w-]+)", r'<a href="#\1"></a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"~(\S+?)~", r"<sub>\1</sub>", s)
    s = re.sub(r"\^(\S+?)\^", r"<sup>\1</sup>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", s)


NUM = re.compile(r"^[−\-+]?[\d\s ,.×^<>≈~%–]+$|^[−\-+]?\d")


def table(rows, cap, tid):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, body = cells[0], [r for r in cells[2:]]
    num = [all(NUM.match(r[i]) or r[i] in ("", "–", "-") for r in body if i < len(r)) and any(r[i] for r in body if i < len(r)) for i in range(len(head))]
    def th(i, h):
        m = re.match(r"(.*?)\s*\(([^)]+)\)$", h)
        inner = inline(m.group(1)) + f'<span class="u">{inline(m.group(2))}</span>' if m else inline(h)
        return f'<th{" class=\"n\"" if num[i] else ""}>{inner}</th>'
    out = f'<div class="tw"><table{f" id=\"{tid}\"" if tid else ""}>'
    if cap: out += f"<caption>{inline(cap)}</caption>"
    out += "<thead><tr>" + "".join(th(i, h) for i, h in enumerate(head)) + "</tr></thead><tbody>"
    for r in body:
        out += "<tr>" + "".join(f'<td{" class=\"n\"" if i < len(num) and num[i] else ""}>{inline(c)}</td>' for i, c in enumerate(r)) + "</tr>"
    return out + "</tbody></table></div>"


def convert(md):
    lines = md.replace("\r\n", "\n").split("\n")
    meta, kpis = {}, []
    if lines and lines[0].strip() == "---":
        end = lines.index("---", 1)
        for l in lines[1:end]:
            if ":" in l:
                k, v = l.split(":", 1); k, v = k.strip().lower(), v.strip()
                if k == "kpi": kpis.append([p.strip() for p in v.split("|")])
                else: meta[k] = v
        lines = lines[end + 1:]
    out, refs, i = [], [], 0
    open_sec = []  # stack of open section levels (2, 3)
    abstract_done = in_dl = False
    para, lst = [], None

    def flush():
        nonlocal para, lst
        if para: out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
        if lst: out.append(f"<{lst[0]}>" + "".join(f"<li>{x}</li>" for x in lst[1]) + f"</{lst[0]}>"); lst = None

    cap = tid = None
    while i < len(lines):
        l = lines[i]; s = l.strip()
        m = re.match(r"^(#{2,3})\s+(.*?)\s*(?:\{#([\w-]+)\})?$", s)
        if s.startswith("# ") and not meta.get("heading"):
            meta["heading"] = s[2:].strip(); i += 1; continue
        if m:
            flush(); lvl, text, sid = len(m.group(1)), m.group(2), m.group(3)
            if lvl == 2:
                while open_sec: out.append("</section>"); open_sec.pop()
                if not abstract_done and text.lower() in ("summary", "abstract"):
                    abstract_done = True
                    out.append(f'<section class="abstract" data-nonum><h2>{inline(text)}</h2>'); open_sec.append(2)
                    i += 1; continue
                app = re.match(r"(?i)appendix\s*[:\-–]\s*(.*)", text)
                if app: text = app.group(1)
                in_dl = text.lower() == "downloads"
                out.append(f'<section id="{sid or ("app-" if app else "sec-") + slug(text)}"{" class=\"appendix\"" if app else ""}><h2>{inline(text)}</h2>')
                open_sec.append(2)
            else:
                if open_sec and open_sec[-1] == 3: out.append("</section>"); open_sec.pop()
                out.append(f'<section id="{sid or "sec-" + slug(text)}"><h3>{inline(text)}</h3>'); open_sec.append(3)
            i += 1; continue
        if not s: flush(); i += 1; continue
        if s.startswith("```"):
            flush(); j = i + 1; buf = []
            while j < len(lines) and not lines[j].strip().startswith("```"): buf.append(lines[j]); j += 1
            out.append("<pre><code>" + esc("\n".join(buf)) + "</code></pre>")
            i = j + 1; continue
        m = re.match(r"^\$\$(.+?)\$\$\s*(?:\{#([\w-]+)\})?$", s)
        if m:
            flush(); out.append(f'<div class="eq"{f" id=\"{m.group(2)}\"" if m.group(2) else ""}>{inline(m.group(1).strip())}</div>'); i += 1; continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*(?:\{#([\w-]+)\})?$", s)
        if m:
            flush(); c, src, fid = m.groups()
            out.append(f'<figure{f" id=\"{fid}\"" if fid else ""}><img src="{esc(src)}" alt="{esc(re.sub(r"[*`@]", "", c))}" loading="lazy"><figcaption>{inline(c)}</figcaption></figure>')
            i += 1; continue
        m = re.match(r"^Table:\s*(.*?)\s*(?:\{#([\w-]+)\})?$", s)
        if m: flush(); cap, tid = m.groups(); i += 1; continue
        if s.startswith("|"):
            flush(); j = i
            while j < len(lines) and lines[j].strip().startswith("|"): j += 1
            out.append(table(lines[i:j], cap, tid)); cap = tid = None; i = j; continue
        m = re.match(r"^\[\^([\w-]+)\]:\s*(.*)$", s)
        if m: flush(); refs.append((m.group(1), m.group(2))); i += 1; continue
        if s.startswith(">"):
            flush(); buf = []
            while i < len(lines) and lines[i].strip().startswith(">"): buf.append(lines[i].strip()[1:].strip()); i += 1
            txt = " ".join(buf); m = re.match(r"^\[!(NOTE|WARNING|REVISION)\]\s*(.*)$", txt, re.I)
            kind = m.group(1).lower() if m else "note"; body = m.group(2) if m else txt
            title = {"note": "Note", "warning": "Warning", "revision": "Revision"}[kind]
            t2 = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", body)
            if t2: title, body = t2.groups()
            out.append(f'<div class="callout {kind}"><span class="ct">{inline(title)}</span><p>{inline(body)}</p></div>'); continue
        m = re.match(r"^(?:[-*]|(\d+)\.)\s+(.*)$", s)
        if m:
            if para: flush()
            kind = "ol" if m.group(1) else "ul"
            if in_dl and kind == "ul":
                d = re.match(r"^\[([^\]]+)\]\(([^)\s]+)\)\s*(?:[—–-]\s*(.*))?$", m.group(2))
                if d:
                    if not lst or lst[0] != "dl": flush(); lst = ["dl", []]
                    lst[1].append(f'<a href="{esc(d.group(2))}" download>{inline(d.group(1))}</a><span class="d">{inline(d.group(3) or "")}</span>')
                    i += 1; continue
            if not lst or lst[0] != kind: flush(); lst = [kind, []]
            lst[1].append(inline(m.group(2))); i += 1; continue
        if lst and l.startswith("  "): lst[1][-1] += " " + inline(s); i += 1; continue
        para.append(s); i += 1
    flush()
    while open_sec: out.append("</section>"); open_sec.pop()
    body = "\n".join(out).replace("<dl>", '<ul class="downloads">').replace("</dl>", "</ul>")
    if refs:
        rs = '<section id="sec-references"><h2>References</h2><ol class="references">' + "".join(
            f'<li id="{esc(k if k.startswith("ref-") else "ref-" + k)}">{inline(v)}</li>' for k, v in refs) + "</ol></section>\n"
        at = body.find('<section id="app-')  # before the appendices
        body = body[:at] + rs + body[at:] if at >= 0 else body + "\n" + rs
        body = re.sub(r"\[\^([\w-]+)\]", lambda m: f'<a href="#{m.group(1) if m.group(1).startswith("ref-") else "ref-" + m.group(1)}"></a>', body)
    if kpis:
        k = '<div class="kpis">' + "".join(
            f'<div class="kpi{" " + p[4] if len(p) > 4 and p[4] else ""}"><span class="l">{inline(p[0])}</span>'
            f'<span class="v">{inline(p[1] if len(p) > 1 else "")}{f"<span class=\"u\">{inline(p[2])}</span>" if len(p) > 2 and p[2] else ""}</span>{inline(p[3]) if len(p) > 3 else ""}</div>'
            for p in kpis) + "</div>"
        # after the abstract if there is one, else at the top
        idx = body.find("</section>") if body.startswith('<section class="abstract"') else -1
        body = body[: idx + 10] + "\n" + k + body[idx + 10:] if idx >= 0 else k + "\n" + body
    return meta, body


def page(meta, body, back, css="report.css", js="report.js"):
    title = meta.get("title") or meta.get("heading", "Report")
    heading = meta.get("heading", title)
    st = meta.get("status", "")
    stx, stk = (st.split("|") + [""])[:2] if st else ("", "")
    dl = ""
    if stx: dl += f'<div><dt>Status</dt><dd><span class="chip {stk.strip() or "warn"}">{inline(stx.strip())}</span></dd></div>'
    skip = {"title", "heading", "subtitle", "kicker", "authors", "status", "sub"}
    for k, v in meta.items():
        if k not in skip: dl += f"<div><dt>{esc(k.capitalize())}</dt><dd>{inline(v)}</dd></div>"
    sub = meta.get("sub") or " · ".join(x for x in [meta.get("kicker", ""), meta.get("revision") and "Rev " + meta["revision"], meta.get("date")] if x)
    back_btn = (f'<a class="ib" href="{esc(back)}" title="Back to the 3D view"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg><span class="t">3D view</span></a>') if back else ""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{css}">
</head>
<body>
<header id="bar"><div class="in">
  <div class="ttl"><h1>{esc(title)}</h1><p class="sub">{inline(sub)}</p></div>
  <div class="acts">
    {back_btn}
    <button class="ib" id="toc-btn" type="button" title="Contents (C)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg><span class="t">Contents</span></button>
    <button class="ib" id="theme" type="button" aria-label="Theme: auto" title="Theme: auto"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 0 0 16z" fill="currentColor"/></svg></button>
  </div>
  <div id="progress"></div>
</div></header>
<main class="paper doc">
<header class="titleblock">
  {f'<p class="kicker">{inline(meta["kicker"])}</p>' if meta.get("kicker") else ""}
  <h1>{inline(heading)}</h1>
  {f'<p class="subtitle">{inline(meta["subtitle"])}</p>' if meta.get("subtitle") else ""}
  {f'<p class="authors">{inline(meta["authors"])}</p>' if meta.get("authors") else ""}
  {f"<dl>{dl}</dl>" if dl else ""}
</header>
{body}
{f'<p class="back"><a href="{esc(back)}">← Back to the 3D view</a></p>' if back else ""}
</main>
<script src="{js}"></script>
</body>
</html>
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("markdown"); ap.add_argument("-o", "--out", default=".")
    ap.add_argument("-n", "--name", default="index.html"); ap.add_argument("--figs", help="figure folder to copy next to the page")
    ap.add_argument("--back", help="URL of the viewer, adds the '3D view' link")
    ap.add_argument("--no-assets", action="store_true", help="do not copy report.css / report.js")
    a = ap.parse_args()
    meta, body = convert(open(a.markdown, encoding="utf-8").read())
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, a.name), "w", encoding="utf-8") as f: f.write(page(meta, body, a.back))
    if not a.no_assets:
        for f in ("report.css", "report.js"):
            if os.path.abspath(os.path.join(HERE, f)) != os.path.abspath(os.path.join(a.out, f)): shutil.copy(os.path.join(HERE, f), a.out)
    if a.figs:
        dst = os.path.join(a.out, os.path.basename(os.path.normpath(a.figs)))
        if os.path.abspath(dst) != os.path.abspath(a.figs): shutil.copytree(a.figs, dst, dirs_exist_ok=True)
    print("wrote", os.path.join(a.out, a.name), file=sys.stderr)


if __name__ == "__main__":
    main()
