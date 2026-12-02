web: sh -c "python backend/manage.py bootstrap_ohdi && python backend/manage.py collectstatic --noinput && gunicorn config.wsgi:application --pythonpath backend --log-file -"
