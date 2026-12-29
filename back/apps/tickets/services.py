from datetime import timedelta

from django.db import transaction
from django.db.models import F, Max, Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.organizations.models import Membership, Organization

from . import notifications, state_machine
from .models import Comment, Ticket, TicketHistory

STAFF_ROLES = (Membership.Role.AGENT, Membership.Role.ADMIN)
COMMENT_EDIT_WINDOW = timedelta(minutes=15)


@transaction.atomic
def create_ticket(
    *,
    organization: Organization,
    created_by: User,
    subject: str,
    description: str,
    priority: str = Ticket.Priority.MEDIUM,
) -> Ticket:
    ticket = Ticket.objects.create(
        organization=organization,
        number=next_ticket_number(organization),
        subject=subject,
        description=description,
        priority=priority,
        created_by=created_by,
    )
    _record(ticket, TicketHistory.Field.STATUS, None, ticket.status, created_by)
    if organization.auto_assign and (agent := _next_agent(organization)):
        _assign(ticket, agent, changed_by=None)
    notifications.notify_new_ticket(ticket)
    return ticket


def next_ticket_number(organization: Organization) -> int:
    """Numéro suivant dans l'organisation. À appeler dans la transaction qui crée le ticket.

    Le verrou sur l'organisation fait attendre les créations simultanées, qui obtiendraient
    sinon le même numéro.
    """
    Organization.objects.select_for_update(no_key=True).get(pk=organization.pk)
    last = Ticket.all_objects.filter(organization=organization).aggregate(last=Max('number'))['last']
    return (last or 0) + 1


@transaction.atomic
def update_ticket(*, ticket: Ticket, changed_by: User, **changes) -> Ticket:
    """Modifie le sujet, la description ou la priorité."""
    ticket = _lock(ticket)
    old_priority = ticket.priority
    for field, value in changes.items():
        setattr(ticket, field, value)
    ticket.save(update_fields=[*changes, 'updated_at'])
    _record(ticket, TicketHistory.Field.PRIORITY, old_priority, ticket.priority, changed_by)
    return ticket


@transaction.atomic
def change_status(*, ticket: Ticket, new_status: str, changed_by: User | None) -> Ticket:
    """Applique une transition du workflow. `changed_by` est vide pour une tâche automatique."""
    ticket = _lock(ticket)
    old_status = ticket.status
    role = changed_by.get_role(ticket.organization) if changed_by else state_machine.SYSTEM
    state_machine.validate(
        old_status,
        new_status,
        role=role,
        is_author=changed_by is not None and ticket.created_by_id == changed_by.pk,
    )
    ticket.status = new_status
    if new_status == Ticket.Status.RESOLVED:
        ticket.resolved_at = timezone.now()
    elif new_status == Ticket.Status.OPEN:
        ticket.resolved_at = None
    ticket.save(update_fields=['status', 'resolved_at', 'updated_at'])
    _record(ticket, TicketHistory.Field.STATUS, old_status, new_status, changed_by)
    notifications.notify_status(ticket, changed_by=changed_by)
    if old_status == Ticket.Status.NEW and ticket.assigned_to_id is None:
        _assign(ticket, changed_by, changed_by=changed_by)  # l'agent prend le ticket en charge
    return ticket


@transaction.atomic
def assign_ticket(*, ticket: Ticket, agent_id, changed_by: User) -> Ticket:
    """Assigne le ticket à un agent ou admin de l'organisation, ou le désassigne avec None."""
    ticket = _lock(ticket)
    agent = None
    if agent_id is not None:
        membership = ticket.organization.memberships.filter(
            user_id=agent_id, user__is_active=True, role__in=STAFF_ROLES
        ).select_related('user').first()
        if membership is None:
            raise ValidationError(
                {'agent_id': "Cette personne n'est ni agent ni admin de l'organisation."}
            )
        agent = membership.user
    _assign(ticket, agent, changed_by=changed_by)
    return ticket


def delete_ticket(*, ticket: Ticket) -> None:
    """Suppression logique : le ticket disparaît de l'API mais reste en base."""
    ticket.is_deleted = True
    ticket.save(update_fields=['is_deleted', 'updated_at'])


