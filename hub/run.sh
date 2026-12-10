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
	{ stat -c '%n %Y %N' "$CONF" "$ROOT/hub/docs.html" "$ROOT"/sites/* "$ROOT"/apps/*; cat "$ROOT"/apps/*; } 2>/dev/null | md5sum
}

generate() {
	apps=$GEN/apps.caddy.new
	rows=$GEN/rows.new
	: >"$apps"
	: >"$rows"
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
		printf '<tr><td><a href="https://%s.%s/">%s</a></td><td>app</td><td>%s</td></tr>\n' \
			"$n" "$DOMAIN" "$n" "$(echo "$up" | esc)" >>"$rows"
		printf '{"name":"%s","type":"app","target":"%s","url":"https://%s.%s/","ok":true}\n' "$n" "$up" "$n" "$DOMAIN" >>"$json.items"
	done
	for d in "$ROOT"/sites/*; do
		[ -e "$d" ] || [ -L "$d" ] || continue
		n=${d##*/}
		echo "$n" | grep -Eq "$NAME_RE" || { log "skip site '$n': bad name"; continue; }
		[ -f "$ROOT/apps/$n" ] && { log "site '$n' is shadowed by app '$n'"; continue; }
		tgt=$(readlink "$d" || echo "$d")
		note=$tgt
		ok=true
		[ -d "$d" ] || { note="$tgt (MISSING)"; ok=false; }
		printf '{"name":"%s","type":"static","target":"%s","url":"https://%s.%s/","ok":%s}\n' \
			"$n" "$(printf %s "$tgt" | sed 's/[\\"]/\\&/g')" "$n" "$DOMAIN" "$ok" >>"$json.items"
		printf '<tr><td><a href="https://%s.%s/">%s</a></td><td>static</td><td>%s</td></tr>\n' \
			"$n" "$DOMAIN" "$n" "$(echo "$note" | esc)" >>"$rows"
	done
	{
		cat <<-EOF
			<!doctype html><html lang="en"><head><meta charset="utf-8">
			<meta name="viewport" content="width=device-width, initial-scale=1"><title>Review sites</title>
			<style>body{font:15px system-ui,sans-serif;margin:2rem auto;max-width:56rem;padding:0 1rem;background:#14171a;color:#e6e6e6}
			a{color:#4fb3a9}td{padding:.35rem .9rem .35rem 0;vertical-align:top}td:nth-child(2),td:nth-child(3),small{color:#9aa3ab}</style>
			</head><body><h1>Review sites</h1>
			<p><a href="/docs">How to add a project</a> · <a href="/sites.json">sites.json</a></p><table>
		EOF
		sort "$rows"
		printf '</table><p><small>Updated %s. Register with /work/reviewserver/bin/review.</small></p></body></html>\n' "$(date -u '+%Y-%m-%d %H:%M UTC')"
	} >"$GEN/index.html.new"
	mv "$GEN/index.html.new" "$GEN/index.html"
	{
		printf '{"domain":"%s","sites":[' "$DOMAIN"
		sort "$json.items" | paste -sd, -
		printf ']}\n'
	} >"$json"
	mv "$json" "$GEN/sites.json"
	rm -f "$json.items"
	sed "s|__DOMAIN__|$DOMAIN|g" "$ROOT/hub/docs.html" >"$GEN/docs.html.new" && mv "$GEN/docs.html.new" "$GEN/docs.html"
	mv "$apps" "$GEN/apps.caddy"
	rm -f "$rows"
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
