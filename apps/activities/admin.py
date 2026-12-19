from django.contrib import admin
from .models import Activity


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = [
        "subject",
        "activity_type",
        "organization",
        "is_completed",
        "due_at",
        "assigned_to",
    ]
    list_filter = ["activity_type", "is_completed", "organization"]
    search_fields = ["subject", "description"]
    raw_id_fields = ["organization", "lead", "contact", "deal", "assigned_to", "created_by"]