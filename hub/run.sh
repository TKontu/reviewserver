#!/bin/sh
# review-hub entrypoint, inside the caddy:2-alpine container (compose.yaml).
# Turns $REVIEW_ROOT/apps/* into Caddy routes and writes the index page, starts Caddy, and reloads it
# whenever the registry changes. It polls: the registry is on NFS and written from the devbox, and
# inotify on this host would not see those writes.
# A bad entry is skipped (logged) and never stops the other sites; a config Caddy rejects is not loaded.
set -u
ROOT=${REVIEW_ROOT:-/work/reviewserver}
DOMAIN=${REVIEW_DOMAIN:?set REVIEW_DOMAIN}
SCHEME=${REVIEW_SCHEME:-https}   # http for the local quickstart (compose.local.yaml)
DONE_TTL_DAYS=${DONE_TTL_DAYS:-7}
CONF=$ROOT/hub/Caddyfile
GEN=/srv/gen
NAME_RE='^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$'
UP_RE='^[A-Za-z0-9._-]+:[0-9]{1,5}$'
mkdir -p "$GEN"

log() { echo "review-hub: $*" >&2; }

read_meta() {
	m_kind=review
	m_status=pending
	m_done_at=0
	mf="$ROOT/meta/$1"
	[ -f "$mf" ] || return 0
	while IFS='=' read -r mk mv; do
		case "$mk" in
		kind)
			case "$mv" in review|dashboard|log) m_kind=$mv ;; esac ;;
		status)
			case "$mv" in pending|done) m_status=$mv ;; esac ;;
		done_at)
			case "$mv" in ''|*[!0-9]*) ;; *) m_done_at=$mv ;; esac ;;
		esac
	done <"$mf"
	if [ "$m_kind" != "review" ]; then
		m_status=""
		m_done_at=0
	elif [ "$m_status" = "done" ] && [ "$m_done_at" = "0" ]; then
		m_done_at=$(stat -c %Y "$mf" 2>/dev/null || echo 0)
	fi
}

