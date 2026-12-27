import json
import os
from urllib import request as urllib_request
from urllib.error import URLError

from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.audit.services import log_audit_event
from apps.leads.models import Lead
from apps.organizations.models import Organization, OrganizationMember


def _validate_assignee(organization: Organization, assigned_to_id) -> User | None:
    """Ensures the assigned user is an active member of the same organization."""
    if not assigned_to_id:
        return None

    membership = (
        OrganizationMember.objects.select_related("user")
        .filter(
            organization=organization,
            user_id=assigned_to_id,
            is_active=True,
        )
        .first()
    )
    if not membership:
        raise ValidationError(
            {"assigned_to": "Assigned user is not an active member of this organization."}
        )
    return membership.user


@transaction.atomic
def create_lead(
    *,
    organization: Organization,
    created_by: User,
    data: dict,
) -> Lead:
    """Creates a tenant-isolated Lead and validates cross-tenant assignee rules."""
    assigned_to_id = data.pop("assigned_to_id", None)
    assigned_to = _validate_assignee(organization, assigned_to_id)

    return Lead.objects.create(
        organization=organization,
        created_by=created_by,
        assigned_to=assigned_to,
        **data,
    )


@transaction.atomic
def update_lead(
    *,
    lead: Lead,
    data: dict,
    actor=None,
) -> Lead:
    """Updates an existing Lead while enforcing tenant-safe assignee validation."""
    changed_fields: list[str] = []

    if "assigned_to_id" in data:
        assigned_to_id = data.pop("assigned_to_id")
        new_assignee = _validate_assignee(lead.organization, assigned_to_id)
        if lead.assigned_to_id != (new_assignee.id if new_assignee else None):
            lead.assigned_to = new_assignee
            changed_fields.append("assigned_to")

    for field, value in data.items():
        if getattr(lead, field) != value:
            setattr(lead, field, value)
            changed_fields.append(field)

    lead.save()

    if changed_fields:
        log_audit_event(
            organization=lead.organization,
            actor=actor,
            action="lead.updated",
            entity_type="lead",
            entity_id=lead.id,
            metadata={"fields": changed_fields},
        )
    return lead


def _score_band_for(score: int) -> str:
    if score >= 75:
        return Lead.ScoreBand.HOT
    if score >= 45:
        return Lead.ScoreBand.WARM
    return Lead.ScoreBand.COLD


def _compute_heuristic_score(lead: Lead) -> tuple[int, str]:
    score = 20
    reasons: list[str] = []

    status_bonus = {
        Lead.Status.QUALIFIED: 35,
        Lead.Status.CONTACTED: 20,
        Lead.Status.CONVERTED: 40,
        Lead.Status.NEW: 10,
        Lead.Status.LOST: -30,
    }
    bonus = status_bonus.get(lead.status, 0)
    score += bonus
    reasons.append(f"status={lead.status} ({bonus:+d})")

    if lead.source == Lead.Source.REFERRAL:
        score += 15
        reasons.append("referral source (+15)")
    elif lead.source == Lead.Source.WEBSITE:
        score += 10
        reasons.append("website source (+10)")

    if lead.estimated_value is not None:
        estimated_value = Decimal(str(lead.estimated_value))
        if estimated_value >= Decimal("50000"):
            score += 20
            reasons.append("high estimated value (+20)")
        elif estimated_value >= Decimal("10000"):
            score += 10
            reasons.append("moderate estimated value (+10)")

    if lead.email and lead.company_name:
        score += 5
        reasons.append("contact + company info (+5)")

    clamped = max(0, min(100, score))
    return clamped, "; ".join(reasons)


@transaction.atomic
def score_lead(*, lead: Lead, actor=None) -> Lead:
    """Scores a Lead using guarded LLM output with deterministic fallback."""
    llm_result = _try_llm_score(lead)
    if llm_result is not None:
        score, band, reason = llm_result
        mode = "llm"
    else:
        score, reason = _compute_heuristic_score(lead)
        band = _score_band_for(score)
        mode = "heuristic"

    lead.ai_score = score
    lead.score_band = band
    lead.score_reason = reason
    lead.scored_at = timezone.now()
    lead.save(
        update_fields=["ai_score", "score_band", "score_reason", "scored_at", "updated_at"]
    )

    log_audit_event(
        organization=lead.organization,
        actor=actor,
        action="lead.scored",
        entity_type="lead",
        entity_id=lead.id,
        metadata={
            "ai_score": score,
            "score_band": band,
            "reason": reason,
            "scoring_mode": mode,
        },
    )
    return lead

