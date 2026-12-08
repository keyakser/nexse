# Deployment guide

Nexşe runs as five containers (Docker Compose): PostgreSQL/PostGIS, Redis,
the Django web app, a Celery worker for audio, and Caddy (TLS, static SPA,
reverse proxy). One small VPS (2 vCPU, 4 GB RAM, 40 GB disk) is enough to start.

## 1. Choose hosting (privacy first)

* EU jurisdiction (see [ADR 0002](decisions/0002-hosting-and-jurisdiction.md)).
* A provider that does not require putting a CDN or proxy in front of the site.
* Full-disk encryption if offered; backups encrypted (below).

## 2. Prepare the server

Install Docker Engine with the Compose plugin, and point a DNS name (A/AAAA
record) at the server. Open ports 80 and 443 only.

```bash
git clone https://github.com/keyakser/nexse.git
```

```bash
cd nexse && cp .env.example .env
```

Edit `.env`:

| Variable | Value |
| --- | --- |
| `NEXSE_DEBUG` | `0` |
| `DEV` | `0` |
| `NEXSE_DOMAIN` | your domain, e.g. `nexse.example.org` (Caddy gets a certificate automatically) |
| `NEXSE_ALLOWED_HOSTS` | the same domain |
| `NEXSE_CSRF_TRUSTED_ORIGINS` | `https://nexse.example.org` |
| `NEXSE_SECRET_KEY` | a long random value (`openssl rand -base64 48`) |
| `POSTGRES_PASSWORD` | a long random value |
| `NEXSE_EMAIL_*` | SMTP for withdrawal-code emails (optional; without it, no email is offered) |
| `NEXSE_CONTACT_EMAIL`, `NEXSE_OPERATOR_NAME` | as published in the privacy notice |

Never commit `.env`.

## 3. Build and start

```bash
docker compose build
```

```bash
docker compose up -d
```

The web container applies migrations and collects static files on start.
Then, once:

```bash
docker compose exec web python manage.py import_gazetteer --gazetteer-version 2026.12-1
```

```bash
docker compose exec web python manage.py sync_focus_regions
```

```bash
docker compose exec web python manage.py createsuperuser
```

Import a prompt set written by linguists (Admin → Prompt sets → Import, or
`manage.py import_prompts <file> --activate`). **Never activate the placeholder
set in production, and never run `seed_demo`** (it refuses when `NEXSE_DEBUG=0`).

Publish a reviewed consent version in the admin and make it current. The
built-in `0-draft` text is marked `[LEGAL_REVIEW_NEEDED]`.

Add reviewers: Admin → Users → add to the `validator`, `linguist` or
`moderator` group.

## 4. Scheduled jobs (cron on the host)

```cron
# Remove unfinished uploads and expired upload keys
30 3 * * *  cd /srv/nexse && docker compose exec -T web python manage.py cleanup_uploads
# Encrypted database + audio backup (example with restic; configure its repo and password)
0 4 * * *   /srv/nexse/deploy/backup.sh
```

Backups must also be purged of withdrawn data: keep a short retention (e.g. 14
days) so a withdrawal reaches backups within that time, and say so in PRIVACY.md.

## 5. Dataset releases

```bash
docker compose exec web python manage.py build_release v2027.01 --out /data/releases --archive
```

Check `DATASHEET.md` and `metadata.json`, then publish the archive and its
SHA-256 (also stored in Admin → Releases). Publish through a channel that does
not track downloaders.

## 6. Updating

```bash
git pull && docker compose build && docker compose up -d
```

## 7. Logging rules

Do not add access logs to Caddy, gunicorn or any proxy. If a hosting provider
adds a load balancer, confirm it does not log client addresses, or do not use
it. See [ADR 0006](decisions/0006-no-ip-logging.md).

## Notes for development machines

On macOS with a project path containing non-ASCII characters (e.g. `NEXŞE`),
Compose's bake builder may fail. Build the images directly and start without
building:

```bash
docker build --build-arg DEV=1 -f backend/Dockerfile -t nexse-backend:local .
```

```bash
docker build -f frontend/Dockerfile -t nexse-frontend:local .
```

```bash
docker compose up -d --no-build
```
