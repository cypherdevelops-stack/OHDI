from django.core.management.base import BaseCommand

from quality.anomaly_detector import scan_all_anomalies


class Command(BaseCommand):
    help = "Scan current facility submissions for statistical and operational anomalies."

    def handle(self, *args, **options):
        alerts = scan_all_anomalies()
        self.stdout.write(self.style.SUCCESS(f"Anomaly scan complete: {len(alerts)} alerts detected or refreshed."))
