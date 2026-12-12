#!/bin/sh
# review-hub entrypoint, inside the caddy:2-alpine container (compose.yaml).
# Turns $REVIEW_ROOT/apps/* into Caddy routes and writes the index page, starts Caddy, and reloads it
# whenever the registry changes. It polls: the registry is on NFS and written from the devbox, and
# inotify on this host would not see those writes.
# A bad entry is skipped (logged) and never stops the other sites; a config Caddy rejects is not loaded.
set -u
ROOT=${REVIEW_ROOT:-/work/reviewserver}
DOMAIN=${REVIEW_DOMAIN:?set REVIEW_DOMAIN}
CONF=$ROOT/hub/Caddyfile
GEN=/srv/gen
NAME_RE='^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$'
UP_RE='^[A-Za-z0-9._-]+:[0-9]{1,5}$'
mkdir -p "$GEN"

log() { echo "review-hub: $*" >&2; }
esc() { sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'; }

state() {
	{ date +%Y%m%d%H; stat -c '%n %Y %N' "$CONF" "$ROOT/hub/docs.html" "$ROOT"/sites/* "$ROOT"/apps/*; cat "$ROOT"/apps/*; } 2>/dev/null | md5sum
}

generate() {
	apps=$GEN/apps.caddy.new
	recs=$GEN/recs.new # name \t type \t updated(epoch) \t target \t ok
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
		printf '%s\tapp\t%s\t%s\ttrue\n' "$n" "$t" "$up" >>"$recs"
		printf '{"name":"%s","type":"app","target":"%s","url":"https://%s.%s/","ok":true,"updated":%s}\n' "$n" "$up" "$n" "$DOMAIN" "$t" >>"$json.items"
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
		printf '%s\tstatic\t%s\t%s\t%s\n' "$n" "$t" "$tgt" "$ok" >>"$recs"
		printf '{"name":"%s","type":"static","target":"%s","url":"https://%s.%s/","ok":%s,"updated":%s}\n' \
			"$n" "$(printf %s "$tgt" | sed 's/[\\"]/\\&/g')" "$n" "$DOMAIN" "$ok" "$t" >>"$json.items"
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
	sed "s|__DOMAIN__|$DOMAIN|g" "$ROOT/hub/docs.html" >"$GEN/docs.html.new" && mv "$GEN/docs.html.new" "$GEN/docs.html"
	mv "$apps" "$GEN/apps.caddy"
}

# Index page. Working entries only; broken ones are counted, not listed.
# A name that extends a registered name with "-..." (mkb-pr12, x-m1-014) is a branch of it and is
# folded under the shortest registered prefix. Projects idle for over STALE_DAYS go under "Older".
render_index() {
	awk -F'\t' -v dom="$DOMAIN" -v now="$(date +%s)" -v stale="${STALE_DAYS:-14}" -v stamp="$(date -u '+%Y-%m-%d %H:%M UTC')" '
	function esc(s) { gsub(/&/,"\\&amp;",s); gsub(/</,"\\&lt;",s); gsub(/>/,"\\&gt;",s); return s }
	function ago(t,  d) { d = now - t; if (d < 3600) return int(d/60+0.5) " min ago"; if (d < 86400) return int(d/3600+0.5) " h ago"; return int(d/86400+0.5) " d ago" }
	function link(n) { return "<a href=\"https://" n "." dom "/\">" n "</a>" }
	{ if ($5 != "true") { broken++; next } name[++N] = $1; typ[$1] = $2; upd[$1] = $3; tgt[$1] = $4; reg[$1] = 1 }
	END {
		for (i = 1; i <= N; i++) {
			n = name[i]; root[n] = n
			# shortest registered prefix: split on "-" and test growing prefixes
			k = split(n, part, "-"); p = part[1]
			for (j = 1; j < k; j++) { if (p in reg) { root[n] = p; break } p = p "-" part[j+1] }
			r = root[n]; if (!(r in last) || upd[n] > last[r]) last[r] = upd[n]
			if (r != n) kids[r] = kids[r] "\t" n
		}
		print "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><title>Review sites</title>"
		print "<style>:root{--bg:#f4f5f7;--paper:#fff;--fg:#1d2127;--muted:#6b7280;--line:#e3e5e9;--accent:#1f5fbf}"
		print "@media (prefers-color-scheme:dark){:root{--bg:#111418;--paper:#1a1e24;--fg:#e6e8eb;--muted:#9aa3ad;--line:#2b313a;--accent:#7aa7f0}}"
		print "*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 Inter,system-ui,sans-serif}"
		print "header{height:52px;display:flex;align-items:center;gap:12px;padding:0 20px;background:var(--paper);border-bottom:1px solid var(--line)}header b{font-weight:650}header span{color:var(--muted);font-size:13px}header nav{margin-left:auto;display:flex;gap:16px;font-size:14px}"
		print "main{max-width:52rem;margin:24px auto;padding:0 16px}a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}"
		print "h2{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:24px 0 8px}"
		print "ul{list-style:none;margin:0;padding:0;background:var(--paper);border:1px solid var(--line);border-radius:8px}li{padding:10px 14px;border-top:1px solid var(--line)}li:first-child{border-top:0}"
		print ".row{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}.row a{font-weight:600}.meta{color:var(--muted);font-size:13px}.when{margin-left:auto;color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}"
		print ".tag{font-size:11px;border:1px solid var(--line);border-radius:999px;padding:0 7px;color:var(--muted)}details.kids{margin:4px 0 0}details.kids summary{cursor:pointer;color:var(--muted);font-size:13px}details.kids div{display:flex;flex-wrap:wrap;gap:4px 14px;padding:6px 0 0;font-size:14px}"
		print "details.older>summary{cursor:pointer;list-style:none}details.older>summary h2{display:inline}footer{color:var(--muted);font-size:13px;margin:20px 0 40px}</style></head><body>"
		print "<header><b>Review sites</b><span>" dom "</span><nav><a href=\"/docs\">How to publish</a><a href=\"/sites.json\">sites.json</a></nav></header><main>"
		# order roots by last activity, newest first
		R = 0; for (i = 1; i <= N; i++) { n = name[i]; if (root[n] == n) ord[++R] = n }
		for (i = 2; i <= R; i++) { v = ord[i]; for (j = i - 1; j >= 1 && last[ord[j]] < last[v]; j--) ord[j+1] = ord[j]; ord[j+1] = v }
		recent = ""; older = ""; nr = 0; no = 0
		for (i = 1; i <= R; i++) {
			r = ord[i]
			li = "<li><div class=\"row\">" link(r) (typ[r] == "app" ? " <span class=\"tag\">app</span>" : "") " <span class=\"meta\">" esc(tgt[r]) "</span><span class=\"when\">" ago(last[r]) "</span></div>"
			if (r in kids) {
				c = split(substr(kids[r], 2), kl, "\t")
				for (a = 2; a <= c; a++) { v = kl[a]; for (b = a - 1; b >= 1 && upd[kl[b]] < upd[v]; b--) kl[b+1] = kl[b]; kl[b+1] = v }
				li = li "<details class=\"kids\"><summary>" c " branch" (c > 1 ? "es" : "") "</summary><div>"
				for (a = 1; a <= c; a++) li = li link(kl[a]) " <span class=\"meta\">" ago(upd[kl[a]]) "</span>"
				li = li "</div></details>"
			}
			li = li "</li>"
			if (now - last[r] <= stale * 86400) { recent = recent li "\n"; nr++ } else { older = older li "\n"; no++ }
		}
		if (nr) print "<h2>Recent</h2><ul>\n" recent "</ul>"
		if (no) print "<details class=\"older\"><summary><h2>Older (" no ")</h2></summary><ul>\n" older "</ul></details>"
		if (!nr && !no) print "<p>Nothing registered yet. See <a href=\"/docs\">how to publish</a>.</p>"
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
