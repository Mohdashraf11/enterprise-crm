from uuid import UUID
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import BasePermission
from apps.organizations.models import OrganizationMember


def get_active_membership(request) -> OrganizationMember:
    """
    Resolves the active Organization from the X-Organization-ID header
    and verifies the authenticated user is an active member of it.
    Caches the result on the request object to avoid duplicate DB queries.
    """
    if hasattr(request, "membership") and request.membership is not None:
        return request.membership

    org_id = request.headers.get("X-Organization-ID")
    if not org_id:
        raise ValidationError(
            {"detail": "Missing required header: X-Organization-ID."}
        )

    try:
        UUID(org_id)
    except ValueError:
        raise ValidationError({"detail": "Invalid X-Organization-ID format."})

    membership = (
        OrganizationMember.objects.select_related("organization")
        .filter(
            organization_id=org_id,
            user=request.user,
            is_active=True,
            organization__is_active=True,
        )
        .first()
    )

    if not membership:
        raise PermissionDenied(
            "You do not have active access to this organization."
        )

    # Attach to request so downstream views and services can reuse them
    request.membership = membership
    request.organization = membership.organization
    return membership


class IsOrganizationMember(BasePermission):
    """Allows access to any active member of the requested organization."""

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        get_active_membership(request)
        return True


class IsOrganizationManagerOrAbove(BasePermission):
    """Allows OWNER, ADMIN, or MANAGER roles."""

    ALLOWED_ROLES = {
        OrganizationMember.Role.OWNER,
        OrganizationMember.Role.ADMIN,
        OrganizationMember.Role.MANAGER,
    }

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request)
        return membership.role in self.ALLOWED_ROLES


class IsOrganizationAdminOrOwner(BasePermission):
    """Allows only OWNER or ADMIN roles."""

    ALLOWED_ROLES = {
        OrganizationMember.Role.OWNER,
        OrganizationMember.Role.ADMIN,
    }

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        membership = get_active_membership(request)
        return membership.role in self.ALLOWED_ROLES