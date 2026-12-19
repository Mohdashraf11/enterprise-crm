from decimal import Decimal
from rest_framework import serializers
from apps.deals.models import Deal


class DealSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True, default=None)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)
    contact_name = serializers.SerializerMethodField()

    class Meta:
        model = Deal
        fields = [
            "id",
            "organization",
            "title",
            "stage",
            "amount",
            "probability",
            "expected_close_date",
            "notes",
            "contact",
            "contact_name",
            "source_lead",
            "owner",
            "owner_email",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_contact_name(self, obj: Deal) -> str | None:
        if not obj.contact:
            return None
        return f"{obj.contact.first_name} {obj.contact.last_name}".strip()


class DealCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    stage = serializers.ChoiceField(
        choices=Deal.Stage.choices,
        required=False,
        default=Deal.Stage.QUALIFICATION,
    )
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        default=Decimal("0.00"),
        min_value=Decimal("0.00"),
    )
    probability = serializers.IntegerField(
        required=False,
        default=20,
        min_value=0,
        max_value=100,
    )
    expected_close_date = serializers.DateField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    contact_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    source_lead_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    owner_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class DealUpdateSerializer(DealCreateSerializer):
    title = serializers.CharField(max_length=255, required=False)