from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.emails.models import OutboundEmail
from apps.emails.serializers import (
    OutboundEmailCreateSerializer,
    OutboundEmailSerializer,
)
from apps.emails.services import queue_outbound_email
from apps.leads.models import Lead
from apps.organizations.permissions import IsOrganizationMember


class OutboundEmailListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsOrganizationMember]

    def get(self, request):
        org = request.organization
        queryset = OutboundEmail.objects.filter(organization=org)
        lead_id = request.query_params.get("lead_id")
        if lead_id:
            queryset = queryset.filter(lead_id=lead_id)
        serializer = OutboundEmailSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = OutboundEmailCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        org = request.organization
        lead = None
        lead_id = serializer.validated_data.get("lead_id")
        if lead_id is not None:
            lead = get_object_or_404(Lead, id=lead_id, organization=org)

        email_record = queue_outbound_email(
            organization=org,
            actor=request.user,
            to_email=serializer.validated_data["to_email"],
            subject=serializer.validated_data["subject"],
            body=serializer.validated_data["body"],
            lead=lead,
        )
        output = OutboundEmailSerializer(email_record)
        return Response(output.data, status=status.HTTP_202_ACCEPTED)