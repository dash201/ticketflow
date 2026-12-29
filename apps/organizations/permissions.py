from rest_framework.permissions import BasePermission

from .models import Membership


class OrgRolePermission(BasePermission):
    """Vérifie le rôle de l'utilisateur dans l'organisation de l'objet, ou dans l'objet lui-même."""

    roles = ()

    def has_object_permission(self, request, view, obj):
        organization = getattr(obj, 'organization', obj)
        return request.user.get_role(organization) in self.roles


class IsOrgAdmin(OrgRolePermission):
    message = "Seul un admin de l'organisation peut faire cette action."
    roles = (Membership.Role.ADMIN,)


class IsOrgStaff(OrgRolePermission):
    message = "Seuls les agents et les admins de l'organisation peuvent faire cette action."
    roles = (Membership.Role.ADMIN, Membership.Role.AGENT)
