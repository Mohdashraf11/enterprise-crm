import uuid

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.emails.models import OutboundEmail


@shared_task(bind=True, max_retries=3, default_retry_delay=15)
def deliver_outbound_email_task(self, email_id: str) -> str:
    try:
        email_record = OutboundEmail.objects.get(id=email_id)
    except OutboundEmail.DoesNotExist:
        return "missing"

    if email_record.status == OutboundEmail.Status.SENT:
        return "already_sent"

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")

    try:
        sent_count = send_mail(
            subject=email_record.subject,
            message=email_record.body,
            from_email=from_email,
            recipient_list=[email_record.to_email],
            fail_silently=False,
        )
        if sent_count < 1:
            raise RuntimeError("Mail backend returned 0 sent messages.")

        email_record.status = OutboundEmail.Status.SENT
        email_record.provider_ref = f"local-{uuid.uuid4().hex[:12]}"
        email_record.error_message = ""
        email_record.sent_at = timezone.now()
        email_record.save(
            update_fields=["status", "provider_ref", "error_message", "sent_at"]
        )
        return "sent"
    except Exception as exc:
        email_record.status = OutboundEmail.Status.FAILED
        email_record.error_message = str(exc)
        email_record.save(update_fields=["status", "error_message"])
        raise self.retry(exc=exc)