def _try_llm_score(lead: Lead) -> tuple[int, str, str] | None:
    """Optional structured LLM scoring hook; returns (score, band, reason) or None."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini").strip()
    prompt = {
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "company_name": lead.company_name,
        "status": lead.status,
        "source": lead.source,
        "estimated_value": str(lead.estimated_value) if lead.estimated_value is not None else None,
        "notes": lead.notes[:500],
    }

    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Score this B2B CRM lead from 0 to 100. "
                    'Return JSON with keys: "score" (int 0..100), '
                    '"band" ("COLD"|"WARM"|"HOT"), and "reason" (short string).'
                ),
            },
            {"role": "user", "content": json.dumps(prompt)},
        ],
    }

    req = urllib_request.Request(
        url="https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)

        raw_score = int(parsed["score"])
        score = max(0, min(100, raw_score))
        band = str(parsed.get("band", "")).upper()
        if band not in Lead.ScoreBand.values:
            band = _score_band_for(score)
        reason = str(parsed.get("reason") or "LLM structured score").strip()
        return score, band, reason
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, URLError, TimeoutError):
        return None

def _build_heuristic_summary(lead: Lead) -> dict:
    full_name = f"{lead.first_name} {lead.last_name}".strip() or "Unnamed Lead"
    company = lead.company_name or "an unspecified company"
    value_part = (
        f"estimated value of {Decimal(str(lead.estimated_value)):.2f}"
        if lead.estimated_value is not None
        else "no estimated value yet"
    )
    score_part = (
        f"current score {lead.ai_score} ({lead.score_band})"
        if lead.ai_score is not None
        else "not yet scored"
    )

    summary = (
        f"{full_name} at {company} is in status {lead.status} (source: {lead.source}), "
        f"with {value_part} and {score_part}."
    )
    next_action = (
        "Follow up with a tailored proposal and confirm decision timeline."
        if lead.status in {Lead.Status.QUALIFIED, Lead.Status.CONTACTED}
        else "Send an intro outreach and verify budget/requirements."
    )
    return {
        "summary": summary,
        "key_points": [
            f"Status: {lead.status}",
            f"Source: {lead.source}",
            f"Estimated value: {value_part}",
        ],
        "recommended_next_action": next_action,
    }


def _try_llm_summary(lead: Lead) -> dict | None:
    """Optional structured LLM summary hook; returns dict or None."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("LEAD_SUMMARY_MODEL", os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini")).strip()
    context = {
        "name": f"{lead.first_name} {lead.last_name}".strip(),
        "company_name": lead.company_name,
        "status": lead.status,
        "source": lead.source,
        "estimated_value": str(lead.estimated_value) if lead.estimated_value is not None else None,
        "ai_score": lead.ai_score,
        "score_band": lead.score_band,
        "notes": (lead.notes or "")[:500],
    }

    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Summarize this CRM lead concisely for a sales rep. "
                    'Return JSON with keys: "summary" (string), '
                    '"key_points" (list of up to 3 short strings), '
                    'and "recommended_next_action" (string).'
                ),
            },
            {"role": "user", "content": json.dumps(context)},
        ],
    }

    req = urllib_request.Request(
        url="https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(body["choices"][0]["message"]["content"])

        summary = str(parsed.get("summary", "")).strip()
        next_action = str(parsed.get("recommended_next_action", "")).strip()
        raw_points = parsed.get("key_points")
        if not summary or not next_action or not isinstance(raw_points, list):
            return None

        key_points = [str(item).strip() for item in raw_points[:3] if str(item).strip()]
        return {
            "summary": summary,
            "key_points": key_points,
            "recommended_next_action": next_action,
        }
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, URLError, TimeoutError):
        return None


@transaction.atomic
def summarize_lead(*, lead: Lead, actor=None) -> dict:
    """Generate a tenant-safe lead summary using guarded LLM + deterministic fallback."""
    llm_result = _try_llm_summary(lead)
    if llm_result is not None:
        result = llm_result
        mode = "llm"
    else:
        result = _build_heuristic_summary(lead)
        mode = "heuristic"

    log_audit_event(
        organization=lead.organization,
        actor=actor,
        action="lead.summary_generated",
        entity_type="lead",
        entity_id=lead.id,
        metadata={
            "summary_mode": mode,
            "ai_score": lead.ai_score,
            "score_band": lead.score_band,
        },
    )

    return {
        "lead_id": lead.id,
        "summary_mode": mode,
        **result,
    }

