import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contacts.models import Contact
from apps.deals.models import Deal
from apps.organizations.models import Organization, OrganizationMember


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def deals_setup(db):
    org_a = Organization.objects.create(name="Company A", industry="Logistics")
    org_b = Organization.objects.create(name="Company B", industry="Trading")

    owner_a = User.objects.create_user(
        email="owner_a@deals-test.com",
        password="StrongPassword123!",
        full_name="Owner A",
    )
    rep_a = User.objects.create_user(
        email="rep_a@deals-test.com",
        password="StrongPassword123!",
        full_name="Rep A",
    )
    owner_b = User.objects.create_user(
        email="owner_b@deals-test.com",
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

    contact_b = Contact.objects.create(
        organization=org_b,
        first_name="Omar",
        last_name="Farooq",
        created_by=owner_b,
    )
    deal_a = Deal.objects.create(
        organization=org_a,
        title="Q1 Freight Contract",
        stage=Deal.Stage.PROPOSAL,
        amount="120000.00",
        probability=60,
        created_by=owner_a,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "owner_a": owner_a,
        "rep_a": rep_a,
        "owner_b": owner_b,
        "contact_b": contact_b,
        "deal_a": deal_a,
    }


def _headers(org: Organization) -> dict:
    return {"HTTP_X_ORGANIZATION_ID": str(org.id)}


@pytest.mark.django_db
def test_member_can_list_and_filter_deals_by_stage(api_client, deals_setup):
    api_client.force_authenticate(user=deals_setup["owner_a"])
    url = reverse("deals:deal-list-create")

    response = api_client.get(f"{url}?stage=proposal", **_headers(deals_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 1
    assert response.data[0]["title"] == "Q1 Freight Contract"


@pytest.mark.django_db
def test_cross_tenant_deal_detail_returns_404(api_client, deals_setup):
    api_client.force_authenticate(user=deals_setup["owner_b"])
    url = reverse("deals:deal-detail", kwargs={"deal_id": deals_setup["deal_a"].id})

    response = api_client.get(url, **_headers(deals_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_cannot_link_contact_from_another_org(api_client, deals_setup):
    api_client.force_authenticate(user=deals_setup["owner_a"])
    url = reverse("deals:deal-list-create")

    payload = {
        "title": "Cross-tenant test deal",
        "contact_id": str(deals_setup["contact_b"].id),
    }
    response = api_client.post(url, data=payload, format="json", **_headers(deals_setup["org_a"]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "contact_id" in response.data


@pytest.mark.django_db
def test_cannot_assign_deal_owner_from_another_org(api_client, deals_setup):
    api_client.force_authenticate(user=deals_setup["owner_a"])
    url = reverse("deals:deal-list-create")

    payload = {
        "title": "Invalid owner deal",
        "owner_id": str(deals_setup["owner_b"].id),
    }
    response = api_client.post(url, data=payload, format="json", **_headers(deals_setup["org_a"]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "owner" in response.data


@pytest.mark.django_db
def test_sales_rep_cannot_delete_deal(api_client, deals_setup):
    api_client.force_authenticate(user=deals_setup["rep_a"])
    url = reverse("deals:deal-detail", kwargs={"deal_id": deals_setup["deal_a"].id})

    response = api_client.delete(url, **_headers(deals_setup["org_a"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Deal.objects.filter(id=deals_setup["deal_a"].id).exists()