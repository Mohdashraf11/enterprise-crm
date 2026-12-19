from django.db import transaction
from rest_framework.exceptions import ValidationError
from apps.accounts.models import User
from apps.contacts.models import Contact
from apps.deals.models import Deal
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


def _validate_contact(organization: Organization, contact_id) -> Contact | None:
    if not contact_id:
        return None

    contact = Contact.objects.filter(id=contact_id, organization=organization).first()
    if not contact:
        raise ValidationError(
            {"contact_id": "Contact does not exist in this organization."}
        )
    return contact


def _validate_source_lead(organization: Organization, lead_id) -> Lead | None:
    if not lead_id:
        return None

    lead = Lead.objects.filter(id=lead_id, organization=organization).first()
    if not lead:
        raise ValidationError(
            {"source_lead_id": "Lead does not exist in this organization."}
        )
    return lead


@transaction.atomic
def create_deal(
    *,
    organization: Organization,
    created_by: User,
    data: dict,
) -> Deal:
    owner_id = data.pop("owner_id", None)
    contact_id = data.pop("contact_id", None)
    source_lead_id = data.pop("source_lead_id", None)

    owner = _validate_org_member(organization, owner_id, "owner")
    contact = _validate_contact(organization, contact_id)
    source_lead = _validate_source_lead(organization, source_lead_id)

    return Deal.objects.create(
        organization=organization,
        created_by=created_by,
        owner=owner,
        contact=contact,
        source_lead=source_lead,
        **data,
    )


@transaction.atomic
def update_deal(*, deal: Deal, data: dict) -> Deal:
    if "owner_id" in data:
        owner_id = data.pop("owner_id")
        deal.owner = _validate_org_member(deal.organization, owner_id, "owner")

    if "contact_id" in data:
        contact_id = data.pop("contact_id")
        deal.contact = _validate_contact(deal.organization, contact_id)

    if "source_lead_id" in data:
        source_lead_id = data.pop("source_lead_id")
        deal.source_lead = _validate_source_lead(deal.organization, source_lead_id)

    for field, value in data.items():
        setattr(deal, field, value)

    deal.save()
    return deal