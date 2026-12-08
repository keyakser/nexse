# Security and privacy review (milestone 8)

Date: 2026-12-08. Scope: the code in this repository. This is a self-review by
the developers, not an external audit. An independent review is recommended
before launch, together with the legal review of PRIVACY.md and the consent
text (both marked `[LEGAL_REVIEW_NEEDED]`).

## What was checked

| Area | Result |
| --- | --- |
| **Client addresses** | Not logged by Caddy (no `log` directive), gunicorn (no access log) or Django (logging filter). `X-Forwarded-For`/`X-Real-IP` are stripped at the edge, so the app never sees addresses. Test: `tests/test_logging.py`. |
| **Location precision** | Only province/district ids from the gazetteer; no GPS or geolocation API (`Permissions-Policy: geolocation=()`). Free-text locality notes are stored but never returned by any API, admin page, reviewer page or release. Tests: `test_atlas.py`, `test_admin.py`, `test_release.py`. |
| **k-anonymity** | Counts and recordings shown only for units with ≥ K approved contributors; province aggregation otherwise; releases recompute the rule over released speakers only. 100% branch coverage of `nexse/lib/kanon.py`. |
| **Consent** | Map consent required server-side; dataset/training consent checked at release time; consent texts immutable once used; spoken-consent clips never public, only moderators can listen. |
| **Withdrawal** | Token shown once, stored only as SHA-256; deletion removes rows and audio objects and leaves tombstones; releases exclude tombstoned ids; e2e test `tests/test_e2e.py`. Email addresses for the code are used once and never stored. |
| **Uploads** | Size limit (25 MB), 1 MB chunks, magic-byte sniffing before ffmpeg, SHA-256 verification, per-contributor upload cap, upload keys expire (14 days) and are hashed. ffmpeg runs with fixed argument lists (no shell). Metadata stripped. |
| **Authentication** | Contributors have no accounts. Reviewers/admins use Django auth (PBKDF2, 12-char minimum). Role checks on every reviewer view; tests in `test_validation.py`. |
| **CSRF / sessions** | Django CSRF on all state-changing endpoints (`X-CSRFToken`); `Secure` cookies when not in debug; `SameSite=Lax`; HSTS. |
| **CSP** | `default-src 'self'`, no inline scripts or styles, no third-party origins (SPA and Django). CI fails if the built SPA references unexpected origins. |
| **Injection** | ORM only (no raw SQL); templates auto-escape; user text is NFC-normalised and length-limited; JSON body size limited to 64 KB. |
| **Rate limiting** | Global per-endpoint buckets for contributor creation and withdrawal, per-upload-key buckets for uploads. No addresses needed. |
| **Dependencies** | `pip-audit` in CI; npm lockfile committed; MapLibre GL has no telemetry; no runtime calls to other hosts. |
| **Audit log** | Moderator/admin actions recorded with ids and field names only, append-only in the admin. |
| **Public audio** | Served only for approved, disclosed recordings; reviewer audio `Cache-Control: no-store`. |

## Known limitations and follow-ups

1. **Voices are identifying.** Speaker recognition can link recordings to people
   who are known from elsewhere. This is stated in the consent text and the
   DATASHEET; it cannot be engineered away.
2. **Global rate limits** can be exhausted by one abuser, blocking others
   (availability, not confidentiality). Edge-hashed per-client limits are a
   possible improvement (ADR 0006).
3. **Network observers** in-country can see that someone connects to the domain.
4. **Backups** contain withdrawn data until they expire (keep retention short).
5. **Admin accounts** are high-value: use long unique passwords; consider adding
   two-factor authentication (e.g. `django-otp`, free software) before launch.
6. **Free-text fields** (written forms, own speech label, suggestions) may contain
   personal data typed by contributors. Written forms can be hidden by
   moderators; the own speech label is never published.
7. **Service worker** caches only the app shell; queued recordings stay in the
   browser's IndexedDB until uploaded (on shared devices, finishing the session
   is advised; the done page says to keep it open until uploads finish).
8. **Kurdish place names from OpenStreetMap** were not imported in this build
   (the Overpass API refused requests); a Geofabrik extract import is the
   suggested next step.

## Accessibility pass

* Keyboard: all actions are buttons/links; skip link; focus moves to the page
  heading on navigation; visible focus outline; the map has a list-based
  alternative (places list, search, unit panel) because the canvas is not
  keyboard-operable.
* Screen readers: labelled form fields, `role=status`/`alert` for messages,
  meter role for the recording level, `aria-pressed` on toggles, `lang`/`dir`
  set on the document and on Kurdish text (`dir="auto"`).
* Colour: word-map palette is Okabe–Ito (colour-blind safe); choropleth also
  has a text list; contrast of body text ≥ 4.5:1.
* Touch targets ≥ 44 px; respects `prefers-reduced-motion`.
* `svelte-check --fail-on-warnings` enforces Svelte's a11y lint rules in CI.
* Not yet done: testing with real screen-reader users and with Kurdish-speaking
  older users; this should happen before launch.
