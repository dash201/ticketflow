from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.tickets.models import Ticket

from .base import TicketAPITestCase


class TicketNumberTests(TicketAPITestCase):
    def test_numbers_are_sequential_in_each_organization(self):
        first, second = self.create_ticket(), self.create_ticket()
        other = self.create_ticket(organization=self.globex, created_by=self.stranger)

        self.assertEqual([first.number, second.number, other.number], [1, 2, 1])
        self.assertEqual(second.reference, 'TF-002')

    def test_number_of_a_deleted_ticket_is_never_reused(self):
        ticket = self.create_ticket()
        ticket.is_deleted = True
        ticket.save()

        self.assertEqual(self.create_ticket().number, 2)

    def test_database_rejects_a_duplicate_number(self):
        ticket = self.create_ticket()

        with self.assertRaises(IntegrityError):
            Ticket.objects.create(
                organization=self.acme, number=ticket.number, subject='x', description='x',
                created_by=self.customer,
            )


class TicketConstraintTests(TicketAPITestCase):
    def test_database_rejects_unknown_status_and_priority(self):
        ticket = self.create_ticket()

        for field in ('status', 'priority'):
            with self.subTest(field=field), self.assertRaises(IntegrityError), transaction.atomic():
                Ticket.objects.filter(pk=ticket.pk).update(**{field: 'AUTRE'})

    def test_deleted_tickets_are_hidden_by_default(self):
        ticket = self.create_ticket()
        Ticket.objects.filter(pk=ticket.pk).update(is_deleted=True)

        self.assertFalse(Ticket.objects.exists())
        self.assertFalse(self.acme.tickets.exists())
        self.assertTrue(Ticket.all_objects.exists())

    def test_organization_with_tickets_cannot_be_deleted(self):
        self.create_ticket()

        with self.assertRaises(ProtectedError):
            self.acme.delete()
