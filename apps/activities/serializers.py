from rest_framework import serializers

from apps.activities.models import Activity


class ActivitySerializer(serializers.ModelSerializer):
    assigned_to_email = serializers.EmailField(
        source="assigned_to.email", read_only=True, default=None
    )
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, default=None
    )

    class Meta:
        model = Activity
        fields = [
            "id",
            "organization",
            "activity_type",
            "subject",
            "description",
            "due_at",
            "is_completed",
            "completed_at",
            "lead",
            "contact",
            "deal",
            "assigned_to",
            "assigned_to_email",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ActivityCreateSerializer(serializers.Serializer):
    activity_type = serializers.ChoiceField(
        choices=Activity.ActivityType.choices,
        required=False,
        default=Activity.ActivityType.TASK,
    )
    subject = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    due_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    is_completed = serializers.BooleanField(required=False, default=False)
    lead_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    contact_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    deal_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    assigned_to_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    def validate_subject(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Subject cannot be blank.")
        return cleaned


class ActivityUpdateSerializer(serializers.Serializer):
    activity_type = serializers.ChoiceField(
        choices=Activity.ActivityType.choices,
        required=False,
    )
    subject = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    due_at = serializers.DateTimeField(required=False, allow_null=True)
    is_completed = serializers.BooleanField(required=False)
    lead_id = serializers.UUIDField(required=False, allow_null=True)
    contact_id = serializers.UUIDField(required=False, allow_null=True)
    deal_id = serializers.UUIDField(required=False, allow_null=True)
    assigned_to_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_subject(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Subject cannot be blank.")
        return cleaned