from decimal import Decimal
import pytest
from django.urls import reverse

from datetime import timedelta
from django.utils import timezone

from apps.activities.models import Activity
from apps.deals.models import Deal



@pytest.mark.django_db
def test_dashboard_summary_is_tenant_isolated(api_client, dashboard_setup):
    org_a = dashboard_setup["org_a"]
    org_b = dashboard_setup["org_b"]
    owner_a = dashboard_setup["owner_a"]

    Deal.objects.create(
        organization=org_a,
        title="Org A Deal",
        amount=Decimal("5000.00"),
    )
    Deal.objects.create(
        organization=org_b,
        title="Org B Deal",
        amount=Decimal("90000.00"),
    )

    api_client.force_authenticate(user=owner_a)
    url = reverse("dashboard:summary")
    res = api_client.get(url, HTTP_X_ORGANIZATION_ID=str(org_a.id))

    assert res.status_code == 200
    assert res.data["deals"]["total_count"] == 1
    assert Decimal(str(res.data["deals"]["total_amount"])) == Decimal("5000.00")

@pytest.mark.django_db
def test_dashboard_summary_includes_activity_and_stage_breakdown(api_client, dashboard_setup):
    org_a = dashboard_setup["org_a"]
    owner_a = dashboard_setup["owner_a"]
    now = timezone.now()

    Activity.objects.create(
        organization=org_a,
        created_by=owner_a,
        activity_type="CALL",
        subject="Overdue call",
        due_at=now - timedelta(days=2),
        is_completed=False,
    )
    Activity.objects.create(
        organization=org_a,
        created_by=owner_a,
        activity_type="EMAIL",
        subject="Done email",
        is_completed=True,
    )
    Deal.objects.create(
        organization=org_a,
        title="Qualified Deal",
        amount=Decimal("2500.00"),
    )

    api_client.force_authenticate(user=owner_a)
    url = reverse("dashboard:summary")
    res = api_client.get(url, HTTP_X_ORGANIZATION_ID=str(org_a.id))

    assert res.status_code == 200
    assert res.data["activities"]["total"] == 2
    assert res.data["activities"]["open"] == 1
    assert res.data["activities"]["completed"] == 1
    assert res.data["activities"]["overdue"] == 1
    assert len(res.data["deals"]["by_stage"]) >= 1