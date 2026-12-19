import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contacts.models import Contact
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def contacts_setup(db):
    org_a = Organization.objects.create(name="Company A", industry="Logistics")
    org_b = Organization.objects.create(name="Company B", industry="Trading")

    owner_a = User.objects.create_user(
        email="owner_a@contacts-test.com",
        password="StrongPassword123!",
        full_name="Owner A",
    )
    rep_a = User.objects.create_user(
        email="rep_a@contacts-test.com",
        password="StrongPassword123!",
        full_name="Rep A",
    )
    owner_b = User.objects.create_user(
        email="owner_b@contacts-test.com",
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

    lead_a = Lead.objects.create(
        organization=org_a,
        first_name="Tariq",
        last_name="Al Mansoori",
        company_name="Desert Freight LLC",
        created_by=owner_a,
    )
    lead_b = Lead.objects.create(
        organization=org_b,
        first_name="Sara",
        last_name="Khan",
        company_name="Trading Co",
        created_by=owner_b,
    )
    contact_a = Contact.objects.create(
        organization=org_a,
        first_name="Amina",
        last_name="Youssef",
        email="amina@desertfreight.ae",
        created_by=owner_a,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "owner_a": owner_a,
        "rep_a": rep_a,
        "owner_b": owner_b,
        "lead_a": lead_a,
        "lead_b": lead_b,
        "contact_a": contact_a,
    }


def _headers(org: Organization) -> dict:
    return {"HTTP_X_ORGANIZATION_ID": str(org.id)}


@pytest.mark.django_db
def test_convert_lead_to_contact_updates_lead_status(api_client, contacts_setup):
    api_client.force_authenticate(user=contacts_setup["owner_a"])
    url = reverse("contacts:contact-list-create")

    payload = {
        "first_name": "Tariq",
        "last_name": "Al Mansoori",
        "email": "tariq@desertfreight.ae",
        "converted_from_lead_id": str(contacts_setup["lead_a"].id),
    }
    response = api_client.post(url, data=payload, format="json", **_headers(contacts_setup["org_a"]))

    assert response.status_code == status.HTTP_201_CREATED
    assert str(response.data["converted_from_lead"]) == str(contacts_setup["lead_a"].id)

    contacts_setup["lead_a"].refresh_from_db()
    assert contacts_setup["lead_a"].status == Lead.Status.CONVERTED


@pytest.mark.django_db
def test_cannot_double_convert_same_lead(api_client, contacts_setup):
    api_client.force_authenticate(user=contacts_setup["owner_a"])
    url = reverse("contacts:contact-list-create")
    payload = {
        "first_name": "Tariq",
        "converted_from_lead_id": str(contacts_setup["lead_a"].id),
    }

    first = api_client.post(url, data=payload, format="json", **_headers(contacts_setup["org_a"]))
    second = api_client.post(url, data=payload, format="json", **_headers(contacts_setup["org_a"]))

    assert first.status_code == status.HTTP_201_CREATED
    assert second.status_code == status.HTTP_400_BAD_REQUEST
    assert "converted_from_lead_id" in second.data


@pytest.mark.django_db
def test_cannot_convert_lead_from_another_org(api_client, contacts_setup):
    api_client.force_authenticate(user=contacts_setup["owner_a"])
    url = reverse("contacts:contact-list-create")
    payload = {
        "first_name": "Sara",
        "converted_from_lead_id": str(contacts_setup["lead_b"].id),
    }

    response = api_client.post(url, data=payload, format="json", **_headers(contacts_setup["org_a"]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "converted_from_lead_id" in response.data


@pytest.mark.django_db
def test_cross_tenant_contact_detail_returns_404(api_client, contacts_setup):
    api_client.force_authenticate(user=contacts_setup["owner_b"])
    url = reverse("contacts:contact-detail", kwargs={"contact_id": contacts_setup["contact_a"].id})

    response = api_client.get(url, **_headers(contacts_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_sales_rep_cannot_delete_contact(api_client, contacts_setup):
    api_client.force_authenticate(user=contacts_setup["rep_a"])
    url = reverse("contacts:contact-detail", kwargs={"contact_id": contacts_setup["contact_a"].id})

    response = api_client.delete(url, **_headers(contacts_setup["org_a"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Contact.objects.filter(id=contacts_setup["contact_a"].id).exists()