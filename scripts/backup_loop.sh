#!/bin/sh
set -eu

while true; do
  python backend/manage.py backup_database
  sleep "${OHDI_BACKUP_INTERVAL_SECONDS:-86400}"
done
