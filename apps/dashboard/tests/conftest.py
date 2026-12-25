import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.organizations.models import Organization, OrganizationMember


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def dashboard_setup(db):
    org_a = Organization.objects.create(name="Company A", slug="company-a")
    org_b = Organization.objects.create(name="Company B", slug="company-b")

    owner_a = User.objects.create_user(
        email="owner-a@example.com",
        password="strong-password-123",
    )
    OrganizationMember.objects.create(
        organization=org_a,
        user=owner_a,
        role="OWNER",
        is_active=True,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "owner_a": owner_a,
    }