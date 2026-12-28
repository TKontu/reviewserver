# reviewserver

The human-in-the-loop review workflow for coding agents. Stop reviewing agent output in the terminal:
agents publish a clean review page, you answer in the margin, the agent reads your answers back as JSON.

**Live demo:** <!-- PUBLIC_DEMO_URL --> (coming soon)

<!-- TODO screenshots (see docs/img/README.md):
![A doc-review page with answers in the margin](docs/img/doc-review.png)
![The hub index](docs/img/index.png)
![review answers in the terminal](docs/img/answers-cli.png)
-->

## How it works

```
agent ── writes page from a template ──► ~/code/my-project/review/
agent ── review link my-project ~/code/my-project/review
you   ── open http://my-project.localhost:8700/ , answer in the margin
agent ── review answers my-project --latest ──► JSON
```

1. The agent writes a page from a template.
2. It registers the folder: `review link <name> <dir>`.
3. You open `http://<name>.localhost:8700/`.
4. You answer in the margin.
5. The agent runs `review answers <name> --latest` and gets JSON.

Every project gets its own hostname, so many projects and agents can publish in parallel without a
shared config, proxy or restart. The hub (Caddy plus a small Python answers backend) picks up a new
registration within about 3 seconds.

## 60-second quickstart

Needs Docker with Compose. Run from the repo folder:

```bash
cp .env.local.example .env
docker compose -f compose.local.yaml up -d
bin/review link demo templates/doc-review
# open http://demo.localhost:8700/ and answer a few items, then:
bin/review answers demo --latest
```

Notes:

- `*.localhost` resolves to your own machine natively in browsers; no DNS setup.
- Folders under `$HOME` can be served (set `REVIEW_SERVE_ROOT` in `.env` for another tree).
- The CLI is tested on Linux and WSL; macOS is untested.
- Tested: the CLI and the answers backend. The local compose stack has not yet been run end to end;
  please report issues.

## Templates

All live in `templates/`; each has a README with its data format and design rules.

- `doc-review`: a document on paper in the centre, questions and decisions in the margins.
- `label-review`: many short items, one card at a time, keyboard labelling.
- `report`: a technical report or study with numbered sections and figures (also from Markdown).
- `model-review-a`: a 3D model or simulated system; settings left, results right, report on its own page.
- `image-review`: review a set of images with comments.
- `compare`: choose between 2 to 4 alternatives.
- `dashboard`: a read-mostly status page with side comments.
- `diff-review`: review what changed between two versions of a text.
- `devlog` plus `northstar`: a project dev log, and the one goal metric it steers by.

Design rules in brief: one font (Inter) for UI and text, serif only for captions and subtitles; the
same top line, chrome colours and theme toggle across templates; don't invent new layouts. Every
interactive template follows the answers contract below.

## The answers contract

A static page keeps answers in `localStorage` and, when served by the hub, syncs them to the answers
backend:

- `GET /api/answers/<page>`: `204` if none yet, or `200` with the stored JSON.
- `POST /api/submit/<page>`: saves the answers (validated, written atomically).
- `GET /api/answers`: list the pages with stored answers for this site.
- On the hub's own host: `GET /api/answers`, `/api/answers/<site>`, `/api/answers/<site>/<page>`.

The stored object is the page's export envelope, for example:

```json
{"schema": "doc-review-answers/1", "doc_id": "my-doc-v1", "page_id": "my-doc-v1", "exported_at": "...",
 "answers": {"a1": {"title": "...", "kind": "question", "status": "decided", "choice": "Yes", "note": "...", "at": "..."}}}
```

If no server answers (a file opened locally, or a host without the backend), the page stays
local-only and the reviewer can still **Export** the JSON.

**Demo mode.** With `?demo=1` in the URL, or `<meta name="review:mode" content="demo">` in the page,
the page makes no `/api` request: answers stay in the browser. Pages also fall back to this when no
answers server responds. The "Agent CLI preview" drawer (Review menu) shows the JSON that
`review answers` would return, so a static demo shows the full loop without a backend.

Build the static gallery with `tools/build-public-demo.py` (writes `public-demo/`), then run
`tools/check-public-demo.sh` before publishing it.

## CLI reference

`bin/review` (link it into your `PATH` if you like):

```
review link NAME DIR [--kind K]          serve DIR as static files at NAME.$REVIEW_DOMAIN
review app  NAME PORT [HOST] [--kind K]  forward to a running server (HOST defaults to $DEVBOX_HOST); listen on 0.0.0.0
review kind NAME review|dashboard|log    set the index section (default: review)
review done NAME                         mark a review completed (auto-pruned after DONE_TTL_DAYS, default 7)
review reopen NAME                       move a completed review back to pending
review rm   NAME                         unregister (only the entry; never touches project files)
review ls                                everything registered
review answers [NAME [PAGE|--latest]]    fetch submitted JSON answers
review url  NAME                         print the URL
review port                              suggest a free app port (8800-8899)
review prune [--done]                    remove broken links and expired completed reviews (--done: all completed)
```

`--force` replaces a name that is already registered. Names are lowercase letters, digits and `-`;
use `<project>-<branch>` for worktrees. The full guide is served at `/docs` on the hub.

## Using it with coding agents

Paste into a project's `AGENTS.md` or `CLAUDE.md` and adjust the paths:

```markdown
## Review pages
- To show me anything for review, write a page from ~/reviewserver/templates/ (read the template's
  README and keep its design rules) into ./review/, then run:
  ~/reviewserver/bin/review link my-project ./review
- Give me the URL it prints. Do not start your own server or proxy for review pages.
- After I answer, read my answers with: ~/reviewserver/bin/review answers my-project --latest
- When the review is finished: ~/reviewserver/bin/review done my-project
```

## Security: no built-in auth

The hub has no login. Anyone who can reach it can read every review page and write answers for any
site, because the site is chosen by the request's host name. Never expose it to the internet as is;
put it behind one of these.

**Restrict by network (recommended).** Agents and the `review` CLI keep working unchanged.
Traefik v3 (v2 calls the middleware `ipWhiteList`):

```yaml
http:
  middlewares:
    review-lan-only:
      ipAllowList:
        sourceRange: ["192.168.0.0/16", "10.0.0.0/8", "100.64.0.0/10"]  # LAN, VPN, Tailscale
  routers:
    review:
      middlewares: [review-lan-only]
```

Or Tailscale only, with an ACL that admits your reviewers to the hub's port:

```json
{"acls": [{"action": "accept", "src": ["group:reviewers"], "dst": ["tag:review-hub:8700"]}]}
```

**Add a login (forward auth).** Caddy in front of the hub, here with Authelia:

```
review.example.com, *.review.example.com {
	forward_auth authelia:9091 {
		uri /api/authz/forward-auth
		copy_headers Remote-User
	}
	reverse_proxy 127.0.0.1:8700
}
```

Traefik has the same as a `forwardAuth` middleware. Pages send the login cookie with their answers
(same origin), but `review answers` uses plain `curl` without credentials: keep the machine your
agents run on inside a network allowlist, or run the CLI where it reaches the hub directly.

## Deploying on a home server

For a permanent hub behind Traefik with a wildcard certificate, reading project folders over NFS,
see [docs/homelab-deploy.md](docs/homelab-deploy.md).

## License

MIT, see [LICENSE](LICENSE).
