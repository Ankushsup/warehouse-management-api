#!/bin/sh
set -eu
: "${DATABASE_URL:?Set the persistent PostgreSQL connection URL}"
: "${DJANGO_SECRET_KEY:?Set a private Django secret key}"
python manage.py migrate --noinput
python manage.py seed_demo --hosted
exec gunicorn warehouse.wsgi:application --bind "${HOST:-0.0.0.0}:${PORT:-8000}" --workers 2 --threads 2 --access-logfile -
