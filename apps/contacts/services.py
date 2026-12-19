from django.db import transaction
from rest_framework.exceptions import ValidationError
from apps.accounts.models import User
from apps.contacts.models import Contact
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember


def _validate_org_member(organization: Organization, user_id, field_name: str) -> User | None:
    if not user_id:
        return None

    membership = (
        OrganizationMember.objects.select_related("user")
        .filter(
            organization=organization,
            user_id=user_id,
            is_active=True,
        )
        .first()
    )
    if not membership:
        raise ValidationError(
            {field_name: "User is not an active member of this organization."}
        )
    return membership.user


def _validate_source_lead(organization: Organization, lead_id) -> Lead | None:
    if not lead_id:
        return None

    lead = Lead.objects.filter(id=lead_id, organization=organization).first()
    if not lead:
        raise ValidationError(
            {"converted_from_lead_id": "Lead does not exist in this organization."}
        )
    if Contact.objects.filter(converted_from_lead=lead).exists():
        raise ValidationError(
            {"converted_from_lead_id": "This lead has already been converted to a contact."}
        )
    return lead


@transaction.atomic
def create_contact(
    *,
    organization: Organization,
    created_by: User,
    data: dict,
) -> Contact:
    owner_id = data.pop("owner_id", None)
    lead_id = data.pop("converted_from_lead_id", None)

    owner = _validate_org_member(organization, owner_id, "owner")
    source_lead = _validate_source_lead(organization, lead_id)

    contact = Contact.objects.create(
        organization=organization,
        created_by=created_by,
        owner=owner,
        converted_from_lead=source_lead,
        **data,
    )

    if source_lead and source_lead.status != Lead.Status.CONVERTED:
        source_lead.status = Lead.Status.CONVERTED
        source_lead.save(update_fields=["status", "updated_at"])

    return contact


@transaction.atomic
def update_contact(*, contact: Contact, data: dict) -> Contact:
    if "owner_id" in data:
        owner_id = data.pop("owner_id")
        contact.owner = _validate_org_member(contact.organization, owner_id, "owner")

    for field, value in data.items():
        setattr(contact, field, value)

    contact.save()
    return contact