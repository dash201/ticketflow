"""Emails envoyés aux personnes concernées par un ticket.

Seuls les membres actuels de l'organisation en reçoivent, et le client sans compte qui a ouvert
le ticket. Jamais l'auteur de l'action.
"""

from django.conf import settings
from django.db.models import Q, QuerySet

from apps.accounts.emails import queue_email
from apps.accounts.models import User
from apps.organizations.models import Membership

from . import guests
from .models import Comment, Ticket


def notify_new_ticket(ticket: Ticket) -> None:
    """Prévient les agents quand un client crée un ticket."""
    if ticket.created_by is None:
        _confirm_to_guest(ticket)
    elif ticket.created_by.get_role(ticket.organization) != Membership.Role.CLIENT:
        return
    agents = _members(ticket).filter(role=Membership.Role.AGENT)
    # L'agent assigné automatiquement reçoit déjà l'email d'assignation.
    _send(
        ticket,
        agents.exclude(user=ticket.assigned_to_id),
        f'Nouveau ticket de {ticket.requester_email} :\n\n{ticket.description}',
    )


def notify_assignment(ticket: Ticket, *, changed_by: User | None) -> None:
    if ticket.assigned_to is None or ticket.assigned_to == changed_by:
        return
    _send(ticket, _members(ticket).filter(user=ticket.assigned_to), 'Ce ticket vous a été assigné.')


def notify_status(ticket: Ticket, *, changed_by: User | None, by_guest: bool = False) -> None:
    """Prévient l'auteur du ticket."""
    text = f'Nouveau statut de votre ticket : {ticket.get_status_display()}.'
    if ticket.created_by is None:
        if not by_guest:
            _send_to_guest(ticket, text)
        return
    if ticket.created_by == changed_by:
        return
    _send(ticket, _members(ticket).filter(user=ticket.created_by), text)


def notify_comment(comment: Comment) -> None:
    """Prévient l'auteur du ticket, l'agent assigné et les personnes qui ont déjà commenté."""
    ticket = comment.ticket
    participants = Q(user__in=(ticket.created_by_id, ticket.assigned_to_id)) | Q(
        user__in=ticket.comments.values('author')
    )
    recipients = _members(ticket).filter(participants)
    if comment.author:
        recipients = recipients.exclude(user=comment.author)
    if comment.is_internal:
        recipients = recipients.exclude(role=Membership.Role.CLIENT)
    elif ticket.created_by is None and not comment.by_guest:
        # Sans l'adresse de l'agent : le client sans compte n'est pas membre de l'organisation.
        _send_to_guest(ticket, f'Vous avez une réponse :\n\n{comment.body}')
    _send(ticket, recipients, f'{comment.author_email} a commenté :\n\n{comment.body}')


def _confirm_to_guest(ticket: Ticket) -> None:
    """Envoie le lien de suivi. N'importe qui peut saisir l'adresse d'un autre dans le formulaire :
    l'email ne reprend donc rien de ce qui a été saisi, pour ne pas servir à envoyer du spam.
    """
    queue_email(
        subject=f'[{ticket.organization.name}] Demande {ticket.reference} bien reçue',
        message=(
            'Nous avons bien reçu votre demande. Pour la suivre et y répondre, ouvrez ce lien :\n'
            f'{guests.make_link(ticket)}\n\n'
            'Ce lien est personnel : ne le partagez pas. '
            "Si vous n'avez rien demandé, ignorez cet email."
        ),
        recipient=ticket.guest_email,
    )


def _send_to_guest(ticket: Ticket, text: str) -> None:
    queue_email(
        subject=_subject(ticket),
        message=f'{text}\n\n{guests.make_link(ticket)}',
        recipient=ticket.guest_email,
    )


def _subject(ticket: Ticket) -> str:
    return f'[{ticket.organization.name}] {ticket.reference} : {ticket.subject}'


def _members(ticket: Ticket) -> QuerySet[Membership]:
    return ticket.organization.memberships.filter(user__is_active=True)


def _send(ticket: Ticket, recipients: QuerySet[Membership], text: str) -> None:
    link = f'{settings.FRONTEND_URL}/organizations/{ticket.organization.slug}/tickets/{ticket.number}'
    # Un email par personne : personne ne voit l'adresse des autres.
    for email in recipients.values_list('user__email', flat=True):
        queue_email(
            subject=_subject(ticket),
            message=f'{text}\n\n{link}',
            recipient=email,
        )
