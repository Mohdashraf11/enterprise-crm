from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.activities.models import Activity
from apps.activities.serializers import (
    ActivityCreateSerializer,
    ActivitySerializer,
    ActivityUpdateSerializer,
)
from apps.activities.services import create_activity, update_activity
from apps.audit.services import log_audit_event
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


class ActivityListCreateAPIView(APIView):
    permission_classes = [IsOrganizationMember]

    @extend_schema(
        parameters=[
            ORG_HEADER,
            OpenApiParameter(name="activity_type", type=str, required=False),
            OpenApiParameter(name="is_completed", type=bool, required=False),
        ],
        responses={200: ActivitySerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        queryset = Activity.objects.select_related(
            "assigned_to", "created_by"
        ).filter(organization=request.organization)

        activity_type = request.query_params.get("activity_type")
        if activity_type:
            normalized_type = activity_type.upper()
            if normalized_type not in Activity.ActivityType.values:
                raise ValidationError(
                    {"activity_type": f"Invalid activity_type '{activity_type}'."}
                )
            queryset = queryset.filter(activity_type=normalized_type)

        is_completed = request.query_params.get("is_completed")
        if is_completed is not None:
            normalized_flag = is_completed.lower()
            if normalized_flag in {"true", "1"}:
                queryset = queryset.filter(is_completed=True)
            elif normalized_flag in {"false", "0"}:
                queryset = queryset.filter(is_completed=False)
            else:
                raise ValidationError(
                    {"is_completed": "Must be a boolean (true or false)."}
                )

        return Response(
            ActivitySerializer(queryset, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        parameters=[ORG_HEADER],
        request=ActivityCreateSerializer,
        responses={201: ActivitySerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ActivityCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        activity = create_activity(
            organization=request.organization,
            created_by=request.user,
            data=serializer.validated_data,
        )
        return Response(
            ActivitySerializer(activity).data,
            status=status.HTTP_201_CREATED,
        )


class ActivityDetailAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsOrganizationManagerOrAbove()]
        return [IsOrganizationMember()]

    def _get_activity(self, request: Request, activity_id) -> Activity:
        return get_object_or_404(
            Activity.objects.select_related("assigned_to", "created_by"),
            id=activity_id,
            organization=request.organization,
        )

    @extend_schema(parameters=[ORG_HEADER], responses={200: ActivitySerializer})
    def get(self, request: Request, activity_id) -> Response:
        activity = self._get_activity(request, activity_id)
        return Response(ActivitySerializer(activity).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=ActivityUpdateSerializer,
        responses={200: ActivitySerializer},
    )
    def patch(self, request: Request, activity_id) -> Response:
        activity = self._get_activity(request, activity_id)
        serializer = ActivityUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        activity = update_activity(
            activity=activity,
            data=serializer.validated_data,
            actor=request.user,
        )
        return Response(ActivitySerializer(activity).data, status=status.HTTP_200_OK)

    @extend_schema(parameters=[ORG_HEADER], responses={204: None})
    def delete(self, request: Request, activity_id) -> Response:
        activity = self._get_activity(request, activity_id)
        with transaction.atomic():
            log_audit_event(
                organization=request.organization,
                actor=request.user,
                action="activity.deleted",
                entity_type="activity",
                entity_id=activity.id,
                metadata={
                    "activity_type": activity.activity_type,
                    "subject": activity.subject,
                },
            )
            activity.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)