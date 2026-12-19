from django.contrib import admin
from .models import Contact


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = [
        "first_name",
        "last_name",
        "email",
        "company_name",
        "organization",
        "owner",
        "created_at",
    ]
    list_filter = ["organization"]
    search_fields = ["first_name", "last_name", "email", "company_name"]
    raw_id_fields = ["organization", "converted_from_lead", "owner", "created_by"]