import uuid
from django.conf import settings
from django.db import models
from apps.organizations.models import Organization


class AuditLog(models.Model):
    """Immutable audit trail for key actions within an Organization."""

    class Action(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        DELETE = "DELETE", "Delete"
        CONVERT = "CONVERT", "Convert"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    entity_type = models.CharField(max_length=50)
    entity_id = models.UUIDField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization", "entity_type", "entity_id"],
                name="idx_audit_org_entity",
            ),
            models.Index(
                fields=["organization", "created_at"],
                name="idx_audit_org_created",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type} ({self.entity_id})"