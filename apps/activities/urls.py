from django.urls import path
from apps.activities.views import ActivityDetailAPIView, ActivityListCreateAPIView

app_name = "activities"

urlpatterns = [
    path("", ActivityListCreateAPIView.as_view(), name="activity-list-create"),
    path("<uuid:activity_id>/", ActivityDetailAPIView.as_view(), name="activity-detail"),
]