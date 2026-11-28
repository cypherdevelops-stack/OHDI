#!/usr/bin/env bash
set -euo pipefail
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
python backend/manage.py makemigrations accounts facilities data_management quality audit
python backend/manage.py migrate
python backend/manage.py seed_demo
echo "OHDI setup complete. Run: python backend/manage.py createsuperuser && python backend/manage.py runserver"
