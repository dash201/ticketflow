"""Tickets ouverts sans compte : lien de suivi secret, et rattachement à un compte."""

from django.conf import settings
from django.core import signing
from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.organizations.models import Membership

from .models import Comment, Ticket, TicketHistory

# Le token est l'identifiant du ticket signé avec SECRET_KEY. Rien n'est stocké : chaque email
# contient le même lien, et une fuite de la base ne permet pas de le fabriquer.
_signer = signing.Signer(salt='apps.tickets.guests', sep='.')


def make_link(ticket: Ticket) -> str:
    return f'{settings.FRONTEND_URL}/suivi/{_signer.sign(str(ticket.pk))}'


def get_ticket(token: str) -> Ticket | None:
    """Ticket ouvert par ce lien, ou None. Un ticket rattaché à un compte n'est plus accessible ainsi."""
    try:
        pk = _signer.unsign(token)
    except signing.BadSignature:
        return None
    return Ticket.objects.select_related('organization').filter(pk=pk, created_by=None).first()


@transaction.atomic
def claim_tickets(*, ticket: Ticket, user: User) -> None:
    """Rattache au compte toutes les demandes envoyées avec son email.

    L'inscription ne vérifie pas l'adresse : c'est le lien du ticket, reçu par email,
    qui prouve qu'elle appartient bien à cette personne.
    """
    if ticket.guest_email != user.email:
        raise ValidationError(
            {'detail': 'Cette demande a été envoyée avec une autre adresse email que celle du compte.'}
        )
    tickets = list(Ticket.all_objects.select_for_update().filter(guest_email=user.email))
    TicketHistory.objects.filter(ticket__in=tickets, by_guest=True).update(
        changed_by=user, by_guest=False
    )
    Comment.all_objects.filter(ticket__in=tickets, author=None).update(author=user)
    Ticket.all_objects.filter(pk__in=[item.pk for item in tickets]).update(
        created_by=user, guest_name='', guest_email=''
    )
    for organization_id in {item.organization_id for item in tickets}:
        Membership.objects.get_or_create(
            user=user,
            organization_id=organization_id,
            defaults={'role': Membership.Role.CLIENT},
        )
