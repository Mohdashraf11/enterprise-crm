import logging
from celery import shared_task  # type: ignore[import-not-found]
from django.utils import timezone

from apps.activities.models import Activity

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_activity_reminder(self, activity_id: str) -> dict:
    """Logs/dispatches a follow-up reminder for an incomplete Activity."""
    activity = (
        Activity.objects.select_related("organization", "assigned_to", "created_by")
        .filter(id=activity_id)
        .first()
    )
    if not activity:
        return {"status": "skipped", "reason": "activity_not_found", "activity_id": activity_id}

    if activity.is_completed:
        return {"status": "skipped", "reason": "already_completed", "activity_id": activity_id}

    recipient = (
        activity.assigned_to.email
        if activity.assigned_to
        else (activity.created_by.email if activity.created_by else None)
    )
    logger.info(
        "Reminder queued | org=%s activity=%s recipient=%s checked_at=%s",
        activity.organization_id,
        activity.id,
        recipient,
        timezone.now().isoformat(),
    )
    return {
        "status": "sent",
        "activity_id": str(activity.id),
        "organization_id": str(activity.organization_id),
        "recipient": recipient,
    }