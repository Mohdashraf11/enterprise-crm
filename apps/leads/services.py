from django.db import transaction
from rest_framework.exceptions import ValidationError
from apps.accounts.models import User
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember


def _validate_assignee(organization: Organization, assigned_to_id) -> User | None:
    """Ensures the assigned user is an active member of the same organization."""
    if not assigned_to_id:
        return None

    membership = (
        OrganizationMember.objects.select_related("user")
        .filter(
            organization=organization,
            user_id=assigned_to_id,
            is_active=True,
        )
        .first()
    )
    if not membership:
        raise ValidationError(
            {"assigned_to": "Assigned user is not an active member of this organization."}
        )
    return membership.user


@transaction.atomic
def create_lead(
    *,
    organization: Organization,
    created_by: User,
    data: dict,
) -> Lead:
    """Creates a tenant-isolated Lead and validates cross-tenant assignee rules."""
    assigned_to_id = data.pop("assigned_to_id", None)
    assigned_to = _validate_assignee(organization, assigned_to_id)

    return Lead.objects.create(
        organization=organization,
        created_by=created_by,
        assigned_to=assigned_to,
        **data,
    )


@transaction.atomic
def update_lead(
    *,
    lead: Lead,
    data: dict,
) -> Lead:
    """Updates an existing Lead while enforcing tenant-safe assignee validation."""
    if "assigned_to_id" in data:
        assigned_to_id = data.pop("assigned_to_id")
        lead.assigned_to = _validate_assignee(lead.organization, assigned_to_id)

    for field, value in data.items():
        setattr(lead, field, value)

    lead.save()
    return lead