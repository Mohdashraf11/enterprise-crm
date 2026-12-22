from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["action", "entity_type", "entity_id", "actor", "organization", "created_at"]
    list_filter = ["action", "entity_type", "organization"]
    search_fields = ["entity_type", "actor__email"]
    readonly_fields = [
        "id",
        "organization",
        "actor",
        "action",
        "entity_type",
        "entity_id",
        "metadata",
        "created_at",
    ]