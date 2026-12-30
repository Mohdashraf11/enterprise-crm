from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_audit_event
from apps.leads.models import Lead
from apps.leads.serializers import (
    LeadCreateSerializer,
    LeadFollowUpSerializer,
    LeadSerializer,
    LeadSummarySerializer,
    LeadUpdateSerializer,
)
from apps.leads.services import (
    create_lead,
    score_lead,
    suggest_lead_follow_up,
    summarize_lead,
    update_lead,
)
from apps.organizations.permissions import (
    IsOrganizationManagerOrAbove,
    IsOrganizationMember,
)

ORG_HEADER = OpenApiParameter(
    name="X-Organization-ID",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Active tenant Organization UUID",
)


class LeadListCreateAPIView(APIView):
    """List leads for the active organization or create a new lead."""

    permission_classes = [IsOrganizationMember]

    @extend_schema(
        parameters=[
            ORG_HEADER,
            OpenApiParameter(name="status", type=str, required=False),
            OpenApiParameter(name="source", type=str, required=False),
        ],
        responses={200: LeadSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        queryset = Lead.objects.select_related("assigned_to", "created_by").filter(
            organization=request.organization
        )

        lead_status = request.query_params.get("status")
        if lead_status:
            queryset = queryset.filter(status=lead_status.upper())

        source = request.query_params.get("source")
        if source:
            queryset = queryset.filter(source=source.upper())

        serializer = LeadSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=LeadCreateSerializer,
        responses={201: LeadSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = LeadCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lead = create_lead(
            organization=request.organization,
            created_by=request.user,
            data=serializer.validated_data,
        )
        return Response(LeadSerializer(lead).data, status=status.HTTP_201_CREATED)


class LeadDetailAPIView(APIView):
    """Retrieve, update, or delete a single tenant-isolated lead."""

    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsOrganizationManagerOrAbove()]
        return [IsOrganizationMember()]

    def _get_lead(self, request: Request, lead_id) -> Lead:
        return get_object_or_404(
            Lead.objects.select_related("assigned_to", "created_by"),
            id=lead_id,
            organization=request.organization,
        )

    @extend_schema(parameters=[ORG_HEADER], responses={200: LeadSerializer})
    def get(self, request: Request, lead_id) -> Response:
        lead = self._get_lead(request, lead_id)
        return Response(LeadSerializer(lead).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=LeadUpdateSerializer,
        responses={200: LeadSerializer},
    )
    def patch(self, request: Request, lead_id) -> Response:
        lead = self._get_lead(request, lead_id)
        serializer = LeadUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        lead = update_lead(lead=lead, data=serializer.validated_data, actor=request.user)
        return Response(LeadSerializer(lead).data, status=status.HTTP_200_OK)

    @extend_schema(parameters=[ORG_HEADER], responses={204: None})
    def delete(self, request: Request, lead_id) -> Response:
        lead = self._get_lead(request, lead_id)
        lead_id_val = lead.id
        org = request.organization
        lead.delete()
        log_audit_event(
            organization=org,
            actor=request.user,
            action="lead.deleted",
            entity_type="lead",
            entity_id=lead_id_val,
            metadata={},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class LeadScoreAPIView(APIView):
    """Trigger AI/deterministic lead scoring for a tenant-isolated lead."""

    permission_classes = [IsOrganizationMember]
    serializer_class = LeadSerializer

    @extend_schema(parameters=[ORG_HEADER], request=None, responses={200: LeadSerializer})
    def post(self, request: Request, lead_id) -> Response:
        lead = get_object_or_404(
            Lead.objects.select_related("assigned_to", "created_by"),
            id=lead_id,
            organization=request.organization,
        )
        scored_lead = score_lead(lead=lead, actor=request.user)
        return Response(LeadSerializer(scored_lead).data, status=status.HTTP_200_OK)


class LeadSummaryAPIView(APIView):
    """Generate an AI/deterministic summary for a tenant-isolated lead."""

    permission_classes = [IsOrganizationMember]
    serializer_class = LeadSummarySerializer

    @extend_schema(parameters=[ORG_HEADER], request=None, responses={200: LeadSummarySerializer})
    def post(self, request: Request, lead_id) -> Response:
        lead = get_object_or_404(
            Lead.objects.select_related("assigned_to", "created_by"),
            id=lead_id,
            organization=request.organization,
        )
        payload = summarize_lead(lead=lead, actor=request.user)
        return Response(LeadSummarySerializer(payload).data, status=status.HTTP_200_OK)


class LeadFollowUpAPIView(APIView):
    """Generate an AI/deterministic follow-up suggestion for a tenant-isolated lead."""

    permission_classes = [IsOrganizationMember]
    serializer_class = LeadFollowUpSerializer

    @extend_schema(parameters=[ORG_HEADER], request=None, responses={200: LeadFollowUpSerializer})
    def post(self, request: Request, lead_id) -> Response:
        lead = get_object_or_404(
            Lead.objects.select_related("assigned_to", "created_by"),
            id=lead_id,
            organization=request.organization,
        )
        payload = suggest_lead_follow_up(lead=lead, actor=request.user)
        return Response(LeadFollowUpSerializer(payload).data, status=status.HTTP_200_OK)