from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.organizations.models import Membership, Organization
from apps.tickets.models import Ticket


class SeedTests(TestCase):
    def seed(self):
        output = StringIO()
        call_command('seed', stdout=output)
        return output.getvalue()

    @override_settings(DEBUG=True)
    def test_seed_creates_two_organizations_with_every_role_and_status(self):
        output = self.seed()

        self.assertEqual(Organization.objects.count(), 2)
        for organization in Organization.objects.all():
            with self.subTest(organization=organization):
                roles = set(organization.memberships.values_list('role', flat=True))
                self.assertEqual(roles, set(Membership.Role.values))
                statuses = set(organization.tickets.values_list('status', flat=True))
                self.assertEqual(statuses, set(Ticket.Status.values))
        for user in User.objects.all():
            self.assertIn(user.email, output)

    @override_settings(DEBUG=True)
    def test_seed_can_be_run_twice(self):
        self.seed()
        tickets = Ticket.objects.count()

        self.seed()

        self.assertEqual((Organization.objects.count(), Ticket.objects.count()), (2, tickets))

    @override_settings(DEBUG=False)
    def test_seed_refuses_to_run_in_production(self):
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(User.objects.exists())
