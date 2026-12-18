from django.db import transaction
from apps.accounts.models import User
from apps.organizations.models import Organization, OrganizationMember


@transaction.atomic
def register_user_with_organization(
    *,
    email: str,
    password: str,
    full_name: str,
    organization_name: str,
    industry: str = "",
) -> tuple[User, Organization, OrganizationMember]:
    """
    Atomically creates a new User, their initial Organization (tenant),
    and links them as the OWNER of that Organization.
    """
    user = User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name,
    )

    organization = Organization.objects.create(
        name=organization_name,
        industry=industry,
    )

    membership = OrganizationMember.objects.create(
        organization=organization,
        user=user,
        role=OrganizationMember.Role.OWNER,
    )

    return user, organization, membership