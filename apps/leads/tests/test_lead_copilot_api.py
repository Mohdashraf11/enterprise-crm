import uuid

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.leads import ai_services
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember

User = get_user_model()


def _create_tenant_context(suffix: str):
    user = User.objects.create_user(
        email=f"copilot_{suffix}_{uuid.uuid4().hex[:8]}@example.com",
        password="StrongPassword123!",
    )
    org = Organization.objects.create(name=f"Org {suffix} {uuid.uuid4().hex[:6]}")
    OrganizationMember.objects.create(
        organization=org,
        user=user,
        role="OWNER",
    )
    lead = Lead.objects.create(
        organization=org,
        first_name="Tariq",
        last_name="Mansoor",
        company_name="Gulf Grid Co.",
        status="QUALIFIED",
        notes="Requested switchgear quote and lead time.",
    )
    return user, org, lead


@pytest.mark.django_db
def test_copilot_score_uses_llm_when_valid(api_client, monkeypatch):
    user, org, lead = _create_tenant_context("a")
    monkeypatch.setattr(
        ai_services,
        "_call_openai_json",
        lambda **kwargs: {
            "score": 88,
            "band": "HOT",
            "reason": "Confirmed budget and supplier match.",
        },
    )
    api_client.force_authenticate(user=user)
    url = reverse("leads:lead-copilot", kwargs={"lead_id": lead.id})

    res = api_client.post(
        url,
        data={"action": "score"},
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org.id),
    )

    assert res.status_code == 200
    assert res.data["source"] == "llm"
    assert res.data["score"] == 88
    assert res.data["band"] == "HOT"
    assert AuditLog.objects.filter(
        organization=org,
        action="lead.copilot_invoked",
        entity_id=str(lead.id),
    ).exists()


@pytest.mark.django_db
def test_copilot_fallback_on_invalid_json(api_client, monkeypatch):
    user, org, lead = _create_tenant_context("b")
    monkeypatch.setattr(ai_services, "_call_openai_json", lambda **kwargs: None)
    api_client.force_authenticate(user=user)
    url = reverse("leads:lead-copilot", kwargs={"lead_id": lead.id})

    res = api_client.post(
        url,
        data={"action": "summary"},
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org.id),
    )

    assert res.status_code == 200
    assert res.data["source"] == "fallback"
    assert res.data["risk_flags"] == ["missing_llm_or_schema_fallback"]


@pytest.mark.django_db
def test_copilot_cross_tenant_lead_returns_404(api_client):
    user_a, org_a, lead_a = _create_tenant_context("a")
    user_b, org_b, _ = _create_tenant_context("b")
    api_client.force_authenticate(user=user_b)
    url = reverse("leads:lead-copilot", kwargs={"lead_id": lead_a.id})

    res = api_client.post(
        url,
        data={"action": "score"},
        format="json",
        HTTP_X_ORGANIZATION_ID=str(org_b.id),
    )

    assert res.status_code == 404
    assert user_a.id != user_b.id
    assert org_a.id != org_b.id