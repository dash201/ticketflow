from django.db import transaction
from django.db.models import Max

from apps.accounts.models import User
from apps.organizations.models import Organization

from .models import Ticket


def next_ticket_number(organization: Organization) -> int:
    """Numéro suivant dans l'organisation. À appeler dans la transaction qui crée le ticket.

    Le verrou sur l'organisation fait attendre les créations simultanées, qui obtiendraient
    sinon le même numéro.
    """
    Organization.objects.select_for_update(no_key=True).get(pk=organization.pk)
    last = Ticket.all_objects.filter(organization=organization).aggregate(last=Max('number'))['last']
    return (last or 0) + 1


@transaction.atomic
def create_ticket(
    *,
    organization: Organization,
    created_by: User,
    subject: str,
    description: str,
    priority: str = Ticket.Priority.MEDIUM,
) -> Ticket:
    return Ticket.objects.create(
        organization=organization,
        number=next_ticket_number(organization),
        subject=subject,
        description=description,
        priority=priority,
        created_by=created_by,
    )
