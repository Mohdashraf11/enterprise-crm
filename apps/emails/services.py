from django.db import transaction

from apps.audit.models import AuditLog
from apps.emails.models import OutboundEmail
from apps.emails.tasks import deliver_outbound_email_task


def queue_outbound_email(
    *,
    organization,
    actor,
    to_email: str,
    subject: str,
    body: str,
    lead=None,
) -> OutboundEmail:
    with transaction.atomic():
        email_record = OutboundEmail.objects.create(
            organization=organization,
            lead=lead,
            created_by=actor,
            to_email=to_email,
            subject=subject,
            body=body,
            status=OutboundEmail.Status.QUEUED,
        )
        AuditLog.objects.create(
            organization=organization,
            actor=actor,
            action="email.queued",
            entity_type="outbound_email",
            entity_id=str(email_record.id),
            metadata={"to_email": to_email, "lead_id": str(lead.id) if lead else None},
        )
        transaction.on_commit(
            lambda email_id=str(email_record.id): deliver_outbound_email_task.delay(email_id)
        )

    return email_record