from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.contacts.models import Contact
from apps.contacts.serializers import (
    ContactCreateSerializer,
    ContactSerializer,
    ContactUpdateSerializer,
)
from apps.contacts.services import create_contact, update_contact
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


class ContactListCreateAPIView(APIView):
    permission_classes = [IsOrganizationMember]

    @extend_schema(parameters=[ORG_HEADER], responses={200: ContactSerializer(many=True)})
    def get(self, request: Request) -> Response:
        queryset = Contact.objects.select_related("owner", "created_by").filter(
            organization=request.organization
        )
        return Response(ContactSerializer(queryset, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=ContactCreateSerializer,
        responses={201: ContactSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ContactCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        contact = create_contact(
            organization=request.organization,
            created_by=request.user,
            data=serializer.validated_data,
        )
        return Response(ContactSerializer(contact).data, status=status.HTTP_201_CREATED)


class ContactDetailAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsOrganizationManagerOrAbove()]
        return [IsOrganizationMember()]

    def _get_contact(self, request: Request, contact_id) -> Contact:
        return get_object_or_404(
            Contact.objects.select_related("owner", "created_by"),
            id=contact_id,
            organization=request.organization,
        )

    @extend_schema(parameters=[ORG_HEADER], responses={200: ContactSerializer})
    def get(self, request: Request, contact_id) -> Response:
        contact = self._get_contact(request, contact_id)
        return Response(ContactSerializer(contact).data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[ORG_HEADER],
        request=ContactUpdateSerializer,
        responses={200: ContactSerializer},
    )
    def patch(self, request: Request, contact_id) -> Response:
        contact = self._get_contact(request, contact_id)
        serializer = ContactUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        contact = update_contact(contact=contact, data=serializer.validated_data)
        return Response(ContactSerializer(contact).data, status=status.HTTP_200_OK)

    @extend_schema(parameters=[ORG_HEADER], responses={204: None})
    def delete(self, request: Request, contact_id) -> Response:
        contact = self._get_contact(request, contact_id)
        contact.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)