import uuid
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.emails.models import OutboundEmail
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember

User = get_user_model()


def _create_user(email_prefix: str):
    return User.objects.create_user(
        email=f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com",
        password="StrongPassword123!",
    )


@pytest.mark.django_db
def test_queue_email_creates_record_audit_log_and_dispatches_on_commit(
    api_client, django_capture_on_commit_callbacks
):
    user = _create_user("owner")
    org = Organization.objects.create(name=f"Org A {uuid.uuid4().hex[:6]}")
    OrganizationMember.objects.create(organization=org, user=user, role="OWNER")
    lead = Lead.objects.create(organization=org, first_name="Acme Lead", email="lead@acme.test")

    api_client.force_authenticate(user=user)
    url = reverse("emails:outbound-email-list-create")

    with patch("apps.emails.services.deliver_outbound_email_task.delay") as mock_delay:
        with django_capture_on_commit_callbacks(execute=True):
            res = api_client.post(
                url,
                data={
                    "to_email": "buyer@acme.test",
                    "subject": "Follow up",
                    "body": "Checking in on your quote.",
                    "lead_id": str(lead.id),
                },
                format="json",
                HTTP_X_ORGANIZATION_ID=str(org.id),
            )

    assert res.status_code == 202
    assert res.data["status"] == OutboundEmail.Status.QUEUED
    assert OutboundEmail.objects.filter(organization=org, lead=lead).count() == 1
    assert AuditLog.objects.filter(
        organization=org, action="email.queued", entity_type="outbound_email"
    ).exists()
    mock_delay.assert_called_once()


@pytest.mark.django_db
def test_cross_tenant_lead_id_returns_404_and_does_not_queue(api_client):
    user = _create_user("member")
    org_a = Organization.objects.create(name=f"Org A {uuid.uuid4().hex[:6]}")
    org_b = Organization.objects.create(name=f"Org B {uuid.uuid4().hex[:6]}")
    OrganizationMember.objects.create(organization=org_a, user=user, role="MEMBER")
    foreign_lead = Lead.objects.create(organization=org_b, first_name="Foreign Lead")

    api_client.force_authenticate(user=user)
    url = reverse("emails:outbound-email-list-create")

    res = api_client.post(
        url,
        data={
            "to_email": "buyer@other.test",
            "subject": "Leak test",
            "body": "Should not queue.",
            "lead_id": str(foreign_lead.id),
        },
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org_a.id),
    )

    assert res.status_code == 404
    assert OutboundEmail.objects.count() == 0


@pytest.mark.django_db
def test_list_emails_is_scoped_to_active_organization(api_client):
    user = _create_user("viewer")
    org_a = Organization.objects.create(name=f"Org A {uuid.uuid4().hex[:6]}")
    org_b = Organization.objects.create(name=f"Org B {uuid.uuid4().hex[:6]}")
    OrganizationMember.objects.create(organization=org_a, user=user, role="MEMBER")

    OutboundEmail.objects.create(
        organization=org_a, to_email="a@test.com", subject="A", body="Body A"
    )
    OutboundEmail.objects.create(
        organization=org_b, to_email="b@test.com", subject="B", body="Body B"
    )

    api_client.force_authenticate(user=user)
    url = reverse("emails:outbound-email-list-create")
    res = api_client.get(url, HTTP_X_ORGANIZATION_ID=str(org_a.id))

    assert res.status_code == 200
    assert len(res.data) == 1
    assert res.data[0]["to_email"] == "a@test.com"