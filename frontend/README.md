# Nexşe frontend

SvelteKit progressive web app, built in **milestone 2** (contributor flow) and
**milestone 5** (public map). Planned constraints:

* first contributor screen under 200 KB of JavaScript (gzip), usable on a cheap
  Android phone over 3G;
* offline-first: recordings in IndexedDB, resumable chunked upload;
* self-hosted fonts covering Kurdish Latin (ê î û ç ş) and Arabic script;
* RTL layout for Sorani, Arabic and Persian;
* no external requests: no CDNs, analytics, or commercial tile APIs
  (MapLibre GL with a self-hosted PMTiles file);
* UI strings from `../locales/*.json`.
