from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

from data_management.models import ImportJob

from .models import BackupRecord, OperationalAlert


def _alert(component, fingerprint, severity, message):
    alert, created = OperationalAlert.objects.get_or_create(
        fingerprint=fingerprint,
        resolved_at=None,
        defaults={"component": component, "severity": severity, "message": message},
    )
    if not created:
        alert.component = component
        alert.severity = severity
        alert.message = message
        alert.save(update_fields=["component", "severity", "message", "last_seen"])
    return alert


def _resolve(fingerprint):
    OperationalAlert.objects.filter(fingerprint=fingerprint, resolved_at=None).update(resolved_at=timezone.now())


def run_operational_checks():
    checks = {"database": "ok", "import_worker": "ok", "backup": "ok"}
    issues = []
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        _resolve("database-unavailable")
    except Exception as exc:
        checks["database"] = "error"
        issues.append(_alert("database", "database-unavailable", OperationalAlert.Severity.CRITICAL, str(exc)))

    now = timezone.now()
    stale_queue = ImportJob.objects.filter(status=ImportJob.Status.QUEUED, queued_at__lt=now - timedelta(minutes=15)).exists()
    stale_running = ImportJob.objects.filter(status=ImportJob.Status.RUNNING, started_at__lt=now - timedelta(hours=1)).exists()
    if stale_running:
        checks["import_worker"] = "error"
        issues.append(_alert("import_worker", "import-worker-stalled", OperationalAlert.Severity.CRITICAL, "An import job has been running for more than one hour."))
    elif stale_queue:
        checks["import_worker"] = "warning"
        issues.append(_alert("import_worker", "import-queue-delayed", OperationalAlert.Severity.WARNING, "Import jobs have been queued for more than fifteen minutes."))
    else:
        _resolve("import-worker-stalled")
        _resolve("import-queue-delayed")

    latest_backup = BackupRecord.objects.filter(status=BackupRecord.Status.SUCCEEDED).first()
    if not latest_backup or latest_backup.created_at < now - timedelta(days=2):
        checks["backup"] = "warning"
        issues.append(_alert("backup", "backup-stale", OperationalAlert.Severity.WARNING, "No successful database backup has been recorded in the last two days."))
    else:
        _resolve("backup-stale")
    return checks, issues
