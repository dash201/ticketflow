from contextlib import suppress
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from . import services
from .models import Ticket
from .state_machine import InvalidTransition

AUTO_CLOSE_AFTER = timedelta(days=7)


@shared_task
def close_resolved_tickets() -> None:
    """Ferme les tickets résolus depuis 7 jours. Lancée toutes les heures par Celery beat."""
    tickets = Ticket.objects.filter(
        status=Ticket.Status.RESOLVED, resolved_at__lte=timezone.now() - AUTO_CLOSE_AFTER
    )
    for ticket in tickets:
        with suppress(InvalidTransition):  # rouvert ou fermé par quelqu'un entre-temps
            services.change_status(ticket=ticket, new_status=Ticket.Status.CLOSED, changed_by=None)
