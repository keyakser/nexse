# 0001. Technology stack

* Status: accepted
* Date: 2026-12-08

## Context

A small volunteer team must be able to maintain Nexşe for years. We need GIS
(polygons, point-in-polygon, simplification), a moderator UI, background audio
jobs, and a mobile-first, offline-capable contributor app on cheap Android phones.

## Decision

* **Backend:** Python 3.12, Django 5.2 LTS, Django REST Framework, GeoDjango.
  The Django admin is the first moderator/linguist tool.
* **Database:** PostgreSQL 16 + PostGIS 3.4; `pg_trgm` for substring search on
  folded names.
* **Jobs:** Celery with Redis (Redis runs without persistence; jobs are re-creatable).
* **Frontend (milestone 2):** Svelte + Vite static PWA (see ADR 0007; SvelteKit was dropped), MapLibre GL,
  self-hosted fonts (Noto Sans / Noto Naskh Arabic or similar with full Kurdish
  Latin and Arabic coverage). Svelte keeps the first screen well under the 200 KB
  JS budget.
* **Deployment:** Docker Compose; Caddy as reverse proxy (nginx example provided).
* **CI:** GitHub Actions (the repository is on GitHub). Nothing in the build depends
  on GitHub-specific features beyond the workflow file, so moving to
  Forgejo/Codeberg Actions stays easy.
* Privacy-critical rules are pure Python in `nexse/lib/` with 100% coverage.

## Consequences

* GeoDjango needs GDAL/GEOS/PROJ system libraries; they are in the Docker image and
  installed in CI. Developers without Docker cannot run the backend easily.
* No dependency in the stack contacts external servers at runtime.
* Import-time network access only: geoBoundaries files and Overpass (OSM) queries,
  run by an administrator, cached on disk, no personal data sent.
