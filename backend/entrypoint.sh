#!/bin/sh
# Web container start: apply migrations, collect static files, run gunicorn.
# No access log (privacy): gunicorn only writes errors.
set -e
python manage.py migrate --noinput
python manage.py collectstatic --noinput --verbosity 0
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers "${NEXSE_WEB_WORKERS:-3}" --error-logfile -
