# reviewserver: one review hub for every project

Review pages from every project, each at its own hostname, through one permanent route. A new project
only registers itself: no new proxy, port, socat stack, Traefik route or devbox restart.

```
https://<name>.$REVIEW_DOMAIN       one project        (index: https://$REVIEW_DOMAIN/)
   │  DNS: a wildcard that covers *.$REVIEW_DOMAIN → the Traefik host
   ▼
Traefik ── one router, wildcard cert *.$REVIEW_DOMAIN       (traefik/50-review.yml.template)
   ▼  http://$HUB_HOST:$HUB_PORT
review-hub (Caddy, Portainer stack next to the devbox)     (compose.yaml, hub/)
   ├─ static: reads /work over NFS directly        sites/<name> → symlink to the project's folder
   └─ app:    reverse proxy to devbox:<port>      apps/<name>  → "devbox:8740"
```

All site-specific values (domain, IPs, NFS export, network) live in `.env` (gitignored; template
`.env.example`). The repo itself names none of them.

## Using it from a project

Guide for new projects (send them here): **`https://$REVIEW_DOMAIN/docs`**. Machine-readable list of registered sites: `/sites.json`.

```bash
R=/work/reviewserver/bin/review       # or: ln -s /work/reviewserver/bin/review ~/.local/bin/
$R link mkb /work/media_keyboard/review     # static folder  → https://mkb.$REVIEW_DOMAIN/
$R app  iknos 8740                          # running server → https://iknos.$REVIEW_DOMAIN/
$R app  gq 8800 --kind dashboard            # section: review (default) | dashboard | log
$R link mkb-pr12 /work/media_keyboard-wt/review   # a branch/worktree gets its own name
$R kind NAME review|dashboard|log | done NAME | reopen NAME
$R ls | answers [NAME [PAGE|--latest]] | rm NAME | url NAME | port | prune [--done]
```

Live within ~3 s. Put the one `review link …` line in the project's README.

**Rules for pages and servers**
- The site is at the root of its own hostname, so absolute paths (`/assets/…`, `/api/…`) work. Build
  with base `/`.
- App servers listen on `0.0.0.0`, on a port no other app uses (`review port` suggests one; `review
  app` refuses one that is already claimed). Vite dev server: `--host`, plus
  `server.allowedHosts: ['.<REVIEW_DOMAIN>']` and `server.hmr.clientPort: 443`.
- Static files are compressed on the fly and sent with `Cache-Control: no-cache`, so a rebuild shows
  up on reload. The `.gz` sidecars are no longer needed (they are ignored, so a stale one is never served).
- Dotfiles (`.git`, `.env`) return 404. Folders without `index.html` show a file listing.

## Why it stays up when several projects work in parallel

- **Each project has its own hostname.** No shared root, no path prefixes, no clashing `/api`.
- **One file per name, written atomically.** Agents never edit a shared registry or config, so
  there are no merge races. `review` refuses to take a name or port another project already holds
  (`--force` to replace one on purpose).
- **One bad entry cannot take the hub down.** The hub validates names and upstreams, skips invalid
  entries, and loads a new config only after `caddy validate` accepts it. Otherwise it keeps the
  last good one.
- **Static review does not depend on any dev process.** The hub reads the files from NFS itself, and
  a built-in `answers` sidecar persists feedback submitted from static `doc-review` and `label-review`
  pages (`/api/answers`, `/api/submit`) so agents can fetch answers directly (`review answers NAME --latest`
  or `GET https://NAME.$REVIEW_DOMAIN/api/answers/<page>`). A crashed app server gives a 502 with an
  explanation, on its own hostname only.
- **No devbox IPs.** The hub joins the devbox's Docker network and dials `devbox:<port>` by name,
  so recreating the devbox no longer breaks anything.
- No auth, by design: Traefik's `lan-only` allowlist (LAN + WireGuard) is the boundary.

## Deploying (once)

0. `cp .env.example .env` and fill it in (on the NFS working copy, `/work/reviewserver`).
1. **Hub**: Portainer → Stacks → Add stack `review-hub` → **Repository**: this repo, reference
   `refs/heads/main`, compose path `compose.yaml`. For a private repo, enable authentication with a
   fine-grained PAT that has **Contents: Read-only** on this repo. Under environment variables, enter
   the values from `.env` (`REVIEW_DOMAIN`, `HUB_PORT`, `DEVBOX_NETWORK`, `NFS_ADDR`, `NFS_EXPORT`).
   Portainer takes only `compose.yaml` from git; the hub reads `hub/` from `/work/reviewserver` over NFS.
   Find the network with `docker inspect devbox -f '{{json .NetworkSettings.Networks}}'`.
   Smoke test on the Docker host: `curl -H 'Host: mkb.review.x' http://127.0.0.1:$HUB_PORT/ | head`.
2. **Traefik**: `bin/render-traefik` writes `traefik/50-review.yml` (gitignored) from the template and
   `.env`; copy it into Traefik's dynamic config directory. The router asks the DNS-01 resolver for
   a `*.$REVIEW_DOMAIN` wildcard cert (about a minute; watch `docker logs traefik`). The route uses
   Traefik's own `LAN_DOMAIN` env, so `REVIEW_DOMAIN` must be `review.$LAN_DOMAIN`.
3. Open `https://$REVIEW_DOMAIN/`.

Config changes (`hub/Caddyfile`, `hub/run.sh`) are read from NFS: edit, then restart the stack.
`hub/docs.html` and the registry need no restart.

## Files

| Path | What |
|---|---|
| `bin/review` | the CLI projects use |
| `sites/<name>` | symlink → served folder (static) |
| `apps/<name>` | one line `host:port` (proxied) |
| `meta/<name>` | optional key=value metadata (`kind`, `status`, `done_at`) |
| `hub/docs.html` | the /docs guide page |
| `hub/Caddyfile`, `hub/run.sh`, `hub/answers.py` | hub config, reloader + index generator, and shared answers backend for static reviews |
| `compose.yaml` | Portainer stack (values from env) |
| `.env.example` | every site-specific value; copy to `.env` |
| `bin/render-traefik` | fills the Traefik template from `.env` |
| `traefik/50-review.yml.template` | the single Traefik route + cert |
