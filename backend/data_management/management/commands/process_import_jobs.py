import time

from django.core.management.base import BaseCommand

from data_management.services import process_import_job


class Command(BaseCommand):
    help = "Process queued asynchronous facility import jobs."

    def add_arguments(self, parser):
        parser.add_argument("--job", type=int, help="Process one specific queued job.")
        parser.add_argument("--worker", action="store_true", help="Keep polling for queued jobs.")
        parser.add_argument("--interval", type=int, default=5, help="Polling interval in seconds for --worker.")

    def handle(self, *args, **options):
        if options.get("job"):
            job = process_import_job(options["job"])
            if not job:
                self.stdout.write(self.style.WARNING("No queued job found."))
            else:
                self.stdout.write(f"Job {job.pk}: {job.status}")
            return
        while True:
            job = process_import_job()
            if job:
                style = self.style.SUCCESS if job.status == "SUCCEEDED" else self.style.ERROR
                self.stdout.write(style(f"Job {job.pk}: {job.status}"))
                if not options.get("worker"):
                    return
                continue
            if not options.get("worker"):
                self.stdout.write("No queued import jobs.")
                return
            time.sleep(max(1, options["interval"]))
