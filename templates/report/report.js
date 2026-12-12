/* Technical report page: numbering, contents, cross-references, footnotes, lightbox, theme.
   Plain script, no dependencies. Include at the end of <body>: <script src="report.js"></script>. See README.md. */
(function () {
  "use strict";
  var d = document, root = d.documentElement, doc = d.querySelector(".doc") || d.body;
  var $ = function (s, el) { return (el || d).querySelector(s); }, $$ = function (s, el) { return Array.prototype.slice.call((el || d).querySelectorAll(s)); };
  var el = function (tag, cls, html) { var e = d.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  var slug = function (s) { return s.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48) || "s"; };
  var labels = {}; // id -> {kind, num, text}

  /* ---------- theme: auto -> light -> dark (same as doc-review) ---------- */
  var KEY = "report:theme", mq = matchMedia("(prefers-color-scheme: dark)"), pref = "auto";
  try { pref = localStorage.getItem(KEY) || "auto"; } catch (e) {}
  function applyTheme() {
    root.dataset.theme = pref === "auto" ? (mq.matches ? "dark" : "light") : pref;
    var b = $("#theme"); if (b) { b.title = "Theme: " + pref; b.setAttribute("aria-label", "Theme: " + pref); }
  }
  applyTheme(); mq.addEventListener && mq.addEventListener("change", applyTheme);
  if ($("#theme")) $("#theme").onclick = function () { pref = { auto: "light", light: "dark", dark: "auto" }[pref]; try { localStorage.setItem(KEY, pref); } catch (e) {} applyTheme(); };

  /* ---------- sections: numbered h2 / h3, appendix lettered ---------- */
  var toc = [], n2 = 0, app = 0;
  $$("section", doc).forEach(function (sec) {
    if (sec.parentElement.closest && sec.parentElement.closest("section")) return; // handled as subsection
    if (sec.hasAttribute("data-nonum")) return;
    var h = $(":scope > h2", sec); if (!h) return;
    var isApp = sec.classList.contains("appendix");
    var num = isApp ? String.fromCharCode(65 + app++) : String(++n2);
    if (!sec.id) sec.id = "sec-" + slug(h.textContent);
    h.insertAdjacentHTML("afterbegin", '<span class="n">' + num + "</span>");
    var title = h.innerHTML.replace(/<span class="n">[^<]*<\/span>/, "");
    labels[sec.id] = { kind: isApp ? "Appendix" : "Section", num: num };
    var item = { id: sec.id, num: num, title: title, kids: [] }; toc.push(item);
    var n3 = 0;
    $$(":scope > section", sec).forEach(function (sub) {
      var h3 = $(":scope > h3", sub); if (!h3) return;
      var sn = num + "." + (++n3);
      if (!sub.id) sub.id = sec.id + "-" + slug(h3.textContent);
      h3.insertAdjacentHTML("afterbegin", '<span class="n">' + sn + "</span>");
      labels[sub.id] = { kind: isApp ? "Appendix" : "Section", num: sn };
      item.kids.push({ id: sub.id, num: sn, title: h3.innerHTML.replace(/<span class="n">[^<]*<\/span>/, "") });
    });
  });

  /* ---------- figures, tables, equations ---------- */
  var figs = [];
  $$("figure", doc).forEach(function (f, i) {
    if (f.hasAttribute("data-nonum")) return;
    var num = figs.length + 1; if (!f.id) f.id = "fig-" + num;
    var cap = $("figcaption", f); if (cap) cap.insertAdjacentHTML("afterbegin", '<span class="lbl">Figure ' + num + ".</span> ");
    labels[f.id] = { kind: "Figure", num: num };
    var img = $("img", f); if (img) figs.push({ img: img, fig: f, num: num });
  });
  $$("table", doc).forEach(function (t, i) {
    if (t.hasAttribute("data-nonum")) return;
    var num = i + 1; if (!t.id) t.id = "tab-" + num;
    var cap = $("caption", t); if (cap) cap.insertAdjacentHTML("afterbegin", '<span class="lbl">Table ' + num + ".</span> ");
    labels[t.id] = { kind: "Table", num: num };
  });
  $$(".eq", doc).forEach(function (e, i) {
    var num = i + 1; if (!e.id) e.id = "eq-" + num;
    if (!$(".m", e)) { var m = el("span", "m"); while (e.firstChild) m.appendChild(e.firstChild); e.appendChild(m); }
    e.appendChild(el("span", "en", "(" + num + ")"));
    labels[e.id] = { kind: "Equation", num: num, paren: true };
  });

  /* ---------- references [n] and footnotes ---------- */
  $$(".references li[id]").forEach(function (li, i) { labels[li.id] = { kind: "Reference", num: i + 1, cite: true }; });
  var fns = $$(".fn", doc).filter(function (s) { return s.tagName !== "SUP"; });
  if (fns.length) {
    var box = $(".footnotes") || (function () { var b = el("section", "footnotes"); b.setAttribute("aria-label", "Notes"); ($(".back", doc) ? doc.insertBefore(b, $(".back", doc)) : doc.appendChild(b)); return b; })();
    var ol = el("ol"); box.appendChild(ol);
    fns.forEach(function (s, i) {
      var n = i + 1, li = el("li", null, s.innerHTML + ' <a class="backref" href="#fnref-' + n + '" aria-label="Back to text">↩</a>');
      li.id = "fn-" + n; ol.appendChild(li);
      var sup = el("sup", "fn", '<a href="#fn-' + n + '" id="fnref-' + n + '" title="' + s.textContent.replace(/"/g, "&quot;") + '">' + n + "</a>");
      s.replaceWith(sup);
    });
  }

  /* ---------- cross-references: <a href="#id"></a> or <a class="xref" href="#id">…</a> ---------- */
  $$('a[href^="#"]', doc).forEach(function (a) {
    var id = a.getAttribute("href").slice(1), L = labels[id];
    if (!L || a.closest("#toc-pop,.toc-print") || a.classList.contains("backref")) return;
    if (a.closest("sup.fn")) return;
    if (L.cite) { if (!a.textContent.trim()) a.textContent = "[" + L.num + "]"; a.classList.add("xref"); return; }
    var lab = L.paren ? "(" + L.num + ")" : L.kind + " " + L.num;
    if (!a.textContent.trim()) a.textContent = lab;
    else if (a.textContent.indexOf("#") >= 0) a.textContent = a.textContent.replace("#", L.num);
    else return;
    a.classList.add("xref");
  });
  $$("a.xref:not([href])").forEach(function (a) { a.textContent = "??"; });

  /* ---------- contents: popover / sheet, print list, scroll-spy ---------- */
  function tocList(cls) {
    var h = "<ol>" + toc.map(function (s) {
      return '<li><a href="#' + s.id + '"><span class="n">' + s.num + "</span><span>" + s.title + "</span></a>" +
        (s.kids.length ? "<ol>" + s.kids.map(function (k) { return '<li><a href="#' + k.id + '"><span class="n">' + k.num + "</span><span>" + k.title + "</span></a></li>"; }).join("") + "</ol>" : "") + "</li>";
    }).join("") + "</ol>";
    return h;
  }
  var btn = $("#toc-btn"), pop;
  if (toc.length) {
    var tp = el("nav", "toc-print", "<h2>Contents</h2>" + tocList()); tp.setAttribute("aria-hidden", "true");
    var after = $(".kpis", doc) || $(".abstract", doc) || $(".titleblock", doc); after ? after.after(tp) : doc.prepend(tp);
  }
  if (btn && toc.length) {
    pop = el("nav", null, "<h2>Contents</h2>" + tocList()); pop.id = "toc-pop"; pop.hidden = true; pop.setAttribute("aria-label", "Contents");
    $("#bar .in").appendChild(pop);
    var setOpen = function (o) { pop.hidden = !o; btn.setAttribute("aria-expanded", String(o)); if (o) { var on = $("a.on", pop); (on || $("a", pop)).focus({ preventScroll: true }); on && on.scrollIntoView({ block: "nearest" }); } };
    btn.setAttribute("aria-expanded", "false"); btn.setAttribute("aria-controls", "toc-pop");
    btn.onclick = function (e) { e.stopPropagation(); setOpen(pop.hidden); };
    pop.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
    d.addEventListener("click", function (e) { if (!pop.hidden && !e.target.closest("#toc-pop,#toc-btn")) setOpen(false); });
    d.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !pop.hidden) { setOpen(false); btn.focus(); }
      else if (e.key === "c" && !e.ctrlKey && !e.metaKey && !e.altKey && !/INPUT|TEXTAREA/.test(e.target.tagName) && lb.hidden) setOpen(pop.hidden);
    });
  } else if (btn) btn.hidden = true;
  var heads = $$("section[id] > h2, section[id] > h3", doc).map(function (h) { return h.parentElement; });
  var prog = $("#progress");
  function spy() {
    var y = 90, cur = null;
    for (var i = 0; i < heads.length; i++) { if (heads[i].getBoundingClientRect().top <= y) cur = heads[i].id; else break; }
    if (pop) $$("a", pop).forEach(function (a) { a.classList.toggle("on", a.getAttribute("href") === "#" + cur); });
    if (prog) { var h = d.documentElement.scrollHeight - innerHeight; prog.style.width = (h > 0 ? 100 * scrollY / h : 0) + "%"; }
  }
  addEventListener("scroll", spy, { passive: true }); spy();

  /* ---------- lightbox with previous / next ---------- */
  var lb = el("div", null, '<span class="cnt"></span><div class="lb-img"><img alt=""></div><div class="lb-cap"></div>' +
    '<button class="x" aria-label="Close (Esc)"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button>' +
    '<button class="pv" aria-label="Previous figure"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg></button>' +
    '<button class="nx" aria-label="Next figure"><svg viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg></button>');
  lb.id = "lb"; lb.hidden = true; lb.setAttribute("role", "dialog"); lb.setAttribute("aria-label", "Figure viewer"); d.body.appendChild(lb);
  var cur = 0, last = null;
  function show(i) {
    cur = (i + figs.length) % figs.length; var f = figs[cur], cap = $("figcaption", f.fig);
    var big = f.img.closest("a") ? f.img.closest("a").getAttribute("href") : (f.img.dataset.full || f.img.currentSrc || f.img.src);
    $("img", lb).src = big; $("img", lb).alt = f.img.alt;
    $(".lb-cap", lb).innerHTML = cap ? cap.innerHTML.replace(/<span class="lbl">([^<]*)<\/span>/, "<b>$1</b>") : "";
    $(".cnt", lb).textContent = (cur + 1) + " / " + figs.length;
    $(".pv", lb).hidden = $(".nx", lb).hidden = figs.length < 2;
  }
  function open(i) { last = d.activeElement; show(i); lb.hidden = false; d.body.style.overflow = "hidden"; $(".x", lb).focus(); }
  function close() { lb.hidden = true; d.body.style.overflow = ""; last && last.focus && last.focus(); }
  figs.forEach(function (f, i) {
    var t = f.img.closest("a") || f.img;
    t.addEventListener("click", function (e) { e.preventDefault(); open(i); });
    if (t === f.img) { f.img.tabIndex = 0; f.img.setAttribute("role", "button"); f.img.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(i); } }); }
  });
  $(".x", lb).onclick = close; $(".pv", lb).onclick = function () { show(cur - 1); }; $(".nx", lb).onclick = function () { show(cur + 1); };
  lb.addEventListener("click", function (e) { if (e.target === lb || e.target.classList.contains("lb-img")) close(); });
  d.addEventListener("keydown", function (e) {
    if (lb.hidden) return;
    if (e.key === "Escape") close(); else if (e.key === "ArrowLeft") show(cur - 1); else if (e.key === "ArrowRight") show(cur + 1);
  });
  var tx = null;
  lb.addEventListener("touchstart", function (e) { tx = e.touches[0].clientX; }, { passive: true });
  lb.addEventListener("touchend", function (e) { if (tx == null) return; var dx = e.changedTouches[0].clientX - tx; if (Math.abs(dx) > 50) show(cur + (dx < 0 ? 1 : -1)); tx = null; });

  window.report = { labels: labels, toc: toc, openFigure: open };
})();
