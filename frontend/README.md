# Nexşe frontend

Svelte 5 + Vite single-page app ([ADR 0007](../docs/decisions/0007-frontend-svelte-vite-spa.md)),
built into static files and served by Caddy (`frontend/Dockerfile`).

| Route | What |
| --- | --- |
| `/` | Landing page |
| `/contribute` | Variety → place → about you → consent → recording → free speech → withdrawal code |
| `/map` | Voice map, compare mode, word map, spellings, search (MapLibre loaded on demand) |
| `/withdraw` | Withdraw with the code (code may be in the URL fragment, never sent in a URL query) |
| `/about`, `/privacy` | Short texts; full privacy notice in `PRIVACY.md` |

Constraints, all checked in CI:

* first-screen JavaScript under 200 KB gzip (`scripts/budget.mjs`, currently ~37 KB);
* `svelte-check --fail-on-warnings` (types and Svelte's accessibility warnings);
* no external origins in the build (no CDN, analytics or tile APIs).

Other properties: recordings are queued in IndexedDB and uploaded in 1 MB chunks
with resume (`src/lib/queue.ts`); a small service worker caches the app shell;
fonts (Noto Sans, Noto Naskh Arabic) are bundled; `dir="rtl"` for Sorani, Arabic
and Persian; strings come from `../locales/*.json`, with English shown when a
string still says `[TRANSLATION_NEEDED]`.

## Develop

Node 22. With the backend running on port 8000:

```bash
npm ci
```

```bash
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`. `npm run check` and
`npm run build` run the same checks as CI.

## Design system

`src/app.css` holds the tokens and shared classes. The palette comes from natural
dyes (wool paper, walnut ink, madder, indigo, ochre) and avoids political
colour combinations and symbols. Type: Source Serif 4 (display), Noto Sans
(text), Noto Naskh Arabic (Arabic script), all self-hosted under the SIL OFL.
The woven waveform motif (`components/Weave.svelte`) is decorative and
deterministic; it never decodes audio. The word map keeps the Okabe–Ito palette
for colour-vision accessibility.
