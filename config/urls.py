from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # API v1 Routes
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/leads/", include("apps.leads.urls")),
    path("api/v1/contacts/", include("apps.contacts.urls")),
    path("api/v1/deals/", include("apps.deals.urls")),
    path("api/v1/activities/", include("apps.activities.urls")),
    path("api/v1/audit-logs/", include("apps.audit.urls")),
    path("api/v1/dashboard/", include("apps.dashboard.urls")),
    path("api/v1/emails/", include("apps.emails.urls")),
]