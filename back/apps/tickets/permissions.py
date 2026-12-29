from rest_framework.permissions import BasePermission

from apps.organizations.models import Membership

from .models import Ticket


class CanEditTicket(BasePermission):
    """Autorise l'auteur du ticket, l'agent assigné et les admins de l'organisation."""

    message = "Seuls l'auteur, l'agent assigné ou un admin peuvent modifier ce ticket."

    def has_object_permission(self, request, view, obj):
        if not isinstance(obj, Ticket):
            return True  # premier contrôle, sur l'organisation : le ticket n'est pas encore connu
        return (
            request.user.pk in (obj.created_by_id, obj.assigned_to_id)
            or view.organization.role == Membership.Role.ADMIN
        )
