from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.activities.models import Activity
from apps.contacts.models import Contact
from apps.deals.models import Deal
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember

from apps.activities.models import Activity
from apps.activities.tasks import send_activity_reminder
from apps.audit.services import log_audit_event


def _validate_org_member(organization: Organization, user_id, field_name: str) -> User | None:
    if not user_id:
        return None
    membership = (
        OrganizationMember.objects.select_related("user")
        .filter(organization=organization, user_id=user_id, is_active=True)
        .first()
    )
    if not membership:
        raise ValidationError(
            {field_name: "User is not an active member of this organization."}
        )
    return membership.user


def _validate_related_object(model, organization: Organization, obj_id, field_name: str):
    if not obj_id:
        return None
    obj = model.objects.filter(id=obj_id, organization=organization).first()
    if not obj:
        raise ValidationError(
            {field_name: f"{model.__name__} does not exist in this organization."}
        )
    return obj


@transaction.atomic
def create_activity(
    *,
    organization: Organization,
    created_by: User,
    data: dict,
) -> Activity:
    assigned_to = _validate_org_member(
        organization, data.pop("assigned_to_id", None), "assigned_to_id"
    )
    lead = _validate_related_object(Lead, organization, data.pop("lead_id", None), "lead_id")
    contact = _validate_related_object(
        Contact, organization, data.pop("contact_id", None), "contact_id"
    )
    deal = _validate_related_object(Deal, organization, data.pop("deal_id", None), "deal_id")

    is_completed = data.get("is_completed", False)
    completed_at = timezone.now() if is_completed else None

    activity =  Activity.objects.create(
        organization=organization,
        created_by=created_by,
        assigned_to=assigned_to,
        lead=lead,
        contact=contact,
        deal=deal,
        completed_at=completed_at,
        **data,
    )
    _schedule_activity_reminder(activity)
    return activity

def _schedule_activity_reminder(activity: Activity) -> None:
    if activity.is_completed:
        return
    activity_id = str(activity.id)
    transaction.on_commit(lambda: send_activity_reminder.delay(activity_id))

@transaction.atomic
def update_activity(*, activity: Activity, data: dict) -> Activity:
    org = activity.organization

    if "assigned_to_id" in data:
        activity.assigned_to = _validate_org_member(
            org, data.pop("assigned_to_id"), "assigned_to_id"
        )
    if "lead_id" in data:
        activity.lead = _validate_related_object(
            Lead, org, data.pop("lead_id"), "lead_id"
        )
    if "contact_id" in data:
        activity.contact = _validate_related_object(
            Contact, org, data.pop("contact_id"), "contact_id"
        )
    if "deal_id" in data:
        activity.deal = _validate_related_object(
            Deal, org, data.pop("deal_id"), "deal_id"
        )

    if "is_completed" in data:
        new_status = data["is_completed"]
        if new_status and not activity.is_completed:
            activity.completed_at = timezone.now()
        elif not new_status and activity.is_completed:
            activity.completed_at = None

    for field, value in data.items():
        setattr(activity, field, value)

    before = {
        "assigned_to_id": activity.assigned_to_id,
        "is_completed": activity.is_completed,
        "due_at": activity.due_at.isoformat() if activity.due_at else None,
        "subject": activity.subject,
    }    

    activity.save()

    after = {
        "assigned_to_id": activity.assigned_to_id,
        "is_completed": activity.is_completed,
        "due_at": activity.due_at.isoformat() if activity.due_at else None,
        "subject": activity.subject,
    }
    changes = {
        field: {"from": before[field], "to": after[field]}
        for field in before
        if before[field] != after[field]
    }
    if changes:
        log_audit_event(
            organization=org,
            actor=getattr(activity, "updated_by", None) or activity.created_by,
            action="activity.updated",
            entity_type="activity",
            entity_id=activity.id,
            metadata={"changes": changes},
        )

    return activity