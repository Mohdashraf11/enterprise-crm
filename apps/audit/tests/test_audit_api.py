import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.organizations.models import Organization, OrganizationMember


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def audit_setup(db):
    org_a = Organization.objects.create(name="Org A", industry="Logistics")
    org_b = Organization.objects.create(name="Org B", industry="Trading")

    owner_a = User.objects.create_user(
        email="owner_a@audit-test.com", password="StrongPassword123!", full_name="Owner A"
    )
    rep_a = User.objects.create_user(
        email="rep_a@audit-test.com", password="StrongPassword123!", full_name="Rep A"
    )
    owner_b = User.objects.create_user(
        email="owner_b@audit-test.com", password="StrongPassword123!", full_name="Owner B"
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

    log_a = log_audit_event(
        organization=org_a,
        actor=owner_a,
        action=AuditLog.Action.CREATE,
        entity_type="Lead",
        entity_id=org_a.id,
        metadata={"note": "seed"},
    )
    log_b = log_audit_event(
        organization=org_b,
        actor=owner_b,
        action=AuditLog.Action.CREATE,
        entity_type="Deal",
        entity_id=org_b.id,
    )

    return {"org_a": org_a, "org_b": org_b, "owner_a": owner_a, "rep_a": rep_a, "log_a": log_a, "log_b": log_b}


def _headers(org: Organization) -> dict:
    return {"HTTP_X_ORGANIZATION_ID": str(org.id)}


@pytest.mark.django_db
def test_sales_rep_cannot_read_audit_logs(api_client, audit_setup):
    api_client.force_authenticate(user=audit_setup["rep_a"])
    url = reverse("audit:audit-log-list")

    response = api_client.get(url, **_headers(audit_setup["org_a"]))
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_owner_sees_only_own_org_audit_logs(api_client, audit_setup):
    api_client.force_authenticate(user=audit_setup["owner_a"])
    url = reverse("audit:audit-log-list")

    response = api_client.get(url, **_headers(audit_setup["org_a"]))
    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 1
    assert response.data[0]["id"] == str(audit_setup["log_a"].id)