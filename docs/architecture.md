# Architecture

Nexşe is a deliberately boring system that a small volunteer team can run on one
small VPS.

```
                       ┌──────────────────────────────┐
 browser (PWA) ──TLS──▶│ Caddy  (no access log,       │
  IndexedDB queue      │  strips X-Forwarded-For)     │
  MediaRecorder        └──────┬───────────────┬───────┘
                              │               │ /static, PMTiles, fonts
                              ▼               ▼
                       ┌─────────────┐   static files
                       │ Django +    │
                       │ DRF (web)   │──────┐
                       └──────┬──────┘      │ jobs
                              │             ▼
                ┌─────────────┴──┐   ┌──────────────┐
                │ PostgreSQL +   │   │ Celery worker │── ffmpeg (M3)
                │ PostGIS        │   │  (+ Redis)    │
                └────────────────┘   └──────┬───────┘
                                            ▼
                                  object storage: local FS
                                  or S3-compatible (MinIO/Garage)
```

## Components

| Component | Choice | Notes |
| --- | --- | --- |
| API, admin | Django 5.2 LTS, Django REST Framework | Admin doubles as moderator tool at first |
| Database | PostgreSQL 16 + PostGIS 3.4 | Boundaries, centroids, `pg_trgm` for search |
| Jobs | Celery + Redis | Audio transcoding, k-anonymity recompute, releases |
| Audio | ffmpeg (M3) | Original kept; Opus for streaming; 16 kHz FLAC for dataset |
| Storage | local filesystem or S3-compatible | chosen by config; EU-only for the hosted instance |
| Frontend | Svelte 5 + Vite PWA ([ADR 0007](decisions/0007-frontend-svelte-vite-spa.md)) | First screen < 200 KB JS gzip; offline queue in IndexedDB |
| Map | MapLibre GL + self-hosted Protomaps PMTiles (M5) | No commercial tile API |
| Proxy | Caddy (nginx example provided) | TLS, no IP logging |
| CI | GitHub Actions | lint, types, tests, migrations check, audit, image build |

## Backend layout

```
backend/
  config/                settings (env-driven), urls, wsgi, celery
  nexse/lib/             pure Python, no Django: kanon, tokens, textfold, scripts
  nexse/core/            Variety, ConsentVersion, AuditLog, logging filter, CSP
  nexse/gazetteer/       Country, Province, District, PlaceName, GazetteerVersion/Source,
                         importers (geoBoundaries, OSM names), focus regions, API
  nexse/prompts/         PromptSet, Prompt, Concept, PictureAsset
  nexse/contributions/   Contributor, Recording, Suggestion, WithdrawalTombstone
  nexse/validation/      Review, Transcript, VariationTag, VariantGroup, Flag
  nexse/releases/        Release
```

Rules that matter for privacy live in `nexse/lib/` as pure functions with 100%
test coverage, so they can be read and checked without knowing Django.

## Data model overview

* **Variety**: code, names per language, script, direction. Adding one is data.
* **Country → Province → District**: stable string ids, official + Latin names,
  Kurdish names in `PlaceName` (with source and review status), `geom`, `geom_web`,
  `centroid`, `introduced_in` / `superseded_in` / `superseded_by`, `is_focus`.
  Districts cache `approved_contributor_count` and `is_public` (k-anonymity).
* **Contributor**: random UUID; optional pseudonym and bands; variety; location of
  speech (country, province, optional district); private locality note; residence
  country; three consent flags + consent version + language; assisted flag; hash of
  the withdrawal token.
* **Recording**: prompt or free speech or spoken consent; `is_local_alternative`;
  verbatim `local_written_form` (NFC only) and its script; variant group; storage
  keys; audio facts; status.
* **Transcript** (transcript / standard equivalent / gloss) and **VariationTag**:
  append-only with versions.
* **Review**: one per reviewer per recording (two approvals needed).
* **VariantGroup**: manual grouping of forms per concept/prompt.
* **WithdrawalTombstone**: random recording ids only.
* **Release**: version, licence, counts, checksum, withdrawals excluded.

Database constraints enforce some rules directly: map consent is required,
prompt recordings need a prompt, a place name belongs to exactly one unit.

## Text handling

* Contributor text is stored exactly as typed, after Unicode NFC normalisation.
* Search uses separate folded keys (`nexse.lib.textfold.fold`): diacritics removed,
  Turkish dotless i, Arabic-script letter variants unified, harakat and tatweel
  removed. Folded keys are never shown.
* Script detection (`nexse.lib.scripts`) only suggests; contributors can correct it.

## Configuration

Everything deployment-specific is an environment variable (see `.env.example`),
including operator name, contact address, dataset licence and k. Team-maintained
lists are YAML files in `config/`.

## API (so far)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/health` | liveness |
| `GET /api/v1/config` | public config: operator, contact, licence, languages, varieties |
| `GET /api/v1/gazetteer/countries` | countries with local level terms |
| `GET /api/v1/gazetteer/countries/{cc}/provinces?q=` | provinces, focus first, folded search |
| `GET /api/v1/gazetteer/provinces/{id}/districts?q=` | districts of a province |

## Decisions

See [docs/decisions](decisions/).

## Admin dashboard

`/admin/` opens on a dashboard (`nexse/core/dashboard.py`): totals, work queues
(pending recordings, open flags, place names to check, suggestions, provinces
without a Kurdish name), daily activity for the last 30 days, and the latest
audit-log entries. Every figure is counted from the data itself. There are no
visitor or page-view statistics because nothing about visits is recorded
(ADR 0006). Edits made in the admin are written to the audit log as field names
only, never values. Members are managed by display name, and their login name
is not shown. The admin uses the site's theme, served from `/static/` with
self-hosted fonts under the strict CSP.

