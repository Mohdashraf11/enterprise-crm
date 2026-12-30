from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

from apps.leads.models import Lead
from apps.leads.services import _call_openai_json

Band = Literal["COLD", "WARM", "HOT"]


@dataclass(frozen=True)
class LeadScoreResult:
    score: int
    band: Band
    reason: str
    source: Literal["llm", "fallback"]


@dataclass(frozen=True)
class AccountSummaryResult:
    summary: str
    risk_flags: list[str]
    recommended_action: str
    source: Literal["llm", "fallback"]


@dataclass(frozen=True)
class FollowUpDraftResult:
    channel: str
    subject: str
    body: str
    source: Literal["llm", "fallback"]


def _band_for_score(score: int) -> Band:
    if score >= 75:
        return "HOT"
    if score >= 45:
        return "WARM"
    return "COLD"


def _lead_payload(lead: Lead) -> dict:
    return {
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "company_name": lead.company_name,
        "status": lead.status,
        "source": lead.source,
        "estimated_value": (
            str(lead.estimated_value) if lead.estimated_value is not None else None
        ),
        "notes": (lead.notes or "")[:500],
    }


def score_lead_with_guardrails(lead: Lead) -> LeadScoreResult:
    model = os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini").strip()
    parsed = _call_openai_json(
        model=model,
        temperature=0,
        system_prompt=(
            "Score this B2B CRM lead from 0 to 100. "
            'Return JSON with keys: "score" (int 0..100), '
            '"band" ("COLD"|"WARM"|"HOT"), and "reason" (short string).'
        ),
        user_payload=_lead_payload(lead),
    )
    if parsed:
        try:
            score = max(0, min(100, int(parsed["score"])))
            raw_band = str(parsed.get("band", "")).upper()
            band: Band = raw_band if raw_band in {"COLD", "WARM", "HOT"} else _band_for_score(score)
            reason = str(parsed.get("reason") or "").strip() or "Scored via LLM."
            return LeadScoreResult(score=score, band=band, reason=reason[:240], source="llm")
        except (KeyError, ValueError, TypeError):
            pass

    fallback_score = 70 if lead.estimated_value else 40
    return LeadScoreResult(
        score=fallback_score,
        band=_band_for_score(fallback_score),
        reason="Deterministic fallback (LLM unavailable or invalid JSON).",
        source="fallback",
    )


def generate_account_summary(lead: Lead) -> AccountSummaryResult:
    model = os.getenv("CRM_COPILOT_MODEL", os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini")).strip()
    parsed = _call_openai_json(
        model=model,
        temperature=0.2,
        system_prompt=(
            "Summarize this B2B CRM lead for a sales manager. "
            'Return JSON with keys: "summary" (string), '
            '"risk_flags" (list of short strings), and "recommended_action" (string).'
        ),
        user_payload=_lead_payload(lead),
    )
    if parsed:
        summary = str(parsed.get("summary") or "").strip()
        action = str(parsed.get("recommended_action") or "").strip()
        raw_flags = parsed.get("risk_flags")
        flags = (
            [str(x).strip() for x in raw_flags if str(x).strip()][:5]
            if isinstance(raw_flags, list)
            else []
        )
        if summary and action:
            return AccountSummaryResult(
                summary=summary[:600],
                risk_flags=flags,
                recommended_action=action[:240],
                source="llm",
            )

    company = lead.company_name or f"{lead.first_name} {lead.last_name}".strip()
    return AccountSummaryResult(
        summary=f"Lead for {company} (status: {lead.status}). {(lead.notes or 'No notes recorded.')[:200]}",
        risk_flags=["missing_llm_or_schema_fallback"],
        recommended_action="Confirm budget, timeline, and decision-maker on next call.",
        source="fallback",
    )


def draft_follow_up(lead: Lead, channel: str = "email") -> FollowUpDraftResult:
    model = os.getenv("CRM_COPILOT_MODEL", os.getenv("LEAD_SCORING_MODEL", "gpt-4o-mini")).strip()
    parsed = _call_openai_json(
        model=model,
        temperature=0.3,
        system_prompt=(
            "Draft a concise B2B sales follow-up. "
            'Return JSON with keys: "subject" (string) and "body" (string).'
        ),
        user_payload={**_lead_payload(lead), "channel": channel},
    )
    if parsed:
        subject = str(parsed.get("subject") or "").strip()
        body = str(parsed.get("body") or "").strip()
        if subject and body:
            return FollowUpDraftResult(
                channel=channel,
                subject=subject[:180],
                body=body[:1200],
                source="llm",
            )

    recipient = lead.first_name or "there"
    company = lead.company_name or "your team"
    return FollowUpDraftResult(
        channel=channel,
        subject=f"Follow-up: {company} next steps",
        body=(
            f"Hi {recipient},\n\n"
            f"Following up on our recent inquiry for {company}. "
            "Please let me know a good time this week to confirm specs and next steps.\n\n"
            "Best regards,"
        ),
        source="fallback",
    )