"""Emails envoyés aux personnes concernées par un ticket.

Seuls les membres actuels de l'organisation en reçoivent, jamais l'auteur de l'action.
"""

from django.conf import settings
from django.db.models import Q, QuerySet

from apps.accounts.emails import queue_email
from apps.accounts.models import User
from apps.organizations.models import Membership

from .models import Comment, Ticket


def notify_new_ticket(ticket: Ticket) -> None:
    """Prévient les agents quand un client crée un ticket."""
    if ticket.created_by.get_role(ticket.organization) != Membership.Role.CLIENT:
        return
    agents = _members(ticket).filter(role=Membership.Role.AGENT)
    # L'agent assigné automatiquement reçoit déjà l'email d'assignation.
    _send(
        ticket,
        agents.exclude(user=ticket.assigned_to_id),
        f'Nouveau ticket de {ticket.created_by.email} :\n\n{ticket.description}',
    )


def notify_assignment(ticket: Ticket, *, changed_by: User | None) -> None:
    if ticket.assigned_to is None or ticket.assigned_to == changed_by:
        return
    _send(ticket, _members(ticket).filter(user=ticket.assigned_to), 'Ce ticket vous a été assigné.')


def notify_status(ticket: Ticket, *, changed_by: User | None) -> None:
    """Prévient l'auteur du ticket."""
    if ticket.created_by == changed_by:
        return
    _send(
        ticket,
        _members(ticket).filter(user=ticket.created_by),
        f'Nouveau statut de votre ticket : {ticket.get_status_display()}.',
    )


def notify_comment(comment: Comment) -> None:
    """Prévient l'auteur du ticket, l'agent assigné et les personnes qui ont déjà commenté."""
    ticket = comment.ticket
    participants = Q(user__in=(ticket.created_by_id, ticket.assigned_to_id)) | Q(
        user__in=ticket.comments.values('author')
    )
    recipients = _members(ticket).filter(participants).exclude(user=comment.author)
    if comment.is_internal:
        recipients = recipients.exclude(role=Membership.Role.CLIENT)
    _send(ticket, recipients, f'{comment.author.email} a commenté :\n\n{comment.body}')


def _members(ticket: Ticket) -> QuerySet[Membership]:
    return ticket.organization.memberships.filter(user__is_active=True)


def _send(ticket: Ticket, recipients: QuerySet[Membership], text: str) -> None:
    organization = ticket.organization
    link = f'{settings.FRONTEND_URL}/organizations/{organization.slug}/tickets/{ticket.number}'
    # Un email par personne : personne ne voit l'adresse des autres.
    for email in recipients.values_list('user__email', flat=True):
        queue_email(
            subject=f'[{organization.name}] {ticket.reference} : {ticket.subject}',
            message=f'{text}\n\n{link}',
            recipient=email,
        )
