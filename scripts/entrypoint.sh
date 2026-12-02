#!/bin/sh
set -eu

python backend/manage.py bootstrap_ohdi
python backend/manage.py collectstatic --noinput
exec "$@"
