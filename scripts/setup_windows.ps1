$ErrorActionPreference = "Stop"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python backend\manage.py makemigrations accounts facilities data_management quality audit
python backend\manage.py migrate
python backend\manage.py seed_demo
Write-Host "OHDI setup complete. Create a superuser if needed, then run: python backend\manage.py runserver"
