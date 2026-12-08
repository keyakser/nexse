# 0002. Hosting and jurisdiction

* Status: accepted
* Date: 2026-12-08

## Context

Voice recordings are personal data. Contributors live in Turkey, Iraq, Iran and
Syria, where access to such data by authorities could endanger them.

## Decision

* The hosted instance runs on a server in **Germany (EU)**, under the GDPR.
* Production data (database, audio, backups) stays in the EU. No service that moves
  data outside the EU is used (no US cloud storage, CDNs, email relays outside the
  EU, error trackers, analytics).
* The application stays **self-hostable on a single small VPS anywhere**: one
  `docker compose up`, local filesystem storage by default, S3-compatible storage
  (MinIO, Garage) optional.
* The operator name defaults to "Nexşe community project" and is a config value.
  [LEGAL_REVIEW_NEEDED] A legal data controller must be named before public launch.

## Consequences

* Outgoing email (for the optional withdrawal link) needs an EU-based SMTP provider
  or a self-hosted relay. To be decided in milestone 2; email stays optional.
* Backups must go to EU storage, encrypted.
* Self-hosters in other jurisdictions take on their own legal exposure; the docs
  must say so.
