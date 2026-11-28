from django.conf import settings
from django.db import models
from django.utils import timezone
import calendar

class ReportingPeriod(models.Model):
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()
    due_date = models.DateField()
    is_open = models.BooleanField(default=True)
    class Meta:
        ordering = ["-year", "-month"]
        constraints = [models.UniqueConstraint(fields=["year", "month"], name="unique_reporting_year_month")]
    def __str__(self): return f"{calendar.month_name[self.month]} {self.year}"
    @classmethod
    def get_or_create_month(cls, year, month):
        last_day = calendar.monthrange(year, month)[1]
        from datetime import date, timedelta
        end = date(year, month, last_day)
        return cls.objects.get_or_create(
            year=year, month=month,
            defaults={"start_date": date(year, month, 1), "end_date": end, "due_date": end + timedelta(days=7)},
        )

class Indicator(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=100, default="General")
    unit = models.CharField(max_length=40, default="count")
    description = models.TextField(blank=True)
    is_required = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    minimum_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    maximum_value = models.DecimalField(max_digits=14, decimal_places=2, default=10000000)
    display_order = models.PositiveSmallIntegerField(default=100)
    class Meta: ordering = ["category", "display_order", "name"]
    def __str__(self): return f"{self.code} – {self.name}"


class ValidationRule(models.Model):
    class RuleType(models.TextChoices):
        RANGE = "RANGE", "Value is within a range"
        NON_NEGATIVE = "NON_NEGATIVE", "Value is non-negative"
        INTEGER = "INTEGER", "Value is a whole number"
        ALLOWED_VALUES = "ALLOWED_VALUES", "Value is from an allowed list"
        COMPARE = "COMPARE", "Compare with another indicator"

    class Severity(models.TextChoices):
        ERROR = "ERROR", "Error (block import)"
        WARNING = "WARNING", "Warning (allow import)"

    class ComparisonOperator(models.TextChoices):
        LTE = "LTE", "Less than or equal to"
        GTE = "GTE", "Greater than or equal to"
        LT = "LT", "Less than"
        GT = "GT", "Greater than"
        EQ = "EQ", "Equal to"

    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name="validation_rules")
    name = models.CharField(max_length=180)
    rule_type = models.CharField(max_length=24, choices=RuleType.choices)
    severity = models.CharField(max_length=12, choices=Severity.choices, default=Severity.ERROR)
    minimum_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    maximum_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    allowed_values = models.CharField(max_length=500, blank=True, help_text="Comma-separated values, for example: 0, 1, 2")
    comparison_indicator = models.ForeignKey(Indicator, null=True, blank=True, on_delete=models.CASCADE, related_name="comparison_rules")
    comparison_operator = models.CharField(max_length=3, choices=ComparisonOperator.choices, blank=True)
    message = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["indicator__code", "display_order", "name"]
        constraints = [models.UniqueConstraint(fields=["indicator", "name"], name="unique_validation_rule_name_per_indicator")]

    def __str__(self):
        return f"{self.indicator.code}: {self.name}"

class FacilitySubmission(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="submissions")
    period = models.ForeignKey(ReportingPeriod, on_delete=models.PROTECT, related_name="submissions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SUBMITTED)
    version = models.PositiveSmallIntegerField(default=1)
    is_current = models.BooleanField(default=True)
    supersedes = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="resubmissions")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="created_submissions")
    submitted_at = models.DateTimeField(default=timezone.now)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_submissions")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    source_filename = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-period__year", "-period__month", "facility__name"]
        constraints = [
            models.UniqueConstraint(fields=["facility", "period", "version"], name="unique_facility_period_version"),
            models.UniqueConstraint(fields=["facility", "period"], condition=models.Q(is_current=True), name="unique_current_facility_period"),
        ]
        indexes = [models.Index(fields=["status", "submitted_at"]), models.Index(fields=["facility", "period", "is_current"])]
    def __str__(self): return f"{self.facility.code} – {self.period} (v{self.version})"

class FacilityDataValue(models.Model):
    submission = models.ForeignKey(FacilitySubmission, on_delete=models.CASCADE, related_name="values")
    indicator = models.ForeignKey(Indicator, on_delete=models.PROTECT, related_name="values")
    value = models.DecimalField(max_digits=14, decimal_places=2)
    notes = models.CharField(max_length=500, blank=True)
    class Meta:
        ordering = ["indicator__display_order", "indicator__name"]
        constraints = [models.UniqueConstraint(fields=["submission", "indicator"], name="unique_indicator_per_submission")]
    def __str__(self): return f"{self.submission} / {self.indicator.code}: {self.value}"
