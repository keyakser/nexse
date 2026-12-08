# Nexşe

**Nexşe** ("map" in Kurdish) is an open, community-contributed voice map of Kurdish.
Speakers of any Kurdish variety record a fixed set of prompts, and optionally free
speech, in their own local speech. They tag each recording with the province and
district their speech comes from, anywhere in the Kurdish-speaking areas of Turkey,
Iraq, Iran and Syria. On a public map, anyone can hear how the same sentence or
meaning sounds in different places. All recordings and metadata are published as a
versioned, openly licensed dataset.

> Status: **milestone 1 of 8** (skeleton, data model, gazetteer). There is no
> contributor UI or map yet. See [Milestones](#milestones).

## Why

Kurdish is spoken by tens of millions of people but is almost absent from digital
text and audio corpora, because it was excluded from schools and publishing for many
years. Large AI models therefore produce broken Kurdish, mix up varieties, and have
little or no speech support. Regional varieties and the speech of older generations
are disappearing without being recorded.

Nexşe builds a **commons**: data owned by the community, collected with real consent,
that can be withdrawn, and that can never be sold.

## Three questions behind every feature

| Question | Answer in Nexşe |
| --- | --- |
| **Who consented?** | Explicit, granular, versioned consent in the contributor's language before any audio is captured. Assisted mode records the speaker's spoken consent. |
| **Who got paid?** | Nobody. No sales, no ads, no trackers, no analytics SDKs, no external CDNs. |
| **Who can withdraw?** | The contributor, at any time, without an account, using a secret link shown once. |

Read [PRIVACY.md](PRIVACY.md) and [docs/threat-model.md](docs/threat-model.md).

## Varieties

Kurmanji (Kurmancî, Latin script) at launch. The data model and UI support Sorani
(Arabic script, right-to-left), Zazaki / Kirmancki / Dimilki, Hawrami / Gorani and
Southern Kurdish from day one: adding one needs content and translations only.
Nexşe takes no position on whether a variety is a "dialect" or a "language".
Contributors name their variety and local speech in their own terms.

**Nexşe never generates Kurdish text.** Prompts, translations and place names come
from people (linguists, translators, the community, OpenStreetMap).
Placeholders are clearly marked until then.

## Quick start (development)

Requirements: Docker with Compose v2.

```bash
cp .env.example .env
```

Edit `.env`: set `NEXSE_SECRET_KEY`, `POSTGRES_PASSWORD`, and `NEXSE_DEBUG=1` / `DEV=1`
for development. Then:

```bash
docker compose up -d --build
```

```bash
docker compose exec web python manage.py migrate
```

```bash
docker compose exec web python manage.py import_gazetteer --gazetteer-version 2026.12-1
```

```bash
docker compose exec web python manage.py import_osm_names --gazetteer-version 2026.12-1
```

```bash
docker compose exec web python manage.py createsuperuser
```

The admin is at `https://localhost/admin/`, and the gazetteer API at
`https://localhost/api/v1/gazetteer/countries`.

The gazetteer import downloads about 100 MB of boundary files from geoBoundaries
(pinned snapshot) and one Overpass query per country. Files are cached in the
`app-data` volume, so later runs can use `--offline`.

Run the tests:

```bash
docker compose exec web pytest
```

## Repository layout

```
backend/            Django + GeoDjango API, admin, importers, tests
  nexse/lib/        pure-Python rules: k-anonymity, tokens, text folding (100% tested)
  nexse/gazetteer/  countries, provinces, districts, place names, importers
  nexse/contributions, prompts, validation, releases
config/             focus_regions.yaml, gazetteer_sources.yaml (team-maintained)
prompts/            prompt sets authored by linguists (placeholders for now)
locales/            UI strings (English and Turkish filled, Kurdish placeholders)
deploy/             Caddy and nginx examples with IP logging disabled
docs/               architecture, threat model, geography, decisions (ADRs)
frontend/           SvelteKit PWA (milestone 2)
```

## Milestones

1. **Skeleton, data model, gazetteer** (this milestone)
2. Contributor flow (consent, prompts, offline recording, upload, withdrawal)
3. Audio pipeline and object storage
4. Validation (two approvals, transcripts, variation tags, variant groups)
5. Public map (compare mode, word map, spelling view, k-anonymity, RTL)
6. Admin (prompt import, consent versions, translations, audit log)
7. Dataset releases (manifest, DATASHEET, Common Voice–compatible manifest)
8. Hardening (accessibility, performance, security review, end-to-end test)

## Licences

* Code: [AGPL-3.0-or-later](LICENSE)
* Dataset: [CC BY-SA 4.0](DATA_LICENSE) (one config value, see
  [ADR 0004](docs/decisions/0004-dataset-license.md))
* Boundaries: geoBoundaries / OCHA / OpenStreetMap, see [docs/geography.md](docs/geography.md)

## Contact

Operator: Nexşe community project (a non-profit foundation is planned).
Contact: info@kurdolingo.com (temporary; configurable as `NEXSE_CONTACT_EMAIL`).
Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md).
