from decimal import Decimal

from django.db import models
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.activities.models import Activity
from apps.contacts.models import Contact
from apps.deals.models import Deal
from apps.leads.models import Lead
from apps.organizations.models import Organization

DECIMAL_TOTAL_FIELD = models.DecimalField(max_digits=14, decimal_places=2)


def get_dashboard_summary(*, organization: Organization) -> dict:
    """Return tenant-scoped CRM counts, activity workload, and deal pipeline stats."""
    now = timezone.now()

    activity_counts = Activity.objects.filter(organization=organization).aggregate(
        total=Count("id"),
        open=Count("id", filter=Q(is_completed=False)),
        completed=Count("id", filter=Q(is_completed=True)),
        overdue=Count("id", filter=Q(is_completed=False, due_at__lt=now)),
    )

    deal_totals = Deal.objects.filter(organization=organization).aggregate(
        total_count=Count("id"),
        total_amount=Coalesce(
            Sum("amount"),
            Value(Decimal("0.00")),
            output_field=DECIMAL_TOTAL_FIELD,
        ),
    )

    pipeline_by_stage = list(
        Deal.objects.filter(organization=organization)
        .values("stage")
        .annotate(
            count=Count("id"),
            total_amount=Coalesce(
                Sum("amount"),
                Value(Decimal("0.00")),
                output_field=DECIMAL_TOTAL_FIELD,
            ),
        )
        .order_by("stage")
    )

    return {
        "leads_count": Lead.objects.filter(organization=organization).count(),
        "contacts_count": Contact.objects.filter(organization=organization).count(),
        "activities": activity_counts,
        "deals": {
            "total_count": deal_totals["total_count"],
            "total_amount": deal_totals["total_amount"],
            "by_stage": pipeline_by_stage,
        },
    }