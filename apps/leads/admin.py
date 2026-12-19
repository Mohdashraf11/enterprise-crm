from django.contrib import admin
from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = [
        "first_name",
        "last_name",
        "company_name",
        "organization",
        "status",
        "source",
        "assigned_to",
        "created_at",
    ]
    list_filter = ["status", "source", "organization"]
    search_fields = ["first_name", "last_name", "email", "company_name"]
    raw_id_fields = ["organization", "assigned_to", "created_by"]