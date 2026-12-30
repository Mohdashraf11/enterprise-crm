from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_audit_event
from apps.leads.ai_services import (
    draft_follow_up,
    generate_account_summary,
    score_lead_with_guardrails,
)
from apps.leads.models import Lead
from apps.organizations.permissions import IsOrganizationMember

ORG_HEADER = OpenApiParameter(
    name="X-Organization-ID",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Active tenant Organization UUID",
)


class LeadCopilotRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["score", "summary", "followup"])
    channel = serializers.ChoiceField(
        choices=["email", "whatsapp", "call"],
        required=False,
        default="email",
    )


class LeadCopilotAPIView(APIView):
    permission_classes = [IsOrganizationMember]

    @extend_schema(
        parameters=[ORG_HEADER],
        request=LeadCopilotRequestSerializer,
        responses={200: dict},
    )
    def post(self, request: Request, lead_id) -> Response:
        serializer = LeadCopilotRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lead = get_object_or_404(
            Lead.objects.filter(organization=request.organization),
            id=lead_id,
        )

        action = serializer.validated_data["action"]
        channel = serializer.validated_data["channel"]

        if action == "score":
            result = score_lead_with_guardrails(lead)
            payload = {
                "action": action,
                "score": result.score,
                "band": result.band,
                "reason": result.reason,
                "source": result.source,
            }
        elif action == "summary":
            result = generate_account_summary(lead)
            payload = {
                "action": action,
                "summary": result.summary,
                "risk_flags": result.risk_flags,
                "recommended_action": result.recommended_action,
                "source": result.source,
            }
        else:
            result = draft_follow_up(lead, channel=channel)
            payload = {
                "action": action,
                "channel": result.channel,
                "subject": result.subject,
                "body": result.body,
                "source": result.source,
            }

        with transaction.atomic():
            log_audit_event(
                organization=request.organization,
                actor=request.user,
                action="lead.copilot_invoked",
                entity_type="lead",
                entity_id=lead.id,
                metadata={"copilot_action": action, "source": payload["source"]},
            )

        return Response(payload, status=status.HTTP_200_OK)