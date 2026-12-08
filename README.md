# Nexşe

**Nexşe** ("map" in Kurdish) is an open, community-contributed voice map of Kurdish.
Speakers of any Kurdish variety record a fixed set of prompts, and optionally free
speech, in their own local speech. They tag each recording with the province and
district their speech comes from, anywhere in the Kurdish-speaking areas of Turkey,
Iraq, Iran and Syria. On a public map, anyone can hear how the same sentence or
meaning sounds in different places. All recordings and metadata are published as a
versioned, openly licensed dataset.

> Status: **all 8 milestones implemented**, not yet launched. Before launch it
> needs real prompts from linguists, Kurdish translations, a legal review of the
> privacy notice and consent text, and an independent security review. See
> [docs/security-review.md](docs/security-review.md).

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
for development (`NEXSE_DOMAIN=http://localhost` serves plain HTTP locally). Then:

```bash
docker compose up -d --build
```

Migrations run when the web container starts. Load the boundaries and focus
regions, create an admin, and (development only) synthetic demo data:

```bash
docker compose exec web python manage.py import_gazetteer --gazetteer-version 2026.12-1
```

```bash
docker compose exec web python manage.py sync_focus_regions
```

```bash
docker compose exec web python manage.py createsuperuser
```

```bash
docker compose exec web python manage.py seed_demo
```

`seed_demo` activates the placeholder prompt set and adds approved recordings
that are **sine tones**, with written forms like `DEMO_FORM_1_A`. No real voices,
no Kurdish text.

| URL | What |
| --- | --- |
| http://localhost/ | Landing page |
| http://localhost/contribute | Contributor flow (needs a microphone; use a normal browser) |
| http://localhost/map | Voice map, compare mode, word map, spellings |
| http://localhost/listen | Listen & check (community review, needs a free account: /signup) |
| http://localhost/community | Opt-in leaderboard and project totals |
| http://localhost/how-it-works, /why, /faq, /data | Guide, mission, FAQ with community rules, dataset releases |
| http://localhost/withdraw | Withdraw with the secret code |
| http://localhost/validate/ | Reviewers (validator / linguist / moderator groups) |
| http://localhost/admin/ | Administration: dashboard (totals, work queues, 30-day activity, recent changes from the audit log) and editing of all data; translation status at `/admin/translations/` |

The gazetteer import downloads about 100 MB of boundary files from geoBoundaries
(pinned snapshot). Files are cached in the `app-data` volume, so later runs can
use `--offline`.

Run the tests:

```bash
docker compose exec web pytest
```

Build a dataset release:

```bash
docker compose exec web python manage.py build_release v2027.01 --out /data/releases --archive
```

For production, follow [docs/deployment.md](docs/deployment.md).

## Repository layout

```
backend/            Django + GeoDjango API, admin, importers, tests
  nexse/lib/        pure-Python rules: k-anonymity, tokens, text folding (100% tested)
  nexse/gazetteer/  countries, provinces, districts, place names, importers
  nexse/contributions/  contributors, uploads, audio pipeline, withdrawal, demo seed
  nexse/prompts/        prompt sets (immutable versions) and import
  nexse/validation/     review workflow, transcripts, tags, flags, variant groups, /validate pages
  nexse/atlas/          public map API (k-anonymity applied)
  nexse/releases/       dataset release builder
config/             focus_regions.yaml, gazetteer_sources.yaml (team-maintained)
prompts/            prompt sets authored by linguists (placeholders for now)
locales/            UI strings (English and Turkish filled, Kurdish placeholders)
deploy/             Caddy and nginx examples with IP logging disabled
docs/               architecture, threat model, geography, decisions (ADRs)
frontend/           Svelte 5 + Vite PWA: contributor flow and map (served by Caddy)
```

## Milestones

All implemented:

1. ✅ Skeleton, data model, gazetteer
2. ✅ Contributor flow (consent, prompts, offline recording, upload, withdrawal)
3. ✅ Audio pipeline (metadata stripping, Opus stream, 16 kHz FLAC) and storage
4. ✅ Validation (two approvals, transcripts, variation tags, flags, variant groups)
5. ✅ Public map (compare mode, word map, spelling view, k-anonymity, RTL)
6. ✅ Admin (prompt import, consent versions, translation status, audit log)
7. ✅ Dataset releases (manifest, DATASHEET, Common Voice–compatible manifest)
8. ✅ Hardening (accessibility pass, JS budget in CI, security review, end-to-end test, deployment guide)

Still needed from people, not code: prompts, Kurdish translations, Kurdish
place names, legal review, reviewers.

## Licences

* Code: [AGPL-3.0-or-later](LICENSE)
* Dataset: [CC BY-SA 4.0](DATA_LICENSE) (one config value, see
  [ADR 0004](docs/decisions/0004-dataset-license.md))
* Boundaries: geoBoundaries / OCHA / OpenStreetMap, see [docs/geography.md](docs/geography.md)

## Contact

Operator: Nexşe community project (a non-profit foundation is planned).
Contact: info@kurdolingo.com (temporary; configurable as `NEXSE_CONTACT_EMAIL`).
Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md).
