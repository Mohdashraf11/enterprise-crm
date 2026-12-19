from rest_framework import serializers
from apps.contacts.models import Contact


class ContactSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True, default=None)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True, default=None)

    class Meta:
        model = Contact
        fields = [
            "id",
            "organization",
            "first_name",
            "last_name",
            "email",
            "phone",
            "job_title",
            "company_name",
            "notes",
            "converted_from_lead",
            "owner",
            "owner_email",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ContactCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=120)
    last_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    job_title = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    company_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    owner_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    converted_from_lead_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ContactUpdateSerializer(ContactCreateSerializer):
    first_name = serializers.CharField(max_length=120, required=False)
    converted_from_lead_id = serializers.UUIDField(read_only=True)