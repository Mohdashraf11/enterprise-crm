from rest_framework import serializers

from apps.emails.models import OutboundEmail


class OutboundEmailCreateSerializer(serializers.Serializer):
    to_email = serializers.EmailField()
    subject = serializers.CharField(max_length=255)
    body = serializers.CharField()
    lead_id = serializers.UUIDField(required=False, allow_null=True)


class OutboundEmailSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutboundEmail
        fields = [
            "id",
            "organization",
            "lead",
            "created_by",
            "to_email",
            "subject",
            "body",
            "status",
            "provider_ref",
            "error_message",
            "sent_at",
            "created_at",
        ]
        read_only_fields = fields