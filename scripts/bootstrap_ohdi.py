"""Initialize OHDI with users and synthetic data.

Run from the repository root with: python scripts/bootstrap_ohdi.py
This is safe to rerun; existing passwords and records are preserved.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.core.management import call_command


if __name__ == "__main__":
    call_command("bootstrap_ohdi")
