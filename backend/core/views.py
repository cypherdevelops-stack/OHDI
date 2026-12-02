from django.contrib.admin.views.decorators import staff_member_required
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.contrib.auth.decorators import login_required
from analytics.services import build_dashboard_context
from audit.models import AuditEvent
from data_management.models import ImportJob
from integrations.models import IntegrationRun
from .models import BackupRecord, OperationalAlert
from .operations import run_operational_checks


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


@login_required
def dashboard(request):
    context = build_dashboard_context(request.user)
    return render(request, "dashboard.html", context)


def healthz(request):
    checks, issues = run_operational_checks()
    status = 503 if any(issue.severity == OperationalAlert.Severity.CRITICAL for issue in issues) else 200
    return JsonResponse({"status": "ok" if status == 200 else "degraded", "checks": checks}, status=status)


def ping(request):
    """Minimal no-database liveness endpoint for uptime monitors."""
    return JsonResponse({"status": "ok"})


@staff_member_required
def monitoring(request):
    return render(request, "monitoring/index.html", {
        "queued_jobs": ImportJob.objects.filter(status=ImportJob.Status.QUEUED).count(),
        "running_jobs": ImportJob.objects.filter(status=ImportJob.Status.RUNNING).count(),
        "failed_jobs": ImportJob.objects.filter(status=ImportJob.Status.FAILED).count(),
        "recent_jobs": ImportJob.objects.select_related("facility", "created_by", "submission")[:20],
        "recent_runs": IntegrationRun.objects.select_related("endpoint", "initiated_by")[:10],
        "recent_backups": BackupRecord.objects.all()[:10],
        "recent_events": AuditEvent.objects.select_related("user")[:10],
        "open_alerts": OperationalAlert.objects.filter(resolved_at__isnull=True)[:20],
    })
