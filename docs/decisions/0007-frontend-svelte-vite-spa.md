# 0007. Frontend: Svelte 5 + Vite single-page app, served by Caddy

* Status: accepted
* Date: 2026-12-08

## Context

The contributor flow must work on cheap phones, offline, under a strict
Content-Security-Policy (`script-src 'self'`, no inline scripts), with no CDN
and no third-party requests. The first screen must stay under 200 KB of
gzipped JavaScript.

SvelteKit's default output injects an inline bootstrap `<script>`, which
needs a nonce or hash in the CSP and a Node server or adapter. That adds
moving parts for no user-visible gain here.

## Decision

* Svelte 5 (runes) compiled by Vite into static files. No SvelteKit.
* A ~30-line history router (`src/lib/router.svelte.ts`) for six routes.
* MapLibre GL is imported dynamically only on `/map`, so it is not part of
  the first-screen budget.
* Fonts (Noto Sans, Noto Naskh Arabic) are bundled from `@fontsource`.
* A handwritten service worker caches the app shell; recordings waiting to
  upload live in IndexedDB (no wrapper library).
* The SPA is built in Docker (`frontend/Dockerfile`) and copied into the Caddy
  image, which also proxies `/api`, `/admin` and `/validate` to Django.
* `scripts/budget.mjs` fails the build if first-screen JS exceeds 200 KB gzip.

## Consequences

* No server-side rendering. Search engines see little; acceptable for a
  contribution tool. The landing text is short and also in the README.
* Strict CSP works unchanged for the SPA (`style-src 'self'` too: Svelte
  writes styles through the CSSOM, which CSP does not block).
* Validator and admin pages are Django templates, so reviewers get a robust,
  server-rendered UI that does not depend on the SPA build.

## Privacy trade-offs

None. Everything is same-origin; there are no runtime requests to other hosts.
