from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("facilities", "0001_initial"),
        ("data_management", "0005_importjob"),
    ]

    operations = [
        migrations.CreateModel(
            name="HealthAlert",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rule_code", models.CharField(max_length=50)),
                ("fingerprint", models.CharField(max_length=180, unique=True)),
                ("severity", models.CharField(choices=[("INFO", "Info"), ("WARNING", "Warning"), ("CRITICAL", "Critical")], max_length=12)),
                ("status", models.CharField(choices=[("OPEN", "Open"), ("ACKNOWLEDGED", "Acknowledged"), ("RESOLVED", "Resolved")], default="OPEN", max_length=16)),
                ("title", models.CharField(max_length=180)),
                ("message", models.TextField()),
                ("detected_value", models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
                ("threshold_value", models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
                ("first_seen", models.DateTimeField(auto_now_add=True)),
                ("last_seen", models.DateTimeField(auto_now=True)),
                ("acknowledged_at", models.DateTimeField(blank=True, null=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("resolution_notes", models.TextField(blank=True)),
                ("acknowledged_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="acknowledged_health_alerts", to=settings.AUTH_USER_MODEL)),
                ("county", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="health_alerts", to="facilities.county")),
                ("facility", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="health_alerts", to="facilities.facility")),
                ("reporting_period", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="health_alerts", to="data_management.reportingperiod")),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="resolved_health_alerts", to=settings.AUTH_USER_MODEL)),
                ("sub_county", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="health_alerts", to="facilities.subcounty")),
            ],
            options={"ordering": ["status", "-severity", "-last_seen"], "indexes": [models.Index(fields=["status", "severity"], name="command_cen_status_e133b6_idx"), models.Index(fields=["facility", "status"], name="command_cen_facilit_1cd39b_idx"), models.Index(fields=["rule_code", "last_seen"], name="command_cen_rule_co_e5dc3a_idx")]},
        ),
        migrations.CreateModel(
            name="Intervention",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=180)),
                ("action", models.TextField()),
                ("status", models.CharField(choices=[("OPEN", "Open"), ("IN_PROGRESS", "In progress"), ("COMPLETED", "Completed"), ("CANCELLED", "Cancelled")], default="OPEN", max_length=16)),
                ("due_date", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("alert", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="interventions", to="command_center.healthalert")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_interventions", to=settings.AUTH_USER_MODEL)),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="owned_interventions", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["status", "due_date", "-created_at"]},
        ),
    ]
