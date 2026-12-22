from uuid import UUID
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.organizations.models import Organization


def log_audit_event(
    *,
    organization: Organization,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: UUID,
    metadata: dict | None = None,
) -> AuditLog:
    """Records an immutable audit trail entry for the given organization."""
    return AuditLog.objects.create(
        organization=organization,
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata=metadata or {},
    )