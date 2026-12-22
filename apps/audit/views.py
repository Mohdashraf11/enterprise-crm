from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.organizations.permissions import IsOrganizationAdminOrOwner

ORG_HEADER = OpenApiParameter(
    name="X-Organization-ID",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Active tenant Organization UUID",
)


class AuditLogListAPIView(APIView):
    """Read-only audit log feed restricted to organization ADMIN and OWNER roles."""

    permission_classes = [IsOrganizationAdminOrOwner]

    @extend_schema(
        parameters=[
            ORG_HEADER,
            OpenApiParameter(name="entity_type", type=str, required=False),
            OpenApiParameter(name="action", type=str, required=False),
        ],
        responses={200: AuditLogSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        queryset = AuditLog.objects.select_related("actor").filter(
            organization=request.organization
        )

        entity_type = request.query_params.get("entity_type")
        if entity_type:
            queryset = queryset.filter(entity_type__iexact=entity_type)

        action = request.query_params.get("action")
        if action:
            queryset = queryset.filter(action=action.upper())

        return Response(
            AuditLogSerializer(queryset, many=True).data,
            status=status.HTTP_200_OK,
        )