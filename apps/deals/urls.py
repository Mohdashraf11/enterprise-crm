from django.urls import path
from apps.deals.views import DealDetailAPIView, DealListCreateAPIView

app_name = "deals"

urlpatterns = [
    path("", DealListCreateAPIView.as_view(), name="deal-list-create"),
    path("<uuid:deal_id>/", DealDetailAPIView.as_view(), name="deal-detail"),
]