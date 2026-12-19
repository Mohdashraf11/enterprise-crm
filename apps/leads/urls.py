from django.urls import path
from apps.leads.views import LeadDetailAPIView, LeadListCreateAPIView

app_name = "leads"

urlpatterns = [
    path("", LeadListCreateAPIView.as_view(), name="lead-list-create"),
    path("<uuid:lead_id>/", LeadDetailAPIView.as_view(), name="lead-detail"),
]