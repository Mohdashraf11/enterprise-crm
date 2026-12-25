from django.urls import path

from apps.dashboard.views import DashboardSummaryAPIView

app_name = "dashboard"

urlpatterns = [
    path("summary/", DashboardSummaryAPIView.as_view(), name="summary"),
]