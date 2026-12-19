from django.contrib import admin
from .models import Deal


@admin.register(Deal)
class DealAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "organization",
        "stage",
        "amount",
        "probability",
        "owner",
        "created_at",
    ]
    list_filter = ["stage", "organization"]
    search_fields = ["title", "contact__email", "contact__company_name"]
    raw_id_fields = ["organization", "contact", "source_lead", "owner", "created_by"]