from django.urls import path

from apps.emails.views import OutboundEmailListCreateAPIView

app_name = "emails"

urlpatterns = [
    path("", OutboundEmailListCreateAPIView.as_view(), name="outbound-email-list-create"),
]