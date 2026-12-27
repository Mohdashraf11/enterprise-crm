import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.contacts.models import Contact
from apps.deals.models import Deal
from apps.leads.models import Lead
from apps.organizations.models import Organization


class Activity(models.Model):
    """Logs calls, emails, meetings, tasks, and notes scoped to an Organization."""

    class ActivityType(models.TextChoices):
        CALL = "CALL", "Call"
        EMAIL = "EMAIL", "Email"
        MEETING = "MEETING", "Meeting"
        TASK = "TASK", "Task"
        NOTE = "NOTE", "Note"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="activities",
    )

    activity_type = models.CharField(
        max_length=20,
        choices=ActivityType.choices,
        default=ActivityType.TASK,
    )
    subject = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    due_at = models.DateTimeField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    lead = models.ForeignKey(
        Lead,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    contact = models.ForeignKey(
        Contact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    deal = models.ForeignKey(
        Deal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_activities",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_activities",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "activities"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization", "is_completed", "due_at"],
                name="idx_act_org_done_due",
            ),
            models.Index(
                fields=["organization", "assigned_to"],
                name="idx_act_org_assignee",
            ),
            models.Index(
                fields=["organization", "lead", "created_at"],
                name="idx_act_org_lead_created",
            ),
        ]

    def clean(self) -> None:
        errors: dict[str, str] = {}
        if self.lead_id and self.lead.organization_id != self.organization_id:
            errors["lead"] = "Lead must belong to the same organization."
        if self.contact_id and self.contact.organization_id != self.organization_id:
            errors["contact"] = "Contact must belong to the same organization."
        if self.deal_id and self.deal.organization_id != self.organization_id:
            errors["deal"] = "Deal must belong to the same organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        org_label = getattr(self.organization, "name", None) or str(self.organization_id)
        return f"[{self.activity_type}] {self.subject} ({org_label})"