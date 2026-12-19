import pytest
from django.urls import reverse
from rest_framework import status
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


def _headers(org: Organization) -> dict:
    return {"HTTP_X_ORGANIZATION_ID": str(org.id)}


@pytest.mark.django_db
def test_complete_activity_sets_and_clears_completed_at(api_client, activities_setup):
    api_client.force_authenticate(user=activities_setup["owner_a"])
    url = reverse("activities:activity-detail", kwargs={"activity_id": activities_setup["activity_a"].id})

    complete_res = api_client.patch(
        url, data={"is_completed": True}, format="json", **_headers(activities_setup["org_a"])
    )
    assert complete_res.status_code == status.HTTP_200_OK
    assert complete_res.data["is_completed"] is True
    assert complete_res.data["completed_at"] is not None

    reopen_res = api_client.patch(
        url, data={"is_completed": False}, format="json", **_headers(activities_setup["org_a"])
    )
    assert reopen_res.status_code == status.HTTP_200_OK
    assert reopen_res.data["is_completed"] is False
    assert reopen_res.data["completed_at"] is None


@pytest.mark.django_db
def test_cannot_link_deal_from_another_org(api_client, activities_setup):
    api_client.force_authenticate(user=activities_setup["owner_a"])
    url = reverse("activities:activity-list-create")

    payload = {
        "activity_type": "TASK",
        "subject": "Cross-tenant deal task",
        "deal_id": str(activities_setup["deal_b"].id),
    }
    response = api_client.post(url, data=payload, format="json", **_headers(activities_setup["org_a"]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "deal_id" in response.data


@pytest.mark.django_db
def test_cross_tenant_activity_detail_returns_404(api_client, activities_setup):
    api_client.force_authenticate(user=activities_setup["owner_b"])
    url = reverse("activities:activity-detail", kwargs={"activity_id": activities_setup["activity_a"].id})

    response = api_client.get(url, **_headers(activities_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_sales_rep_cannot_delete_activity(api_client, activities_setup):
    api_client.force_authenticate(user=activities_setup["rep_a"])
    url = reverse("activities:activity-detail", kwargs={"activity_id": activities_setup["activity_a"].id})

    response = api_client.delete(url, **_headers(activities_setup["org_a"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Activity.objects.filter(id=activities_setup["activity_a"].id).exists()