state() {
	{ date +%Y%m%d%H; stat -c '%n %Y %N' "$CONF" "$ROOT/hub/docs.html" "$ROOT"/sites/* "$ROOT"/apps/* "$ROOT"/meta/*; cat "$ROOT"/apps/* "$ROOT"/meta/*; } 2>/dev/null | md5sum
}

generate() {
	apps=$GEN/apps.caddy.new
	recs=$GEN/recs.new # name \t type \t updated(epoch) \t target \t ok \t kind \t status \t done_at
	: >"$apps"
	: >"$recs"
	json=$GEN/sites.json.new
	: >"$json.items"
	for f in "$ROOT"/apps/*; do
		[ -f "$f" ] || continue
		n=${f##*/}
		echo "$n" | grep -Eq "$NAME_RE" || { log "skip app '$n': bad name"; continue; }
		up=$(head -n1 "$f" | tr -d ' \t\r')
		echo "$up" | grep -Eq "$UP_RE" || { log "skip app '$n': bad upstream '$up'"; continue; }
		m=app_$(echo "$n" | tr - _)
		printf '@%s vars {site} %s\nhandle @%s {\n\treverse_proxy %s\n}\n' "$m" "$n" "$m" "$up" >>"$apps"
		t=$(stat -c %Y "$f")
		read_meta "$n"
		printf '%s\tapp\t%s\t%s\ttrue\t%s\t%s\t%s\n' "$n" "$t" "$up" "$m_kind" "$m_status" "$m_done_at" >>"$recs"
		extra=""
		[ -n "$m_status" ] && extra=",\"status\":\"$m_status\""
		[ "$m_done_at" != "0" ] && extra="$extra,\"done_at\":$m_done_at"
		printf '{"name":"%s","type":"app","kind":"%s"%s,"target":"%s","url":"%s://%s.%s/","ok":true,"updated":%s}\n' \
			"$n" "$m_kind" "$extra" "$up" "$SCHEME" "$n" "$DOMAIN" "$t" >>"$json.items"
	done
	for d in "$ROOT"/sites/*; do
		[ -e "$d" ] || [ -L "$d" ] || continue
		n=${d##*/}
		echo "$n" | grep -Eq "$NAME_RE" || { log "skip site '$n': bad name"; continue; }
		[ -f "$ROOT/apps/$n" ] && { log "site '$n' is shadowed by app '$n'"; continue; }
		tgt=$(readlink "$d" || echo "$d")
		ok=true
		t=$(stat -c %Y "$d")
		if [ -d "$d" ]; then
			# Last update: the newer of index.html and the folder itself.
			t=$(stat -L -c %Y "$d" "$d/index.html" 2>/dev/null | sort -n | tail -n1)
		else
			ok=false
		fi
		read_meta "$n"
		printf '%s\tstatic\t%s\t%s\t%s\t%s\t%s\t%s\n' "$n" "$t" "$tgt" "$ok" "$m_kind" "$m_status" "$m_done_at" >>"$recs"
		extra=""
		[ -n "$m_status" ] && extra=",\"status\":\"$m_status\""
		[ "$m_done_at" != "0" ] && extra="$extra,\"done_at\":$m_done_at"
		printf '{"name":"%s","type":"static","kind":"%s"%s,"target":"%s","url":"%s://%s.%s/","ok":%s,"updated":%s}\n' \
			"$n" "$m_kind" "$extra" "$(printf %s "$tgt" | sed 's/[\\"]/\\&/g')" "$SCHEME" "$n" "$DOMAIN" "$ok" "$t" >>"$json.items"
	done
	render_index <"$recs" >"$GEN/index.html.new"
	mv "$GEN/index.html.new" "$GEN/index.html"
	{
		printf '{"domain":"%s","sites":[' "$DOMAIN"
		sort "$json.items" | paste -sd, -
		printf ']}\n'
	} >"$json"
	mv "$json" "$GEN/sites.json"
	rm -f "$json.items" "$recs"
	sed -e "s|https://\([a-z0-9&;<>-]*\.\)\{0,1\}__DOMAIN__|$SCHEME://\1__DOMAIN__|g" -e "s|__DOMAIN__|$DOMAIN|g" "$ROOT/hub/docs.html" >"$GEN/docs.html.new" && mv "$GEN/docs.html.new" "$GEN/docs.html"
	mv "$apps" "$GEN/apps.caddy"
}

