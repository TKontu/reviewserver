#!/usr/bin/env python3
"""Tiny stdlib-only answers store for static reviewserver pages.

Implements the optional review-server API already spoken by templates/doc-review
and templates/label-review:

  On any static site (<site>.review.<domain>, routed by Caddy with X-Review-Site):
    GET  /api/answers           -> 200 {"site": ..., "pages": [...]}
    GET  /api/answers/<page>    -> 204 if none yet, or 200 <stored JSON>
    POST /api/submit/<page>     -> 200 {"ok": true, ...} (validates JSON, writes atomically)

  On the hub index (review.<domain>, X-Review-Site: _index):
    GET  /api/answers                 -> 200 {"sites": [...]}
    GET  /api/answers/<site>          -> 200 {"site": ..., "pages": [...]}
    GET  /api/answers/<site>/<page>   -> 200 <stored JSON> (or 404)
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("ANSWERS_DIR", "/data"))
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
MAX_BYTES = int(os.environ.get("MAX_BYTES", str(5 * 1024 * 1024)))

SITE_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
PAGE_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

_WRITE_LOCK = threading.Lock()


def valid_site(name: str) -> bool:
    return bool(SITE_RE.match(name))


def valid_page(name: str) -> bool:
    return bool(PAGE_RE.match(name)) and name not in (".", "..")


def iso_mtime(path: Path) -> str:
    ts = path.stat().st_mtime
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_site_pages(site: str) -> list[dict]:
    sdir = DATA_DIR / site
    if not sdir.is_dir():
        return []
    pages = []
    for p in sdir.glob("*.json"):
        if not p.is_file():
            continue
        pid = p.stem
        if not valid_page(pid):
            continue
        st = p.stat()
        pages.append({
            "page_id": pid,
            "updated_at": dt.datetime.fromtimestamp(st.st_mtime, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "updated": int(st.st_mtime),
            "bytes": st.st_size,
            "url": f"/api/answers/{urllib.parse.quote(pid, safe='')}",
        })
    pages.sort(key=lambda x: (-x["updated"], x["page_id"]))
    return pages


def list_all_sites() -> list[dict]:
    if not DATA_DIR.is_dir():
        return []
    out = []
    for d in DATA_DIR.iterdir():
        if not d.is_dir() or not valid_site(d.name):
            continue
        pages = list_site_pages(d.name)
        if not pages:
            continue
        out.append({
            "site": d.name,
            "count": len(pages),
            "updated_at": pages[0]["updated_at"],
            "updated": pages[0]["updated"],
            "pages": [p["page_id"] for p in pages],
        })
    out.sort(key=lambda x: (-x["updated"], x["site"]))
    return out


class AnswersHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("review-answers: %s - %s\n" % (self.address_string(), fmt % args))
        sys.stderr.flush()

    def _send(self, code: int, body: bytes = b"", ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        if body:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _send_json(self, code: int, obj: object) -> None:
        self._send(code, (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))

    def _site_header(self) -> str:
        return (self.headers.get("X-Review-Site") or "").strip()

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path == "/_health":
            self._send(200, b"ok\n", "text/plain; charset=utf-8")
            return

        site = self._site_header()
        parts = [urllib.parse.unquote(seg) for seg in path.strip("/").split("/") if seg]

        # Hub index endpoints: /api/answers, /api/answers/<site>, /api/answers/<site>/<page>
        if site == "_index":
            if parts == ["api", "answers"]:
                self._send_json(200, {"sites": list_all_sites()})
                return
            if len(parts) == 3 and parts[:2] == ["api", "answers"]:
                target_site = parts[2]
                if not valid_site(target_site):
                    self._send_json(400, {"error": "invalid site"})
                    return
                self._send_json(200, {"site": target_site, "pages": list_site_pages(target_site)})
                return
            if len(parts) == 4 and parts[:2] == ["api", "answers"]:
                target_site, page = parts[2], parts[3]
                if not valid_site(target_site) or not valid_page(page):
                    self._send_json(400, {"error": "invalid site or page"})
                    return
                fp = DATA_DIR / target_site / f"{page}.json"
                if not fp.is_file():
                    self._send_json(404, {"error": "not found"})
                    return
                self._send(200, fp.read_bytes())
                return
            self._send_json(404, {"error": "not found"})
            return

        # Per-site endpoints: /api/answers, /api/answers/<page>
        if not valid_site(site):
            self._send_json(400, {"error": "missing or invalid X-Review-Site"})
            return

        if parts == ["api", "answers"]:
            self._send_json(200, {"site": site, "pages": list_site_pages(site)})
            return

        if len(parts) == 3 and parts[:2] == ["api", "answers"]:
            page = parts[2]
            if not valid_page(page):
                self._send_json(400, {"error": "invalid page id"})
                return
            fp = DATA_DIR / site / f"{page}.json"
            if not fp.is_file():
                self._send(204)
                return
            self._send(200, fp.read_bytes())
            return

        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        site = self._site_header()
        if not valid_site(site):
            self._send_json(400, {"error": "missing or invalid X-Review-Site"})
            return

        parts = [urllib.parse.unquote(seg) for seg in path.strip("/").split("/") if seg]
        if len(parts) != 3 or parts[:2] != ["api", "submit"]:
            self._send_json(404, {"error": "not found"})
            return

        page = parts[2]
        if not valid_page(page):
            self._send_json(400, {"error": "invalid page id"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "invalid Content-Length"})
            return
        if length <= 0 or length > MAX_BYTES:
            self._send_json(413 if length > MAX_BYTES else 400, {"error": "invalid payload size"})
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "invalid JSON"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON body must be an object"})
            return

        sdir = DATA_DIR / site
        fp = sdir / f"{page}.json"
        tmp = sdir / f".{page}.json.tmp.{threading.get_ident()}"
        encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

        with _WRITE_LOCK:
            sdir.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(encoded)
            os.replace(tmp, fp)

        self._send_json(200, {
            "ok": True,
            "site": site,
            "page_id": page,
            "saved_at": iso_mtime(fp),
        })


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((HOST, PORT), AnswersHandler)
    sys.stderr.write(f"review-answers: listening on {HOST}:{PORT}, dir={DATA_DIR}\n")
    sys.stderr.flush()
    srv.serve_forever()


if __name__ == "__main__":
    main()
