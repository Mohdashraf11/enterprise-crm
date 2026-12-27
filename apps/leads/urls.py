from django.urls import path
from apps.leads.views import (
    LeadDetailAPIView,
    LeadListCreateAPIView,
    LeadScoreAPIView,
    LeadSummaryAPIView,
)

app_name = "leads"

urlpatterns = [
    path("", LeadListCreateAPIView.as_view(), name="lead-list-create"),
    path("<uuid:lead_id>/", LeadDetailAPIView.as_view(), name="lead-detail"),
    path("<uuid:lead_id>/score/", LeadScoreAPIView.as_view(), name="lead-score"),
    path("<uuid:lead_id>/summary/", LeadSummaryAPIView.as_view(), name="lead-summary"),
]