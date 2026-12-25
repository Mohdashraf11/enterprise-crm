from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.dashboard.services import get_dashboard_summary
from apps.organizations.permissions import IsOrganizationMember

ORG_HEADER = OpenApiParameter(
    name="X-Organization-ID",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Active tenant Organization UUID",
)


class DashboardSummaryAPIView(APIView):
    permission_classes = [IsOrganizationMember]

    @extend_schema(parameters=[ORG_HEADER], responses={200: dict})
    def get(self, request: Request) -> Response:
        summary = get_dashboard_summary(organization=request.organization)
        return Response(summary, status=status.HTTP_200_OK)