@transaction.atomic
def release_tickets(*, organization: Organization, agent: User, changed_by: User) -> None:
    """Désassigne les tickets en cours d'une personne qui ne peut plus les traiter."""
    for ticket in organization.tickets.filter(assigned_to=agent).exclude(status=Ticket.Status.CLOSED):
        _assign(ticket, None, changed_by=changed_by)


@transaction.atomic
def add_comment(*, ticket: Ticket, author: User, body: str, is_internal: bool = False) -> Comment:
    if is_internal and author.get_role(ticket.organization) not in STAFF_ROLES:
        raise PermissionDenied('Seuls les agents et les admins peuvent écrire un commentaire interne.')
    comment = Comment.objects.create(ticket=ticket, author=author, body=body, is_internal=is_internal)
    ticket = _lock(ticket)
    is_answer = ticket.created_by_id == author.pk and not is_internal
    if is_answer and ticket.status == Ticket.Status.PENDING:
        change_status(ticket=ticket, new_status=Ticket.Status.OPEN, changed_by=author)
    notifications.notify_comment(comment)
    return comment


def update_comment(*, comment: Comment, body: str, changed_by: User) -> Comment:
    if comment.author_id != changed_by.pk:
        raise PermissionDenied("Seul l'auteur peut modifier son commentaire.")
    if timezone.now() - comment.created_at > COMMENT_EDIT_WINDOW:
        raise PermissionDenied('Un commentaire ne peut plus être modifié après 15 minutes.')
    comment.body = body
    comment.save(update_fields=['body', 'updated_at'])
    return comment


def delete_comment(*, comment: Comment, deleted_by: User) -> None:
    """Suppression logique, par l'auteur ou un admin."""
    is_author = comment.author_id == deleted_by.pk
    if not is_author and deleted_by.get_role(comment.ticket.organization) != Membership.Role.ADMIN:
        raise PermissionDenied("Seuls l'auteur ou un admin peuvent supprimer ce commentaire.")
    comment.is_deleted = True
    comment.save(update_fields=['is_deleted', 'updated_at'])


def get_timeline(*, ticket: Ticket, role: str) -> list[Comment | TicketHistory]:
    """Commentaires visibles pour ce rôle et changements du ticket, du plus ancien au plus récent."""
    changes = ticket.history.select_related('changed_by')
    comments = ticket.comments.visible_to(role).select_related('author')
    return sorted([*changes, *comments], key=lambda entry: entry.created_at)


def _lock(ticket: Ticket) -> Ticket:
    """Relit le ticket en le verrouillant, pour que deux changements simultanés se suivent."""
    return Ticket.objects.select_for_update().get(pk=ticket.pk)


def _assign(ticket: Ticket, agent: User | None, *, changed_by: User | None) -> None:
    old_agent = ticket.assigned_to
    if agent == old_agent:
        return
    ticket.assigned_to = agent
    ticket.save(update_fields=['assigned_to', 'updated_at'])
    _record(
        ticket,
        TicketHistory.Field.ASSIGNED_TO,
        old_agent and old_agent.email,
        agent and agent.email,
        changed_by,
    )
    notifications.notify_assignment(ticket, changed_by=changed_by)


def _next_agent(organization: Organization) -> User | None:
    """Agent dont le dernier ticket reçu est le plus ancien : chacun son tour."""
    membership = (
        organization.memberships.filter(role=Membership.Role.AGENT, user__is_active=True)
        .annotate(last_ticket=Max(
            'user__assigned_tickets__number',
            filter=Q(user__assigned_tickets__organization=organization),
        ))
        .order_by(F('last_ticket').asc(nulls_first=True), 'joined_at')
        .select_related('user')
        .first()
    )
    return membership and membership.user


def _record(ticket: Ticket, field: str, old_value, new_value, changed_by: User | None) -> None:
    if old_value != new_value:
        TicketHistory.objects.create(
            ticket=ticket, field=field, old_value=old_value, new_value=new_value, changed_by=changed_by
        )
