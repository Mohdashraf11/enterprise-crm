from decimal import Decimal
import pytest
from django.urls import reverse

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