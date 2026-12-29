from datetime import timedelta

from django.core import mail
from django.utils import timezone

from apps.tickets.models import Ticket
from apps.tickets.tasks import close_resolved_tickets

from .base import Role, TicketAPITestCase, User


class NotificationTestCase(TicketAPITestCase):
    def recipients(self, action, *args, **kwargs):
        """Exécute l'action et retourne les destinataires des emails envoyés."""
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            action(*args, **kwargs)
        for message in mail.outbox:
            self.assertEqual(len(message.to), 1)  # personne ne voit l'adresse des autres
        return sorted(message.to[0] for message in mail.outbox)

    def patch(self, user, ticket, suffix, **data):
        response = self.as_user(user).patch(self.url(ticket, suffix), data, format='json')
        self.assertEqual(response.status_code, 200, response.content)

    def comment(self, user, ticket, **data):
        response = self.as_user(user).post(self.url(ticket, 'comments/'), {'body': 'Bonjour'} | data)
        self.assertEqual(response.status_code, 201, response.content)


class NewTicketTests(NotificationTestCase):
    def test_agents_are_told_about_tickets_created_by_clients(self):
        self.assertEqual(self.recipients(self.create_ticket), ['agent@example.com'])
        self.assertIn('TF-001', mail.outbox[0].subject)

    def test_tickets_created_by_staff_are_not_announced(self):
        self.assertEqual(self.recipients(self.create_ticket, created_by=self.admin), [])


class AssignmentTests(NotificationTestCase):
    def test_new_assignee_is_told(self):
        ticket = self.create_ticket()

        self.assertEqual(
            self.recipients(self.patch, self.admin, ticket, 'assign/', agent_id=str(self.agent.pk)),
            ['agent@example.com'],
        )

    def test_nobody_is_told_when_agents_assign_themselves_or_unassign(self):
        ticket = self.create_ticket()

        for agent_id in (str(self.agent.pk), None):
            with self.subTest(agent_id=agent_id):
                self.assertEqual(
                    self.recipients(self.patch, self.agent, ticket, 'assign/', agent_id=agent_id), []
                )


class StatusTests(NotificationTestCase):
    def test_author_is_told_about_the_new_status(self):
        ticket = self.create_ticket()

        self.assertEqual(
            self.recipients(self.patch, self.agent, ticket, 'status/', status='OPEN'),
            ['customer@example.com'],
        )
        self.assertIn('Ouvert', mail.outbox[0].body)

    def test_author_is_not_told_about_their_own_change(self):
        ticket = self.create_ticket()
        Ticket.objects.update(status='RESOLVED')

        self.assertEqual(self.recipients(self.patch, self.customer, ticket, 'status/', status='OPEN'), [])


class CommentTests(NotificationTestCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.create_ticket()
        Ticket.objects.update(assigned_to=self.agent)

    def test_other_participants_are_told(self):
        self.comment(self.admin, self.ticket)

        self.assertEqual(
            self.recipients(self.comment, self.agent, self.ticket),
            ['alice@example.com', 'customer@example.com'],
        )

    def test_clients_are_not_told_about_internal_comments(self):
        self.comment(self.admin, self.ticket)

        self.assertEqual(
            self.recipients(self.comment, self.admin, self.ticket, is_internal=True),
            ['agent@example.com'],
        )

    def test_people_who_left_are_not_told(self):
        former = User.objects.create_user(email='former@example.com')
        membership = self.acme.memberships.create(user=former, role=Role.AGENT)
        self.comment(former, self.ticket)
        membership.delete()

        self.assertEqual(
            self.recipients(self.comment, self.agent, self.ticket), ['customer@example.com']
        )


class AutoCloseTests(NotificationTestCase):
    def test_only_tickets_resolved_for_7_days_are_closed(self):
        old, recent, reopened = (self.create_ticket() for _ in range(3))
        now = timezone.now()
        Ticket.objects.filter(pk=old.pk).update(status='RESOLVED', resolved_at=now - timedelta(days=7))
        Ticket.objects.filter(pk=recent.pk).update(status='RESOLVED', resolved_at=now - timedelta(days=6))
        Ticket.objects.filter(pk=reopened.pk).update(status='OPEN')

        self.assertEqual(self.recipients(close_resolved_tickets), ['customer@example.com'])

        statuses = Ticket.objects.order_by('number').values_list('status', flat=True)
        self.assertEqual(list(statuses), ['CLOSED', 'RESOLVED', 'OPEN'])
        entry = old.history.get(new_value='CLOSED')
        self.assertIsNone(entry.changed_by)
        timeline = self.as_user(self.customer).get(self.url(old, 'history/')).json()
        self.assertIsNone(timeline[-1]['author'])
