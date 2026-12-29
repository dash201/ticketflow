from apps.organizations.tests.base import OrganizationAPITestCase, Role, User, detail_url
from apps.tickets import services

__all__ = ['Role', 'TicketAPITestCase', 'User', 'detail_url']


class TicketAPITestCase(OrganizationAPITestCase):
    """Organisation « acme » avec un membre de chaque rôle, et une organisation voisine."""

    def setUp(self):
        super().setUp()
        self.agent = User.objects.create_user(email='agent@example.com')
        self.customer = User.objects.create_user(email='customer@example.com')
        self.acme = self.create_organization(
            'acme', ADMIN=self.alice, AGENT=self.agent, CLIENT=self.customer
        )
        self.admin = self.alice
        self.globex = self.create_organization('globex')
        self.stranger = self.globex.owner

    def url(self, ticket=None, suffix=''):
        base = detail_url('acme') + 'tickets/'
        return f'{base}{ticket.number}/{suffix}' if ticket else base

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def create_ticket(self, created_by=None, organization=None, **data):
        data = {'subject': 'Panne', 'description': 'Rien ne marche.'} | data
        return services.create_ticket(
            organization=organization or self.acme, created_by=created_by or self.customer, **data
        )
