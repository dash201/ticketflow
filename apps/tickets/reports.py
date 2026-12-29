"""Statistiques et export des tickets d'une organisation."""

import csv
from collections.abc import Iterable
from datetime import datetime
from typing import TextIO
from zoneinfo import ZoneInfo

from django.db.models import Avg, Count, F, QuerySet

from apps.accounts.models import User
from apps.organizations.models import Organization

from .models import Ticket

OPEN_STATUSES = (Ticket.Status.NEW, Ticket.Status.OPEN, Ticket.Status.PENDING)
CSV_HEADER = ('Référence', 'Sujet', 'Statut', 'Priorité', 'Créé par', 'Assigné à', 'Créé le', 'Résolu le')


def get_dashboard(organization: Organization) -> dict:
    tickets = organization.tickets.all()
    open_tickets = tickets.filter(status__in=OPEN_STATUSES)
    average = tickets.filter(resolved_at__isnull=False).aggregate(
        value=Avg(F('resolved_at') - F('created_at'))
    )['value']
    return {
        'open_tickets': open_tickets.count(),
        'tickets_by_status': _count_by(tickets, 'status', Ticket.Status.values),
        'open_tickets_by_priority': _count_by(open_tickets, 'priority', Ticket.Priority.values),
        'average_resolution_hours': average and round(average.total_seconds() / 3600, 1),
        'most_active_agents': _most_active_agents(tickets),
    }


def _count_by(tickets: QuerySet, field: str, values: Iterable[str]) -> dict[str, int]:
    counts = dict(tickets.order_by().values_list(field).annotate(Count('pk')))
    return {value: counts.get(value, 0) for value in values}


def _most_active_agents(tickets: QuerySet, limit: int = 5) -> list[dict]:
    """Agents qui ont résolu le plus de tickets."""
    counts = (
        tickets.filter(resolved_at__isnull=False, assigned_to__isnull=False)
        .values('assigned_to')
        .annotate(resolved=Count('pk'))
        .order_by('-resolved', 'assigned_to')[:limit]
    )
    users = User.objects.in_bulk([row['assigned_to'] for row in counts])
    return [{'user': users[row['assigned_to']], 'resolved_tickets': row['resolved']} for row in counts]


def write_csv(organization: Organization, tickets: Iterable[Ticket], file: TextIO) -> None:
    timezone = ZoneInfo(organization.timezone)
    file.write('\ufeff')  # sans cette marque, Excel affiche mal les accents
    writer = csv.writer(file, delimiter=';')
    writer.writerow(CSV_HEADER)
    for ticket in tickets:
        writer.writerow([_safe(value) for value in (
            ticket.reference,
            ticket.subject,
            ticket.get_status_display(),
            ticket.get_priority_display(),
            ticket.created_by.email,
            ticket.assigned_to.email if ticket.assigned_to else '',
            _format_date(ticket.created_at, timezone),
            _format_date(ticket.resolved_at, timezone),
        )])


def _format_date(value: datetime | None, timezone: ZoneInfo) -> str:
    return value.astimezone(timezone).strftime('%Y-%m-%d %H:%M') if value else ''


def _safe(value: str) -> str:
    """Empêche un tableur d'exécuter comme formule un texte saisi par un client."""
    return f"'{value}" if value.startswith(('=', '+', '-', '@', '\t', '\r')) else value
