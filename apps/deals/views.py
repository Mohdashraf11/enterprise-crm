from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.deals.models import Deal
from apps.deals.serializers import (
    DealCreateSerializer,
    DealSerializer,
    DealUpdateSerializer,
)
from apps.deals.services import create_deal, update_deal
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


class DealListCreateAPIView(APIView):
    permission_classes = [IsOrganizationMember]

    @extend_schema(
        parameters=[
            ORG_HEADER,
            OpenApiParameter(name="stage", type=str, required=False),
        ],
        responses={200: DealSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        queryset = Deal.objects.select_related(
            "contact", "owner", "created_by"
        ).filter(organization=request.organization)

        stage = request.query_params.get("stage")
        if stage:
            queryset = queryset.filter(stage=stage.upper())

        return Response(DealSerializer(queryset, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=DealCreateSerializer,
        responses={201: DealSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = DealCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        deal = create_deal(
            organization=request.organization,
            created_by=request.user,
            data=serializer.validated_data,
        )
        return Response(DealSerializer(deal).data, status=status.HTTP_201_CREATED)


class DealDetailAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsOrganizationManagerOrAbove()]
        return [IsOrganizationMember()]

    def _get_deal(self, request: Request, deal_id) -> Deal:
        return get_object_or_404(
            Deal.objects.select_related("contact", "owner", "created_by"),
            id=deal_id,
            organization=request.organization,
        )

    @extend_schema(parameters=[ORG_HEADER], responses={200: DealSerializer})
    def get(self, request: Request, deal_id) -> Response:
        deal = self._get_deal(request, deal_id)
        return Response(DealSerializer(deal).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=DealUpdateSerializer,
        responses={200: DealSerializer},
    )
    def patch(self, request: Request, deal_id) -> Response:
        deal = self._get_deal(request, deal_id)
        serializer = DealUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        deal = update_deal(deal=deal, data=serializer.validated_data)
        return Response(DealSerializer(deal).data, status=status.HTTP_200_OK)

    @extend_schema(parameters=[ORG_HEADER], responses={204: None})
    def delete(self, request: Request, deal_id) -> Response:
        deal = self._get_deal(request, deal_id)
        deal.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)