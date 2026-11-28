import hashlib
import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from core.models import BackupRecord


class Command(BaseCommand):
    help = "Create a database backup and remove backups older than the retention period."

    def add_arguments(self, parser):
        parser.add_argument("--retention-days", type=int, default=int(os.getenv("OHDI_BACKUP_RETENTION_DAYS", "30")))
        parser.add_argument("--output-dir", default=str(settings.BACKUP_DIR))
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        output_dir = Path(options["output_dir"]).resolve()
        if options["retention_days"] < 1:
            raise CommandError("Retention must be at least one day.")
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
        suffix = "sqlite3" if connection.vendor == "sqlite" else "sql"
        target = output_dir / f"ohdi_{timestamp}.{suffix}"
        if options["dry_run"]:
            self.stdout.write(f"Would create {target}")
            return
        record = None
        try:
            if connection.vendor == "sqlite":
                source = Path(connection.settings_dict["NAME"]).resolve()
                if not source.exists():
                    raise CommandError(f"SQLite database does not exist: {source}")
                shutil.copy2(source, target)
                backend = "sqlite"
            elif connection.vendor == "postgresql":
                db = connection.settings_dict
                command = ["pg_dump", "--format=plain", "--file", str(target), "--dbname", db["NAME"]]
                env = os.environ.copy()
                if db.get("HOST"):
                    env["PGHOST"] = str(db["HOST"])
                if db.get("PORT"):
                    env["PGPORT"] = str(db["PORT"])
                if db.get("USER"):
                    env["PGUSER"] = str(db["USER"])
                if db.get("PASSWORD"):
                    env["PGPASSWORD"] = str(db["PASSWORD"])
                subprocess.run(command, check=True, env=env, capture_output=True, text=True)
                backend = "postgresql"
            else:
                raise CommandError(f"Unsupported database backend: {connection.vendor}")
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            record = BackupRecord.objects.create(filename=str(target), backend=backend, status=BackupRecord.Status.SUCCEEDED, size_bytes=target.stat().st_size, checksum=digest)
            self.stdout.write(self.style.SUCCESS(f"Created backup {target} ({record.size_bytes} bytes)."))
        except Exception as exc:
            if target.exists():
                target.unlink()
            record = BackupRecord.objects.create(filename=str(target), backend=connection.vendor, status=BackupRecord.Status.FAILED, error_message=str(exc))
            raise CommandError(str(exc)) from exc
        finally:
            cutoff = timezone.now() - timedelta(days=options["retention_days"])
            old_records = BackupRecord.objects.filter(created_at__lt=cutoff)
            for old in old_records:
                old_path = Path(old.filename)
                if old_path.is_file() and old_path.parent == output_dir:
                    old_path.unlink()
                old.delete()
