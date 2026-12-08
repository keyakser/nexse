# 0006. No IP addresses in logs

* Status: accepted
* Date: 2026-12-08

## Decision

* Caddy: no `log` directive (Caddy writes no access log by default).
* The proxy removes `X-Forwarded-For` / `X-Real-IP`, so the application never
  receives client addresses.
* gunicorn runs without an access log. Django's `django.server` logger is silenced
  and a logging filter removes request objects and IP-like strings from records.
* nginx example: `access_log off` or a format without `$remote_addr`.
* Rate limiting currently uses global buckets per endpoint and per-upload-key
  buckets (see `nexse/core/ratelimit.py`), so no client address is needed. A
  possible later improvement would use keys derived at the edge from a hash of the
  address with a secret that rotates daily, kept only in memory with short TTLs.

## Trade-off

Abuse investigation is harder without IPs. We accept this: privacy wins, and abuse
is handled by review (two approvals), flags and rate limits.