def _build_heuristic_follow_up(lead: Lead) -> dict:
    full_name = f"{lead.first_name} {lead.last_name}".strip() or "there"
    company = lead.company_name or "your team"

    if lead.status == Lead.Status.QUALIFIED:
        channel = "EMAIL"
        timing = "within 24 hours"
        subject = f"Next steps for {company}"
        draft = (
            f"Hi {full_name}, following up on our qualification chat—happy to share a concise "
            f"proposal and lock in a short scoping call this week."
        )
        rationale = "Lead is qualified; prioritize proposal and timeline confirmation."
    elif lead.status == Lead.Status.CONTACTED:
        channel = "CALL"
        timing = "within 48 hours"
        subject = f"Quick check-in with {company}"
        draft = (
            f"Hi {full_name}, checking in after my last note to see if you had any questions "
            f"on requirements or stakeholders."
        )
        rationale = "Prior outreach occurred; a short call usually unblocks replies."
    else:
        channel = "EMAIL"
        timing = "today"
        subject = f"Intro & relevant case study for {company}"
        draft = (
            f"Hi {full_name}, noticed your work at {company} and wanted to share a quick note "
            f"on how we help similar teams streamline operations."
        )
        rationale = "Early-stage lead; start with low-friction outreach and discovery."

    return {
        "channel": channel,
        "suggested_timing": timing,
        "subject": subject,
        "draft_message": draft,
        "rationale": rationale,
    }


def _try_llm_follow_up(lead: Lead) -> dict | None:
    """Optional structured LLM follow-up hook; returns dict or None."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("LEAD_FOLLOWUP_MODEL", os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini")).strip()
    context = {
        "name": f"{lead.first_name} {lead.last_name}".strip(),
        "company_name": lead.company_name,
        "status": lead.status,
        "source": lead.source,
        "estimated_value": str(lead.estimated_value) if lead.estimated_value is not None else None,
        "ai_score": lead.ai_score,
        "score_band": lead.score_band,
        "notes": (lead.notes or "")[:500],
    }

    payload = {
        "model": model,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Suggest the next sales follow-up for this CRM lead. "
                    'Return JSON with keys: "channel" ("EMAIL"|"CALL"|"LINKEDIN"), '
                    '"suggested_timing" (short string), "subject" (short string), '
                    '"draft_message" (concise string), and "rationale" (short string).'
                ),
            },
            {"role": "user", "content": json.dumps(context)},
        ],
    }

    req = urllib_request.Request(
        url="https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(body["choices"][0]["message"]["content"])

        channel = str(parsed.get("channel", "")).upper()
        if channel not in {"EMAIL", "CALL", "LINKEDIN"}:
            return None
        timing = str(parsed.get("suggested_timing", "")).strip()
        subject = str(parsed.get("subject", "")).strip()
        draft = str(parsed.get("draft_message", "")).strip()
        rationale = str(parsed.get("rationale", "")).strip()
        if not (timing and subject and draft and rationale):
            return None

        return {
            "channel": channel,
            "suggested_timing": timing,
            "subject": subject,
            "draft_message": draft,
            "rationale": rationale,
        }
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, URLError, TimeoutError):
        return None


@transaction.atomic
def suggest_lead_follow_up(*, lead: Lead, actor=None) -> dict:
    """Generate a tenant-safe follow-up suggestion with guarded LLM + fallback."""
    llm_result = _try_llm_follow_up(lead)
    if llm_result is not None:
        result = llm_result
        mode = "llm"
    else:
        result = _build_heuristic_follow_up(lead)
        mode = "heuristic"

    log_audit_event(
        organization=lead.organization,
        actor=actor,
        action="lead.follow_up_suggested",
        entity_type="lead",
        entity_id=lead.id,
        metadata={
            "suggestion_mode": mode,
            "channel": result["channel"],
            "ai_score": lead.ai_score,
        },
    )

    return {
        "lead_id": lead.id,
        "suggestion_mode": mode,
        **result,
    }