# Index page. Working entries only; broken ones are counted, not listed.
# Sections: Pending reviews (branches folded under shortest pending prefix; idle > STALE_DAYS under Older),
# Completed reviews (with auto-removal countdown), Dashboards, Development logs.
render_index() {
	awk -F'\t' -v dom="$DOMAIN" -v scheme="$SCHEME" -v now="$(date +%s)" -v stale="${STALE_DAYS:-14}" -v ttl="${DONE_TTL_DAYS:-7}" -v stamp="$(date -u '+%Y-%m-%d %H:%M UTC')" '
	function esc(s) { gsub(/&/,"\\&amp;",s); gsub(/</,"\\&lt;",s); gsub(/>/,"\\&gt;",s); return s }
	function ago(t,  d) { d = now - t; if (d < 0) d = 0; if (d < 3600) return int(d/60+0.5) " min ago"; if (d < 86400) return int(d/3600+0.5) " h ago"; return int(d/86400+0.5) " d ago" }
	function left_str(da,  rem, days) {
		rem = ttl * 86400 - (now - da)
		if (rem <= 0) return "due for prune"
		days = int((rem + 86399) / 86400)
		return "removes in " days " d"
	}
	function link(n) { return "<a href=\"" scheme "://" n "." dom "/\">" n "</a>" }
	function sort_desc(arr, cnt, key,  i, j, v) {
		for (i = 2; i <= cnt; i++) {
			v = arr[i]
			for (j = i - 1; j >= 1 && key[arr[j]] < key[v]; j--) arr[j+1] = arr[j]
			arr[j+1] = v
		}
	}
	function render_row(n, when_txt, extra_tag,  li) {
		li = "<li><div class=\"row\">" link(n)
		if (typ[n] == "app") li = li " <span class=\"tag\">app</span>"
		if (extra_tag != "") li = li " <span class=\"tag " (extra_tag == "due for prune" ? "warn" : "") "\">" extra_tag "</span>"
		li = li " <span class=\"meta\">" esc(tgt[n]) "</span><span class=\"when\">" when_txt "</span></div>"
		return li
	}
	{
		if ($5 != "true") { broken++; next }
		n = $1; typ[n] = $2; upd[n] = $3 + 0; tgt[n] = $4; kind[n] = ($6 != "" ? $6 : "review"); st[n] = $7; da[n] = $8 + 0
		total++
		if (kind[n] == "dashboard") { dash[++ND] = n }
		else if (kind[n] == "log") { logs[++NL] = n }
		else if (st[n] == "done") { done_list[++NC] = n; done_ts[n] = (da[n] > 0 ? da[n] : upd[n]) }
		else { pend[++NP] = n; pend_reg[n] = 1 }
	}
	END {
		print "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>Review sites</title>"
		print "<style>:root{--bg:#f4f5f7;--paper:#fff;--fg:#1d2127;--muted:#6b7280;--line:#e3e5e9;--accent:#1f5fbf;--warn-bg:#fef3c7;--warn-fg:#92400e;--warn-line:#f59e0b}"
		print "@media (prefers-color-scheme:dark){:root{--bg:#111418;--paper:#1a1e24;--fg:#e6e8eb;--muted:#9aa3ad;--line:#2b313a;--accent:#7aa7f0;--warn-bg:#3b2c12;--warn-fg:#fbbf24;--warn-line:#92400e}}"
		print "*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 Inter,system-ui,sans-serif}"
		print "header{height:52px;display:flex;align-items:center;gap:12px;padding:0 20px;background:var(--paper);border-bottom:1px solid var(--line)}header b{font-weight:650}header span{color:var(--muted);font-size:13px}header nav{margin-left:auto;display:flex;gap:16px;font-size:14px}"
		print "main{max-width:52rem;margin:24px auto;padding:0 16px}a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}"
		print ".sec-head{display:flex;align-items:baseline;gap:10px;margin:24px 0 8px}h2{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0}.sec-note{font-size:12px;color:var(--muted)}"
		print "ul{list-style:none;margin:0;padding:0;background:var(--paper);border:1px solid var(--line);border-radius:8px}li{padding:10px 14px;border-top:1px solid var(--line)}li:first-child{border-top:0}"
		print ".row{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.row a{font-weight:600}.meta{color:var(--muted);font-size:13px}.when{margin-left:auto;color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}"
		print ".tag{font-size:11px;border:1px solid var(--line);border-radius:999px;padding:0 7px;color:var(--muted)}.tag.warn{background:var(--warn-bg);color:var(--warn-fg);border-color:var(--warn-line)}"
		print "details.kids{margin:4px 0 0}details.kids summary{cursor:pointer;color:var(--muted);font-size:13px}details.kids div{display:flex;flex-wrap:wrap;gap:4px 14px;padding:6px 0 0;font-size:14px}"
		print "details.older{margin-top:10px}details.older>summary{cursor:pointer;color:var(--muted);font-size:13px;margin-bottom:6px}"
		print ".empty{color:var(--muted);font-size:14px;margin:8px 0 0}footer{color:var(--muted);font-size:13px;margin:24px 0 40px}</style></head><body>"
		print "<header><b>Review sites</b><span>" dom "</span><nav><a href=\"/docs\">How to publish</a><a href=\"/sites.json\">sites.json</a></nav></header><main>"

		if (!total) {
			print "<p>Nothing registered yet. See <a href=\"/docs\">how to publish</a>.</p>"
		} else {
			# 1. Pending reviews (fold branches under shortest pending prefix)
			for (i = 1; i <= NP; i++) {
				n = pend[i]; root[n] = n
				k = split(n, part, "-"); p = part[1]
				for (j = 1; j < k; j++) { if (p in pend_reg) { root[n] = p; break } p = p "-" part[j+1] }
				r = root[n]; if (!(r in last) || upd[n] > last[r]) last[r] = upd[n]
				if (r != n) kids[r] = kids[r] "\t" n
			}
			R = 0; for (i = 1; i <= NP; i++) { n = pend[i]; if (root[n] == n) ord[++R] = n }
			sort_desc(ord, R, last)
			recent = ""; older = ""; nr = 0; no = 0
			for (i = 1; i <= R; i++) {
				r = ord[i]
				li = render_row(r, ago(last[r]), "")
				if (r in kids) {
					c = split(substr(kids[r], 2), kl, "\t")
					sort_desc(kl, c, upd)
					li = li "<details class=\"kids\"><summary>" c " branch" (c > 1 ? "es" : "") "</summary><div>"
					for (a = 1; a <= c; a++) li = li link(kl[a]) " <span class=\"meta\">" ago(upd[kl[a]]) "</span>"
					li = li "</div></details>"
				}
				li = li "</li>"
				if (now - last[r] <= stale * 86400) { recent = recent li "\n"; nr++ } else { older = older li "\n"; no++ }
			}
			print "<div class=\"sec-head\"><h2>Pending reviews (" NP ")</h2></div>"
			if (nr) print "<ul>\n" recent "</ul>"
			if (no) print "<details class=\"older\"><summary>Older pending (" no ", idle &gt;" stale " d)</summary><ul>\n" older "</ul></details>"
			if (!NP) print "<p class=\"empty\">No pending reviews.</p>"

			# 2. Completed reviews
			if (NC) {
				sort_desc(done_list, NC, done_ts)
				print "<div class=\"sec-head\"><h2>Completed reviews (" NC ")</h2><span class=\"sec-note\">auto-removed after " ttl " d via review prune</span></div><ul>"
				for (i = 1; i <= NC; i++) {
					n = done_list[i]
					print render_row(n, "done " ago(done_ts[n]), left_str(done_ts[n])) "</li>"
				}
				print "</ul>"
			}

			# 3. Dashboards
			if (ND) {
				sort_desc(dash, ND, upd)
				print "<div class=\"sec-head\"><h2>Dashboards (" ND ")</h2></div><ul>"
				for (i = 1; i <= ND; i++) {
					n = dash[i]
					print render_row(n, ago(upd[n]), "") "</li>"
				}
				print "</ul>"
			}

			# 4. Development logs
			if (NL) {
				sort_desc(logs, NL, upd)
				print "<div class=\"sec-head\"><h2>Development logs (" NL ")</h2></div><ul>"
				for (i = 1; i <= NL; i++) {
					n = logs[i]
					print render_row(n, ago(upd[n]), "") "</li>"
				}
				print "</ul>"
			}
		}

		print "<footer>" (broken ? broken " broken entr" (broken > 1 ? "ies" : "y") " hidden (folder gone; removed by <code>review prune</code>). " : "") "Updated " stamp ".</footer></main></body></html>"
	}'
}

apply() {
	generate
	if caddy validate --config "$CONF" --adapter caddyfile >/dev/null 2>"$GEN/validate.err"; then
		cp "$GEN/apps.caddy" "$GEN/apps.caddy.ok"
		return 0
	fi
	log "config rejected, keeping the last good one: $(tail -n 3 "$GEN/validate.err")"
	if [ -f "$GEN/apps.caddy.ok" ]; then cp "$GEN/apps.caddy.ok" "$GEN/apps.caddy"; else : >"$GEN/apps.caddy"; fi
	return 1
}

apply
caddy run --config "$CONF" --adapter caddyfile &
pid=$!
trap 'kill -TERM "$pid"; wait "$pid"; exit 0' TERM INT
last=$(state)
while kill -0 "$pid" 2>/dev/null; do
	sleep 3
	s=$(state)
	[ "$s" = "$last" ] && continue
	last=$s
	apply && caddy reload --config "$CONF" --adapter caddyfile --address localhost:2019 >/dev/null 2>&1 && log "reloaded"
done
wait "$pid"
