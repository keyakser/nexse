# Architecture decision records

Short records of decisions that are hard to reverse or that trade something off.
Copy `0000-template.md`, number it, and keep it short.

| # | Decision | Status |
| --- | --- | --- |
| [0001](0001-tech-stack.md) | Django + PostGIS + Celery backend, Svelte PWA frontend | accepted |
| [0002](0002-hosting-and-jurisdiction.md) | EU hosting (Germany), self-hostable on one VPS | accepted |
| [0003](0003-gazetteer-sources.md) | geoBoundaries gbOpen (pinned) for boundaries; OSM tags for Kurdish names | accepted |
| [0004](0004-dataset-license.md) | CC BY-SA 4.0 for the dataset, as a single config value | accepted |
| [0005](0005-withdrawal-and-tombstones.md) | Hashed withdrawal tokens, hard delete, id-only tombstones | accepted |
| [0006](0006-no-ip-logging.md) | No IP addresses anywhere in logs; proxy strips forwarding headers | accepted |
| [0007](0007-frontend-svelte-vite-spa.md) | Svelte 5 + Vite SPA served by Caddy (no SvelteKit) | accepted |
| [0008](0008-optional-membership-and-leaderboard.md) | Optional membership, community review, opt-in leaderboard | accepted |
| [0009](0009-machine-draft-translations-and-wikidata-names.md) | Machine-draft UI translations; Wikidata labels for place names | accepted |
