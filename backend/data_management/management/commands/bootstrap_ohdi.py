from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = "Initialize OHDI: apply migrations, create missing users, and seed synthetic test data."

    def add_arguments(self, parser):
        parser.add_argument("--skip-migrations", action="store_true")

    def handle(self, *args, **options):
        if not options["skip_migrations"]:
            self.stdout.write("Applying database migrations...")
            call_command("migrate", interactive=False, verbosity=0)
        self.stdout.write("Creating missing role users...")
        call_command("ensure_initial_users")
        if getattr(settings, "OHDI_DATA_MODE", "synthetic").lower() == "production":
            self.stdout.write(self.style.SUCCESS("Production data mode enabled; synthetic data seeding skipped."))
            return
        self.stdout.write("Seeding synthetic facilities, indicators and submissions...")
        call_command("seed_demo")
        self.stdout.write(self.style.SUCCESS("OHDI bootstrap complete. The database contains synthetic test data."))
