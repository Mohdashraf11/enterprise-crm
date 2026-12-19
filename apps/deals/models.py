import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from apps.contacts.models import Contact
from apps.leads.models import Lead
from apps.organizations.models import Organization


class Deal(models.Model):
    """Sales opportunity / pipeline record scoped to a single Organization."""

    class Stage(models.TextChoices):
        QUALIFICATION = "QUALIFICATION", "Qualification"
        PROPOSAL = "PROPOSAL", "Proposal"
        NEGOTIATION = "NEGOTIATION", "Negotiation"
        CLOSED_WON = "CLOSED_WON", "Closed Won"
        CLOSED_LOST = "CLOSED_LOST", "Closed Lost"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="deals",
    )

    title = models.CharField(max_length=255)
    stage = models.CharField(
        max_length=20,
        choices=Stage.choices,
        default=Stage.QUALIFICATION,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    probability = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    expected_close_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    contact = models.ForeignKey(
        Contact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deals",
    )
    source_lead = models.ForeignKey(
        Lead,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deals",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_deals",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_deals",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "deals"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "stage"], name="idx_deal_org_stage"),
            models.Index(fields=["organization", "owner"], name="idx_deal_org_owner"),
        ]

    def __str__(self) -> str:
        return f"{self.title} [{self.stage}] ({self.organization.name})"