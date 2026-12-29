from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.organizations.models import Membership, Organization
from apps.organizations.services import create_organization
from apps.tickets import services
from apps.tickets.models import Ticket

PASSWORD = 'Demo-ticketflow-2026'
S, P, Role = Ticket.Status, Ticket.Priority, Membership.Role

ORGANIZATIONS = (('Acme', 'acme'), ('Globex', 'globex'))
MEMBERS = (
    ('admin', 'Alice', Role.ADMIN),
    ('agent1', 'Bruno', Role.AGENT),
    ('agent2', 'Chloé', Role.AGENT),
    ('client1', 'David', Role.CLIENT),
    ('client2', 'Emma', Role.CLIENT),
)
# (sujet, priorité, client, statuts traversés après NEW)
TICKETS = (
    ('Impossible de me connecter', P.URGENT, 'client1', ()),
    ('Erreur lors du paiement', P.HIGH, 'client2', (S.OPEN,)),
    ('Modifier mon adresse de facturation', P.LOW, 'client1', (S.OPEN, S.PENDING)),
    ('Export des données incomplet', P.MEDIUM, 'client2', (S.OPEN, S.RESOLVED)),
    ('Question sur mon abonnement', P.LOW, 'client1', (S.OPEN, S.RESOLVED, S.CLOSED)),
)


class Command(BaseCommand):
    help = 'Crée 2 organisations de démonstration avec leurs membres et leurs tickets.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Les comptes de démo ont un mot de passe public : refusé hors développement.')

        # Les adresses sont fictives : inutile de remplir la console de notifications.
        email_backend = settings.EMAIL_BACKEND
        settings.EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'
        try:
            for name, slug in ORGANIZATIONS:
                if Organization.objects.filter(slug=slug).exists():
                    self.stdout.write(f'{name} existe déjà, rien à faire.')
                    continue
                for email, role in self.create_demo(name, slug):
                    self.stdout.write(f'{name:8} {role:8} {email}')
        finally:
            settings.EMAIL_BACKEND = email_backend
        self.stdout.write(self.style.SUCCESS(f'Mot de passe de tous les comptes : {PASSWORD}'))

    @transaction.atomic
    def create_demo(self, name, slug):
        users = {}
        for login, first_name, role in MEMBERS:
            users[login] = User.objects.create_user(
                email=f'{login}@{slug}.example.com', password=PASSWORD, first_name=first_name
            )
            if role == Role.ADMIN:
                organization = create_organization(owner=users[login], name=name, slug=slug)
            else:
                organization.memberships.create(user=users[login], role=role)

        for index, (subject, priority, client, statuses) in enumerate(TICKETS):
            agent = users[f'agent{index % 2 + 1}']
            ticket = services.create_ticket(
                organization=organization,
                created_by=users[client],
                subject=subject,
                description=f'{subject}. Pouvez-vous m’aider ?',
                priority=priority,
            )
            for status in statuses:
                services.change_status(ticket=ticket, new_status=status, changed_by=agent)
            if statuses:
                services.add_comment(ticket=ticket, author=agent, body='Bonjour, je regarde votre demande.')
                services.add_comment(
                    ticket=ticket, author=agent, body='Déjà signalé le mois dernier.', is_internal=True
                )
        return [(users[login].email, role) for login, _, role in MEMBERS]
