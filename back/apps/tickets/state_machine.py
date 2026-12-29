"""Workflow des tickets : quelles transitions existent, et qui peut les faire."""

from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.organizations.models import Membership

from .models import Ticket

AGENT, ADMIN = Membership.Role.AGENT, Membership.Role.ADMIN
AUTHOR = 'AUTHOR'  # la personne qui a créé le ticket, quel que soit son rôle
SYSTEM = 'SYSTEM'  # les tâches automatiques

S = Ticket.Status

TRANSITIONS = {
    (S.NEW, S.OPEN): {AGENT, ADMIN},
    (S.OPEN, S.PENDING): {AGENT, ADMIN},
    (S.OPEN, S.RESOLVED): {AGENT, ADMIN},
    (S.PENDING, S.OPEN): {AGENT, ADMIN, AUTHOR},
    (S.PENDING, S.RESOLVED): {AGENT, ADMIN},
    (S.RESOLVED, S.OPEN): {AUTHOR},
    (S.RESOLVED, S.CLOSED): {AGENT, ADMIN, SYSTEM},
    (S.CLOSED, S.OPEN): {ADMIN},
}


class InvalidTransition(ValidationError):
    """La transition n'existe pas dans le workflow (400)."""

    def __init__(self, source, target):
        super().__init__({'error': f"Transition de '{source}' vers '{target}' non autorisée"})


class TransitionForbidden(PermissionDenied):
    """La transition existe, mais pas pour cet utilisateur (403)."""

    default_detail = 'Votre rôle ne permet pas ce changement de statut.'


def validate(source: str, target: str, *, role: str, is_author: bool = False) -> None:
    allowed = TRANSITIONS.get((source, target))
    if allowed is None:
        raise InvalidTransition(source, target)
    if role not in allowed and not (is_author and AUTHOR in allowed):
        raise TransitionForbidden()
