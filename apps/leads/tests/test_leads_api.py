import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember

from decimal import Decimal

from apps.audit.models import AuditLog
from apps.leads.services import score_lead


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def tenant_setup(db):
    """Creates two isolated organizations (A and B) with users and roles."""
    org_a = Organization.objects.create(name="Company A", industry="Logistics")
    org_b = Organization.objects.create(name="Company B", industry="Trading")

    owner_a = User.objects.create_user(
        email="owner_a@companya.com",
        password="StrongPassword123!",
        full_name="Owner A",
    )
    rep_a = User.objects.create_user(
        email="rep_a@companya.com",
        password="StrongPassword123!",
        full_name="Sales Rep A",
    )
    owner_b = User.objects.create_user(
        email="owner_b@companyb.com",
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
        estimated_value="45000.00",
        created_by=owner_a,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "owner_a": owner_a,
        "rep_a": rep_a,
        "owner_b": owner_b,
        "lead_a": lead_a,
    }


def _headers(org: Organization) -> dict:
    return {"HTTP_X_ORGANIZATION_ID": str(org.id)}


@pytest.mark.django_db
def test_member_can_list_own_organization_leads(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-list-create")

    response = api_client.get(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 1
    assert response.data[0]["first_name"] == "Tariq"


@pytest.mark.django_db
def test_cross_tenant_header_access_is_forbidden(api_client, tenant_setup):
    """Owner B tries to pass Company A's X-Organization-ID header."""
    api_client.force_authenticate(user=tenant_setup["owner_b"])
    url = reverse("leads:lead-list-create")

    response = api_client.get(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_cross_tenant_lead_detail_returns_404(api_client, tenant_setup):
    """Owner B uses their own valid org header but guesses Company A's lead ID."""
    api_client.force_authenticate(user=tenant_setup["owner_b"])
    url = reverse("leads:lead-detail", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.get(url, **_headers(tenant_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_sales_rep_cannot_delete_lead(api_client, tenant_setup):
    """SALES_REP is below MANAGER role, so DELETE must be denied."""
    api_client.force_authenticate(user=tenant_setup["rep_a"])
    url = reverse("leads:lead-detail", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.delete(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert Lead.objects.filter(id=tenant_setup["lead_a"].id).exists()


@pytest.mark.django_db
def test_owner_can_delete_lead(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-detail", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.delete(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not Lead.objects.filter(id=tenant_setup["lead_a"].id).exists()


@pytest.mark.django_db
def test_cannot_assign_lead_to_user_from_another_org(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-list-create")

    payload = {
        "first_name": "Nadia",
        "assigned_to_id": str(tenant_setup["owner_b"].id),
    }
    response = api_client.post(url, data=payload, format="json", **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "assigned_to" in response.data

@pytest.mark.django_db
def test_score_lead_updates_fields_and_creates_audit_log(tenant_setup):
    org = tenant_setup["org_a"]
    actor = tenant_setup["owner_a"]

    lead = Lead.objects.create(
        organization=org,
        first_name="Tariq",
        last_name="Al Mansoor",
        email="tariq@example.ae",
        company_name="Gulf Supply",
        status=Lead.Status.QUALIFIED,
        source=Lead.Source.REFERRAL,
        estimated_value=Decimal("60000.00"),
        created_by=actor,
    )

    scored = score_lead(lead=lead, actor=actor)

    assert scored.ai_score is not None
    assert 0 <= scored.ai_score <= 100
    assert scored.score_band == Lead.ScoreBand.HOT
    assert scored.scored_at is not None
    assert AuditLog.objects.filter(
        organization=org,
        action="lead.scored",
        entity_id=lead.id,
    ).exists()

@pytest.mark.django_db
def test_score_lead_endpoint_updates_lead_and_returns_200(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-score", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["ai_score"] is not None
    assert 0 <= response.data["ai_score"] <= 100
    assert response.data["score_band"] in {"COLD", "WARM", "HOT"}
    assert response.data["scored_at"] is not None

    tenant_setup["lead_a"].refresh_from_db()
    assert tenant_setup["lead_a"].ai_score == response.data["ai_score"]


@pytest.mark.django_db
def test_cross_tenant_score_lead_returns_404(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_b"])
    url = reverse("leads:lead-score", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND

@pytest.mark.django_db
def test_score_lead_uses_llm_when_valid(monkeypatch, tenant_setup):
    from apps.leads import services

    monkeypatch.setattr(
        services,
        "_try_llm_score",
        lambda lead: (88, Lead.ScoreBand.HOT, "Strong enterprise fit"),
    )

    scored = score_lead(lead=tenant_setup["lead_a"], actor=tenant_setup["owner_a"])

    assert scored.ai_score == 88
    assert scored.score_band == Lead.ScoreBand.HOT
    assert scored.score_reason == "Strong enterprise fit"
    log = AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.scored",
        entity_id=tenant_setup["lead_a"].id,
    ).latest("created_at")
    assert log.metadata["scoring_mode"] == "llm"


@pytest.mark.django_db
def test_score_lead_falls_back_to_heuristic_on_invalid_llm(monkeypatch, tenant_setup):
    from apps.leads import services

    monkeypatch.setattr(services, "_try_llm_score", lambda lead: None)

    scored = score_lead(lead=tenant_setup["lead_a"], actor=tenant_setup["owner_a"])

    assert scored.ai_score is not None
    assert 0 <= scored.ai_score <= 100
    log = AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.scored",
        entity_id=tenant_setup["lead_a"].id,
    ).latest("created_at")
    assert log.metadata["scoring_mode"] == "heuristic"

@pytest.mark.django_db
def test_lead_summary_endpoint_returns_heuristic_and_audit_log(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-summary", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["lead_id"] == str(tenant_setup["lead_a"].id)
    assert response.data["summary_mode"] == "heuristic"
    assert response.data["summary"]
    assert isinstance(response.data["key_points"], list)
    assert response.data["recommended_next_action"]

    log = AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.summary_generated",
        entity_id=tenant_setup["lead_a"].id,
    ).latest("created_at")
    assert log.metadata["summary_mode"] == "heuristic"


@pytest.mark.django_db
def test_cross_tenant_lead_summary_returns_404(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_b"])
    url = reverse("leads:lead-summary", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_lead_summary_uses_llm_when_valid(monkeypatch, api_client, tenant_setup):
    from apps.leads import services

    monkeypatch.setattr(
        services,
        "_try_llm_summary",
        lambda lead: {
            "summary": "High-intent enterprise lead.",
            "key_points": ["Qualified stage", "Strong budget"],
            "recommended_next_action": "Schedule technical discovery call.",
        },
    )

    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-summary", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["summary_mode"] == "llm"
    assert response.data["summary"] == "High-intent enterprise lead."

@pytest.mark.django_db
def test_lead_follow_up_endpoint_returns_heuristic_and_audit_log(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-follow-up", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["lead_id"] == str(tenant_setup["lead_a"].id)
    assert response.data["suggestion_mode"] == "heuristic"
    assert response.data["channel"] in {"EMAIL", "CALL", "LINKEDIN"}
    assert response.data["suggested_timing"]
    assert response.data["subject"]
    assert response.data["draft_message"]
    assert response.data["rationale"]

    log = AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.follow_up_suggested",
        entity_id=tenant_setup["lead_a"].id,
    ).latest("created_at")
    assert log.metadata["suggestion_mode"] == "heuristic"


@pytest.mark.django_db
def test_cross_tenant_lead_follow_up_returns_404(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_b"])
    url = reverse("leads:lead-follow-up", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_b"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_lead_follow_up_uses_llm_when_valid(monkeypatch, api_client, tenant_setup):
    from apps.leads import services

    monkeypatch.setattr(
        services,
        "_try_llm_follow_up",
        lambda lead: {
            "channel": "EMAIL",
            "suggested_timing": "within 24 hours",
            "subject": "Enterprise rollout next steps",
            "draft_message": "Hi team, sharing a quick proposal.",
            "rationale": "High score and qualified status.",
        },
    )

    api_client.force_authenticate(user=tenant_setup["owner_a"])
    url = reverse("leads:lead-follow-up", kwargs={"lead_id": tenant_setup["lead_a"].id})

    response = api_client.post(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["suggestion_mode"] == "llm"
    assert response.data["subject"] == "Enterprise rollout next steps"

@pytest.mark.django_db
def test_lead_patch_creates_audit_log_with_changed_fields(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    lead = tenant_setup["lead_a"]
    url = reverse("leads:lead-detail", kwargs={"lead_id": lead.id})

    response = api_client.patch(
        url,
        data={"status": "QUALIFIED", "notes": "Updated budget"},
        format="json",
        **_headers(tenant_setup["org_a"]),
    )

    assert response.status_code == status.HTTP_200_OK
    log = AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.updated",
        entity_id=lead.id,
    ).latest("created_at")
    assert set(log.metadata["fields"]) == {"status", "notes"}


@pytest.mark.django_db
def test_lead_delete_creates_audit_log(api_client, tenant_setup):
    api_client.force_authenticate(user=tenant_setup["owner_a"])
    lead = tenant_setup["lead_a"]
    lead_id = lead.id
    url = reverse("leads:lead-detail", kwargs={"lead_id": lead_id})

    response = api_client.delete(url, **_headers(tenant_setup["org_a"]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert AuditLog.objects.filter(
        organization=tenant_setup["org_a"],
        action="lead.deleted",
        entity_id=lead_id,
    ).exists()