from django.core.management.base import BaseCommand, CommandError

from core.operations import run_operational_checks


class Command(BaseCommand):
    help = "Check database, import-worker and backup freshness health."

    def handle(self, *args, **options):
        checks, issues = run_operational_checks()
        self.stdout.write(" ".join(f"{name}={status}" for name, status in checks.items()))
        for issue in issues:
            self.stderr.write(self.style.WARNING(f"{issue.component}: {issue.message}"))
        if any(issue.severity == "CRITICAL" for issue in issues):
            raise CommandError("Critical operational checks failed.")
