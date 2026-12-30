from decimal import Decimal
from rest_framework import serializers
from apps.leads.models import Lead

from django.db import models

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field


class AIMode(models.TextChoices):
    LLM = "llm", "LLM"
    HEURISTIC = "heuristic", "Heuristic"


AI_MODE_SCHEMA = {
    "type": "string",
    "enum": [AIMode.LLM, AIMode.HEURISTIC],
}

class LeadSerializer(serializers.ModelSerializer):
    """Read-only serializer for returning Lead data to clients."""

    assigned_to_email = serializers.EmailField(source="assigned_to.email", read_only=True, default=None)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)

    class Meta:
        model = Lead
        fields = [
            "id",
            "organization",
            "first_name",
            "last_name",
            "email",
            "phone",
            "company_name",
            "status",
            "source",
            "estimated_value",
            "notes",
            "assigned_to",
            "assigned_to_email",
            "created_by",
            "created_by_email",
            "ai_score",
            "score_band",
            "score_reason",
            "scored_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class LeadCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=120)
    last_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    company_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    status = serializers.ChoiceField(choices=Lead.Status.choices, required=False, default=Lead.Status.NEW)
    source = serializers.ChoiceField(choices=Lead.Source.choices, required=False, default=Lead.Source.WEBSITE)
    estimated_value = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.00"),
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    assigned_to_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class LeadUpdateSerializer(LeadCreateSerializer):
    first_name = serializers.CharField(max_length=120, required=False)

class LeadSummarySerializer(serializers.Serializer):
    lead_id = serializers.UUIDField(read_only=True)
    summary_mode = serializers.SerializerMethodField()
    summary = serializers.CharField(read_only=True)
    key_points = serializers.ListField(child=serializers.CharField(), read_only=True)
    recommended_next_action = serializers.CharField(read_only=True)

    @extend_schema_field(AI_MODE_SCHEMA)
    def get_summary_mode(self, obj) -> str:
        if isinstance(obj, dict):
            return obj.get("summary_mode", AIMode.HEURISTIC)
        return getattr(obj, "summary_mode", AIMode.HEURISTIC)

class LeadFollowUpSerializer(serializers.Serializer):
    lead_id = serializers.UUIDField(read_only=True)
    suggestion_mode = serializers.SerializerMethodField()
    channel = serializers.ChoiceField(choices=["EMAIL", "CALL", "LINKEDIN"], read_only=True)
    suggested_timing = serializers.CharField(read_only=True)
    subject = serializers.CharField(read_only=True)
    draft_message = serializers.CharField(read_only=True)
    rationale = serializers.CharField(read_only=True)

    @extend_schema_field(AI_MODE_SCHEMA)
    def get_suggestion_mode(self, obj) -> str:
        if isinstance(obj, dict):
            return obj.get("suggestion_mode", AIMode.HEURISTIC)
        return getattr(obj, "suggestion_mode", AIMode.HEURISTIC)