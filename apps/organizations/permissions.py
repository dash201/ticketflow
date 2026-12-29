from rest_framework.permissions import BasePermission

from .models import Membership


class IsOrgAdmin(BasePermission):
    """Réserve l'accès aux ADMIN de l'organisation consultée."""

    message = "Seul un admin de l'organisation peut faire cette action."

    def has_object_permission(self, request, view, obj):
        return request.user.get_role(obj) == Membership.Role.ADMIN
