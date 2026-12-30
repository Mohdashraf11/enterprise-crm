import uuid

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIRequestFactory

from apps.organizations.models import Organization
from apps.organizations.permissions import (
    IsOrganizationAdminOrOwner,
    IsOrganizationManagerOrAbove,
    IsOrganizationMember,
)

User = get_user_model()


def _make_request(user, org=None):
    factory = APIRequestFactory()
    request = factory.get("/")
    request.user = user
    request.organization = org
    return request


@pytest.mark.django_db
def test_org_permissions_raise_without_org_header():
    user = User.objects.create_user(
        email=f"perm_{uuid.uuid4().hex[:8]}@example.com",
        password="StrongPassword123!",
    )
    req = _make_request(user, org=None)

    for perm_cls in (
        IsOrganizationMember,
        IsOrganizationManagerOrAbove,
        IsOrganizationAdminOrOwner,
    ):
        with pytest.raises(ValidationError):
            perm_cls().has_permission(req, None)


@pytest.mark.django_db
def test_org_permissions_deny_anonymous():
    org = Organization.objects.create(name=f"Org {uuid.uuid4().hex[:6]}")
    factory = APIRequestFactory()
    req = factory.get("/")
    req.organization = org
    req.user = AnonymousUser()

    assert IsOrganizationMember().has_permission(req, None) is False