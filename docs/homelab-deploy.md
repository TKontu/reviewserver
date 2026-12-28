# Deploying on a home server

A permanent hub on a LAN: Traefik in front with a wildcard certificate, the hub as a Portainer stack
next to your dev container ("devbox"), and project folders read over NFS.

```
https://<name>.review.lan.example.com      one project   (index: https://review.lan.example.com/)
   │  DNS: a wildcard *.review.lan.example.com → the Traefik host
   ▼
Traefik ── one router, wildcard cert            (traefik/50-review.yml.template)
   ▼  http://192.0.2.10:8700
review-hub (Caddy + answers backend)             (compose.yaml, hub/)
   ├─ static: reads the code tree over NFS        sites/<name> → symlink to the project's folder
   └─ app:    reverse proxy to devbox:<port>      apps/<name>  → "devbox:8800"
```

All site-specific values live in `.env` (gitignored; template `.env.example`).

## Paths

`compose.yaml` and `hub/run.sh` expect this repo at `/work/reviewserver` inside the containers and
mount the NFS code tree at `/work`, the same path the devbox uses, so the absolute symlinks that
`review link` writes resolve in both. If your devbox mounts the tree elsewhere (for example
`/srv/code`), change those paths in `compose.yaml` and `REVIEW_ROOT` to match.

## Steps

0. `cp .env.example .env` and fill it in on the shared working copy:

   ```
   REVIEW_DOMAIN=review.lan.example.com
   HUB_HOST=192.0.2.10
   HUB_PORT=8700
   DEVBOX_NETWORK=devbox-net
   DEVBOX_HOST=devbox
   NFS_ADDR=192.0.2.20
   NFS_EXPORT=/srv/code
   ```

1. **Hub.** Portainer, Stacks, Add stack `review-hub`, **Repository**: this repo, reference
   `refs/heads/main`, compose path `compose.yaml`. For a private fork, use a fine-grained token with
   **Contents: Read-only**. Enter the `.env` values as stack environment variables. Portainer takes
   only `compose.yaml` from git; the hub reads `hub/` from the working copy over NFS. Find the devbox
   network with:

   ```bash
   docker inspect devbox -f '{{json .NetworkSettings.Networks}}'
   ```

   Smoke test on the Docker host:

   ```bash
   curl -H 'Host: demo.review.lan.example.com' http://127.0.0.1:8700/ | head
   ```

2. **Traefik.** `bin/render-traefik` writes `traefik/50-review.yml` (gitignored) from
   `traefik/50-review.yml.template` and `.env`. Copy it into Traefik's dynamic config directory. The
   router asks the DNS-01 resolver for a `*.review.lan.example.com` wildcard cert (about a minute; watch
   `docker logs traefik`). The route uses Traefik's own `LAN_DOMAIN` env, so `REVIEW_DOMAIN` must be
   `review.$LAN_DOMAIN`.

3. Open `https://review.lan.example.com/`.

Config changes (`hub/Caddyfile`, `hub/run.sh`) are read from NFS: edit, then restart the stack.
`hub/docs.html` and the registry need no restart.

## Design notes

- **One file per name, written atomically** under `sites/`, `apps/`, `meta/`. Agents never edit a
  shared registry, so there are no merge races. `review` refuses a name or port another project holds.
- **One bad entry cannot take the hub down.** Invalid entries are skipped, and a new Caddy config is
  loaded only after `caddy validate` accepts it.
- **Static review needs no dev process.** The hub serves files from NFS itself; the answers backend
  stores feedback.
- **No devbox IPs.** The hub joins the devbox's Docker network and dials `devbox:<port>` by name.
- **No auth, by design.** Restrict access with a Traefik IP allowlist (LAN and VPN); see
  [Security](../README.md#security-no-built-in-auth) for allowlist, Tailscale and forward-auth examples.

## Files

- `bin/review`: the CLI
- `sites/<name>`: symlink to a served folder
- `apps/<name>`: one line `host:port`
- `meta/<name>`: optional `kind`, `status`, `done_at`
- `hub/docs.html`: the `/docs` guide page
- `hub/Caddyfile`, `hub/run.sh`, `hub/answers.py`: hub config, reloader and index generator, answers backend
- `compose.yaml`: Portainer stack; `compose.local.yaml`: local quickstart
- `bin/render-traefik`, `traefik/50-review.yml.template`: the single Traefik route and cert
