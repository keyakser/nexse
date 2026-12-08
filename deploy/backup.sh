#!/bin/sh
# Example nightly backup: database dump + audio, encrypted with restic.
# Configure RESTIC_REPOSITORY and RESTIC_PASSWORD_FILE in the environment
# (keep the password off the server's backup target). Short retention keeps
# withdrawals effective in backups: see docs/deployment.md.
set -eu
cd "$(dirname "$0")/.."
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > "$TMP/nexse.dump"
docker compose cp web:/data/audio "$TMP/audio"
restic backup --tag nexse "$TMP"
restic forget --tag nexse --keep-daily 14 --prune
