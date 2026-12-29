from django.utils import timezone
from rest_framework import status

from apps.tickets.models import Ticket

from .base import Role, TicketAPITestCase, User


class CreateTicketTests(TicketAPITestCase):
    def test_every_member_can_create_a_ticket(self):
        for number, user in enumerate((self.customer, self.agent, self.admin), start=1):
            with self.subTest(user=user):
                response = self.as_user(user).post(
                    self.url(), {'subject': 'Panne', 'description': 'Aide', 'priority': 'HIGH'}
                )

                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                data = response.json()
                self.assertEqual(data['reference'], f'TF-00{number}')
                self.assertEqual((data['status'], data['priority']), ('NEW', 'HIGH'))
                self.assertEqual(data['created_by']['email'], user.email)
                self.assertIsNone(data['assigned_to'])

    def test_protected_fields_are_ignored(self):
        self.as_user(self.customer).post(self.url(), {
            'subject': 'Panne', 'description': 'Aide', 'status': 'CLOSED', 'number': 99,
            'organization': str(self.globex.pk), 'created_by': str(self.admin.pk),
        })

        ticket = Ticket.objects.get()
        self.assertEqual((ticket.status, ticket.number), ('NEW', 1))
        self.assertEqual((ticket.organization, ticket.created_by), (self.acme, self.customer))

    def test_subject_and_description_are_required(self):
        response = self.as_user(self.customer).post(self.url(), {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(set(response.json()), {'subject', 'description'})

    def test_creation_is_recorded_in_the_history(self):
        entry = self.create_ticket().history.get()

        self.assertEqual((entry.field, entry.old_value, entry.new_value), ('status', None, 'NEW'))
        self.assertEqual(entry.changed_by, self.customer)


class AutoAssignTests(TicketAPITestCase):
    def test_tickets_are_shared_between_agents_in_turn(self):
        second = User.objects.create_user(email='second@example.com')
        self.acme.memberships.create(user=second, role=Role.AGENT)
        self.acme.auto_assign = True
        self.acme.save()

        assignees = [self.create_ticket().assigned_to for _ in range(4)]

        self.assertEqual(assignees, [self.agent, second, self.agent, second])

    def test_ticket_stays_unassigned_without_agent(self):
        self.globex.auto_assign = True
        self.globex.save()

        ticket = self.create_ticket(organization=self.globex, created_by=self.stranger)

        self.assertIsNone(ticket.assigned_to)


class ListTicketsTests(TicketAPITestCase):
    def numbers(self, user=None, **params):
        response = self.as_user(user or self.agent).get(self.url(), params)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        return [item['number'] for item in response.json()['results']]

    def test_clients_see_only_their_own_tickets(self):
        self.create_ticket()
        self.create_ticket(created_by=self.agent)

        self.assertEqual(self.numbers(self.customer), [1])
        self.assertEqual(self.numbers(self.agent), [2, 1])
        self.assertEqual(self.numbers(self.admin), [2, 1])

    def test_filters(self):
        self.create_ticket(priority='LOW')
        self.create_ticket(priority='HIGH', subject='Facture')
        self.create_ticket(priority='URGENT', description='Le paiement échoue')
        Ticket.objects.filter(number=1).update(status='OPEN', assigned_to=self.agent)
        Ticket.objects.filter(number=2).update(
            status='CLOSED', created_at=timezone.now() - timezone.timedelta(days=10)
        )
        yesterday = (timezone.localdate() - timezone.timedelta(days=1)).isoformat()

        for params, expected in (
            ({'status': 'OPEN'}, [1]),
            ({'status': ['OPEN', 'NEW']}, [3, 1]),
            ({'priority': 'URGENT'}, [3]),
            ({'assigned_to': str(self.agent.pk)}, [1]),
            ({'unassigned': 'true'}, [3, 2]),
            ({'created_after': yesterday}, [3, 1]),
            ({'created_before': yesterday}, [2]),
            ({'search': 'facture'}, [2]),
            ({'search': 'paiement'}, [3]),
        ):
            with self.subTest(params=params):
                self.assertEqual(self.numbers(**params), expected)

    def test_priority_is_sorted_by_urgency_and_not_alphabetically(self):
        for priority in ('MEDIUM', 'URGENT', 'LOW', 'HIGH'):
            self.create_ticket(priority=priority)

        self.assertEqual(self.numbers(ordering='-priority'), [2, 4, 1, 3])

    def test_unknown_filter_value_is_rejected(self):
        response = self.as_user(self.agent).get(self.url(), {'status': 'AUTRE'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_page_size_can_be_chosen(self):
        for _ in range(3):
            self.create_ticket()

        response = self.as_user(self.agent).get(self.url(), {'page_size': 2})

        self.assertEqual(len(response.json()['results']), 2)
        self.assertEqual(response.json()['count'], 3)

    def test_number_of_queries_does_not_depend_on_the_number_of_tickets(self):
        for _ in range(5):
            self.create_ticket()
        Ticket.objects.update(assigned_to=self.agent)

        self.as_user(self.agent)
        with self.assertNumQueries(3):  # organisation, total, tickets
            self.client.get(self.url())


class RetrieveTicketTests(TicketAPITestCase):
    def test_client_cannot_see_the_ticket_of_another_client(self):
        ticket = self.create_ticket(created_by=self.agent)

        self.assertEqual(self.as_user(self.customer).get(self.url(ticket)).status_code, 404)
        self.assertEqual(self.as_user(self.agent).get(self.url(ticket)).status_code, 200)


class UpdateTicketTests(TicketAPITestCase):
    def test_who_can_edit_a_ticket(self):
        ticket = self.create_ticket()
        assignee = User.objects.create_user(email='assignee@example.com')
        self.acme.memberships.create(user=assignee, role=Role.AGENT)
        Ticket.objects.update(assigned_to=assignee)

        for user, expected in (
            (self.customer, 200), (assignee, 200), (self.admin, 200), (self.agent, 403),
        ):
            with self.subTest(user=user):
                response = self.as_user(user).patch(self.url(ticket), {'subject': f'Par {user}'})
                self.assertEqual(response.status_code, expected)

    def test_priority_change_is_recorded_in_the_history(self):
        ticket = self.create_ticket()

        response = self.as_user(self.customer).patch(self.url(ticket), {'priority': 'URGENT'})

        self.assertEqual(response.json()['priority'], 'URGENT')
        entry = ticket.history.get(field='priority')
        self.assertEqual((entry.old_value, entry.new_value), ('MEDIUM', 'URGENT'))

    def test_unchanged_priority_is_not_recorded(self):
        ticket = self.create_ticket()

        self.as_user(self.customer).patch(self.url(ticket), {'priority': 'MEDIUM', 'subject': 'x'})

        self.assertFalse(ticket.history.filter(field='priority').exists())

    def test_status_and_assignee_cannot_be_changed_here(self):
        ticket = self.create_ticket()

        self.as_user(self.admin).patch(
            self.url(ticket), {'status': 'CLOSED', 'assigned_to': str(self.agent.pk)}
        )

        ticket.refresh_from_db()
        self.assertEqual((ticket.status, ticket.assigned_to), ('NEW', None))


class DeleteTicketTests(TicketAPITestCase):
    def test_only_admins_delete_and_the_ticket_stays_in_the_database(self):
        ticket = self.create_ticket()

        for user, expected in ((self.customer, 403), (self.agent, 403), (self.admin, 204)):
            with self.subTest(user=user):
                self.assertEqual(self.as_user(user).delete(self.url(ticket)).status_code, expected)
        self.assertEqual(self.client.get(self.url(ticket)).status_code, 404)
        self.assertTrue(Ticket.all_objects.get(pk=ticket.pk).is_deleted)


class ChangeStatusTests(TicketAPITestCase):
    def change(self, user, ticket, new_status):
        return self.as_user(user).patch(self.url(ticket, 'status/'), {'status': new_status})

    def test_valid_transition_is_saved_and_recorded(self):
        ticket = self.create_ticket()

        response = self.change(self.agent, ticket, 'OPEN')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['status'], 'OPEN')
        entry = ticket.history.get(field='status', old_value='NEW')
        self.assertEqual((entry.new_value, entry.changed_by), ('OPEN', self.agent))

    def test_opening_an_unassigned_ticket_assigns_it(self):
        ticket = self.create_ticket()

        response = self.change(self.agent, ticket, 'OPEN')

        self.assertEqual(response.json()['assigned_to']['email'], self.agent.email)
        self.assertEqual(ticket.history.get(field='assigned_to').new_value, self.agent.email)

    def test_opening_an_assigned_ticket_keeps_the_assignee(self):
        ticket = self.create_ticket()
        Ticket.objects.update(assigned_to=self.agent)

        response = self.change(self.admin, ticket, 'OPEN')

        self.assertEqual(response.json()['assigned_to']['email'], self.agent.email)

    def test_invalid_transition_is_explained(self):
        ticket = self.create_ticket()

        response = self.change(self.admin, ticket, 'CLOSED')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(), {'error': "Transition de 'NEW' vers 'CLOSED' non autorisée"}
        )

    def test_client_can_only_reopen(self):
        ticket = self.create_ticket()
        self.assertEqual(self.change(self.customer, ticket, 'OPEN').status_code, 403)

        Ticket.objects.update(status='RESOLVED')
        self.assertEqual(self.change(self.customer, ticket, 'CLOSED').status_code, 403)
        self.assertEqual(self.change(self.customer, ticket, 'OPEN').status_code, 200)

    def test_resolution_date_is_set_then_cleared_when_reopened(self):
        ticket = self.create_ticket()
        self.change(self.agent, ticket, 'OPEN')

        self.assertIsNotNone(self.change(self.agent, ticket, 'RESOLVED').json()['resolved_at'])
        self.assertIsNone(self.change(self.customer, ticket, 'OPEN').json()['resolved_at'])

    def test_closing_keeps_the_resolution_date(self):
        ticket = self.create_ticket()
        self.change(self.agent, ticket, 'OPEN')
        resolved_at = self.change(self.agent, ticket, 'RESOLVED').json()['resolved_at']

        self.assertEqual(self.change(self.agent, ticket, 'CLOSED').json()['resolved_at'], resolved_at)


class AssignTests(TicketAPITestCase):
    def assign(self, user, ticket, agent):
        return self.as_user(user).patch(
            self.url(ticket, 'assign/'), {'agent_id': agent and str(agent.pk)}, format='json'
        )

    def test_staff_assigns_a_ticket_to_staff(self):
        ticket = self.create_ticket()

        for user, assignee in ((self.agent, self.agent), (self.agent, self.admin), (self.admin, self.agent)):
            with self.subTest(user=user, assignee=assignee):
                response = self.assign(user, ticket, assignee)
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.json()['assigned_to']['email'], assignee.email)
        self.assertEqual(ticket.history.filter(field='assigned_to').count(), 3)

    def test_ticket_can_be_unassigned(self):
        ticket = self.create_ticket()
        self.assign(self.agent, ticket, self.agent)

        response = self.assign(self.agent, ticket, None)

        self.assertIsNone(response.json()['assigned_to'])
        entry = ticket.history.get(field='assigned_to', new_value=None)
        self.assertEqual(entry.old_value, self.agent.email)

    def test_clients_and_strangers_cannot_be_assigned(self):
        ticket = self.create_ticket()

        for user in (self.customer, self.stranger):
            with self.subTest(user=user):
                response = self.assign(self.admin, ticket, user)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('agent_id', response.json())

    def test_clients_cannot_assign(self):
        ticket = self.create_ticket()

        self.assertEqual(self.assign(self.customer, ticket, self.agent).status_code, 403)

    def test_agent_id_is_required(self):
        ticket = self.create_ticket()

        response = self.as_user(self.agent).patch(self.url(ticket, 'assign/'), {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LeavingAgentTests(TicketAPITestCase):
    """Un ticket en cours ne doit pas rester assigné à quelqu'un qui ne peut plus le traiter."""

    def setUp(self):
        super().setUp()
        self.active, self.closed = self.create_ticket(), self.create_ticket()
        self.elsewhere = self.create_ticket(organization=self.globex, created_by=self.stranger)
        Ticket.objects.update(assigned_to=self.agent)
        Ticket.objects.filter(pk=self.closed.pk).update(status='CLOSED')
        membership = self.acme.memberships.get(user=self.agent)
        self.member_url = self.url().replace('tickets/', f'members/{membership.pk}/')

    def assert_only_active_ticket_is_released(self):
        for ticket, expected in (
            (self.active, None), (self.closed, self.agent), (self.elsewhere, self.agent),
        ):
            ticket.refresh_from_db()
            self.assertEqual(ticket.assigned_to, expected)
        entry = self.active.history.get(field='assigned_to')
        self.assertEqual((entry.old_value, entry.changed_by), (self.agent.email, self.admin))

    def test_removing_an_agent_releases_their_tickets(self):
        self.as_user(self.admin).delete(self.member_url)

        self.assert_only_active_ticket_is_released()

    def test_agent_who_becomes_client_loses_their_tickets(self):
        self.as_user(self.admin).patch(self.member_url, {'role': 'CLIENT'})

        self.assert_only_active_ticket_is_released()

    def test_agent_who_becomes_admin_keeps_their_tickets(self):
        self.as_user(self.admin).patch(self.member_url, {'role': 'ADMIN'})

        self.active.refresh_from_db()
        self.assertEqual(self.active.assigned_to, self.agent)
