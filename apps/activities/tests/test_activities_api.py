import pytest
from django.urls import reverse
from rest_framework import status

from apps.audit.models import AuditLog

from apps.activities.models import Activity
from apps.organizations.models import Organization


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


@pytest.mark.django_db
def test_delete_activity_creates_audit_log(api_client, activities_setup):
    api_client.force_authenticate(user=activities_setup["owner_a"])
    activity = activities_setup["activity_a"]
    url = reverse("activities:activity-detail", kwargs={"activity_id": activity.id})

    res = api_client.delete(url, **_headers(activities_setup["org_a"]))

    assert res.status_code == 204
    assert AuditLog.objects.filter(
        organization=activities_setup["org_a"],
        action="activity.deleted",
        entity_id=activity.id,
    ).exists()    
