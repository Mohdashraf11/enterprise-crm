from django.urls import path
from apps.contacts.views import ContactDetailAPIView, ContactListCreateAPIView

app_name = "contacts"

urlpatterns = [
    path("", ContactListCreateAPIView.as_view(), name="contact-list-create"),
    path("<uuid:contact_id>/", ContactDetailAPIView.as_view(), name="contact-detail"),
]