import uuid
import pytest

from apps.activities.models import Activity
from apps.activities.tasks import send_activity_reminder


@pytest.mark.django_db
def test_send_activity_reminder_skips_missing_activity():
    missing_id = str(uuid.uuid4())
    result = send_activity_reminder.apply(args=[missing_id]).result

    assert result["status"] == "skipped"
    assert result["reason"] == "activity_not_found"


@pytest.mark.django_db
def test_send_activity_reminder_skips_completed_activity(activities_setup):
    org_a = activities_setup["org_a"]
    rep_a = activities_setup["rep_a"]
    owner_a = activities_setup["owner_a"]

    activity = Activity.objects.create(
        organization=org_a,
        created_by=owner_a,
        assigned_to=rep_a,
        activity_type="TASK",
        subject="Follow up on quote",
        is_completed=True,
    )

    result = send_activity_reminder.apply(args=[str(activity.id)]).result

    assert result["status"] == "skipped"
    assert result["reason"] == "already_completed"


@pytest.mark.django_db
def test_send_activity_reminder_sends_for_open_activity(activities_setup):
    org_a = activities_setup["org_a"]
    rep_a = activities_setup["rep_a"]
    owner_a = activities_setup["owner_a"]

    activity = Activity.objects.create(
        organization=org_a,
        created_by=owner_a,
        assigned_to=rep_a,
        activity_type="CALL",
        subject="Confirm shipment specs",
        is_completed=False,
    )

    result = send_activity_reminder.apply(args=[str(activity.id)]).result

    assert result["status"] == "sent"
    assert result["activity_id"] == str(activity.id)
    assert result["organization_id"] == str(org_a.id)
    assert result["recipient"] == rep_a.email