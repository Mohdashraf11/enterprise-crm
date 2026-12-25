import uuid
from django.conf import settings
from django.db import models
from apps.organizations.models import Organization


class Lead(models.Model):
    """Represents a potential customer belonging to a specific Organization (tenant)."""

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        CONTACTED = "CONTACTED", "Contacted"
        QUALIFIED = "QUALIFIED", "Qualified"
        LOST = "LOST", "Lost"
        CONVERTED = "CONVERTED", "Converted"

    class Source(models.TextChoices):
        WEBSITE = "WEBSITE", "Website"
        REFERRAL = "REFERRAL", "Referral"
        COLD_CALL = "COLD_CALL", "Cold Call"
        SOCIAL_MEDIA = "SOCIAL_MEDIA", "Social Media"
        EMAIL = "EMAIL", "Email"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="leads",
    )

    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    company_name = models.CharField(max_length=255, blank=True, default="")

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.WEBSITE,
    )
    estimated_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True, default="")

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_leads",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_leads",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class ScoreBand(models.TextChoices):
        COLD = "COLD", "Cold"
        WARM = "WARM", "Warm"
        HOT = "HOT", "Hot"

    ai_score = models.PositiveSmallIntegerField(null=True, blank=True)
    score_band = models.CharField(
        max_length=10,
        choices=ScoreBand.choices,
        blank=True,
        default="",
    )
    score_reason = models.TextField(blank=True, default="")
    scored_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "leads"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "status"], name="idx_lead_org_status"),
            models.Index(fields=["organization", "assigned_to"], name="idx_lead_org_assignee"),
        ]

    def __str__(self) -> str:
        full_name = f"{self.first_name} {self.last_name}".strip()
        return f"{full_name} ({self.organization.name})"