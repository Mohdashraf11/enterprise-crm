import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.activities.models import Activity
from apps.deals.models import Deal
from apps.organizations.models import Organization, OrganizationMember


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def activities_setup(db):
    org_a = Organization.objects.create(name="Company A", industry="Logistics")
    org_b = Organization.objects.create(name="Company B", industry="Trading")

    owner_a = User.objects.create_user(
        email="owner_a@activities-test.com",
        password="StrongPassword123!",
        full_name="Owner A",
    )
    rep_a = User.objects.create_user(
        email="rep_a@activities-test.com",
        password="StrongPassword123!",
        full_name="Rep A",
    )
    owner_b = User.objects.create_user(
        email="owner_b@activities-test.com",
        password="StrongPassword123!",
        full_name="Owner B",
    )

    OrganizationMember.objects.create(
        organization=org_a, user=owner_a, role=OrganizationMember.Role.OWNER
    )
    OrganizationMember.objects.create(
        organization=org_a, user=rep_a, role=OrganizationMember.Role.SALES_REP
    )
    OrganizationMember.objects.create(
        organization=org_b, user=owner_b, role=OrganizationMember.Role.OWNER
    )

    deal_b = Deal.objects.create(
        organization=org_b,
        title="Company B Deal",
        created_by=owner_b,
    )
    activity_a = Activity.objects.create(
        organization=org_a,
        activity_type=Activity.ActivityType.CALL,
        subject="Follow-up call",
        created_by=owner_a,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "owner_a": owner_a,
        "rep_a": rep_a,
        "owner_b": owner_b,
        "deal_b": deal_b,
        "activity_a": activity_a,
    }
