from django.db import models

class County(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=10, unique=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        verbose_name_plural = "counties"
    def __str__(self): return self.name

class SubCounty(models.Model):
    county = models.ForeignKey(County, on_delete=models.PROTECT, related_name="sub_counties")
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=15, unique=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["county", "name"], name="unique_subcounty_name_per_county")]
    def __str__(self): return f"{self.name} ({self.county.name})"

class Facility(models.Model):
    class Level(models.TextChoices):
        LEVEL_2 = "2", "Level 2 – Dispensary"
        LEVEL_3 = "3", "Level 3 – Health centre"
        LEVEL_4 = "4", "Level 4 – Primary hospital"
        LEVEL_5 = "5", "Level 5 – Secondary hospital"
        LEVEL_6 = "6", "Level 6 – Tertiary hospital"
    class Ownership(models.TextChoices):
        PUBLIC = "PUBLIC", "Public"
        FAITH_BASED = "FAITH_BASED", "Faith-based"
        PRIVATE = "PRIVATE", "Private"
        NGO = "NGO", "NGO"

    name = models.CharField(max_length=180)
    code = models.CharField(max_length=30, unique=True)
    sub_county = models.ForeignKey(SubCounty, on_delete=models.PROTECT, related_name="facilities")
    level = models.CharField(max_length=1, choices=Level.choices, default=Level.LEVEL_3)
    ownership = models.CharField(max_length=20, choices=Ownership.choices, default=Ownership.PUBLIC)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["code"]), models.Index(fields=["sub_county", "is_active"])]
    @property
    def county(self): return self.sub_county.county
    def __str__(self): return f"{self.name} ({self.code})"
