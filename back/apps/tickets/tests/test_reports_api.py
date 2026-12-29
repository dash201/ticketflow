import csv
import io
from datetime import UTC, datetime, timedelta

from apps.tickets.models import Ticket

from .base import TicketAPITestCase, detail_url


class DashboardTests(TicketAPITestCase):
    dashboard_url = detail_url('acme') + 'dashboard/'

    def test_statistics_of_the_organization(self):
        for new_status, priority, hours in (
            ('NEW', 'URGENT', None), ('OPEN', 'LOW', None), ('RESOLVED', 'LOW', 2), ('CLOSED', 'LOW', 5),
        ):
            ticket = self.create_ticket(priority=priority)
            ticket.status = new_status
            ticket.assigned_to = self.agent
            ticket.resolved_at = hours and ticket.created_at + timedelta(hours=hours)
            ticket.save()
        self.create_ticket(organization=self.globex, created_by=self.stranger)

        response = self.as_user(self.admin).get(self.dashboard_url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['open_tickets'], 2)
        self.assertEqual(
            data['tickets_by_status'],
            {'NEW': 1, 'OPEN': 1, 'PENDING': 0, 'RESOLVED': 1, 'CLOSED': 1},
        )
        self.assertEqual(
            data['open_tickets_by_priority'], {'LOW': 1, 'MEDIUM': 0, 'HIGH': 0, 'URGENT': 1}
        )
        self.assertEqual(data['average_resolution_hours'], 3.5)
        self.assertEqual(
            [(a['user']['email'], a['resolved_tickets']) for a in data['most_active_agents']],
            [('agent@example.com', 2)],
        )

    def test_empty_organization(self):
        data = self.as_user(self.admin).get(self.dashboard_url).json()

        self.assertEqual(data['open_tickets'], 0)
        self.assertIsNone(data['average_resolution_hours'])
        self.assertEqual(data['most_active_agents'], [])

    def test_only_admins_see_the_dashboard(self):
        for user, expected in (
            (self.agent, 403), (self.customer, 403), (self.stranger, 404), (None, 401),
        ):
            with self.subTest(user=user):
                self.assertEqual(self.as_user(user).get(self.dashboard_url).status_code, expected)


class ExportTests(TicketAPITestCase):
    def export(self, user=None, **params):
        return self.as_user(user or self.agent).get(self.url() + 'export/', params)

    def rows(self, **params):
        content = self.export(**params).content.decode('utf-8-sig')
        return list(csv.DictReader(io.StringIO(content), delimiter=';'))

    def test_export_contains_the_tickets_of_the_organization(self):
        self.create_ticket(subject='Problème « été »; urgent')
        self.create_ticket(organization=self.globex, created_by=self.stranger)

        response = self.export()
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('tickets-acme.csv', response['Content-Disposition'])
        row, = self.rows()
        self.assertEqual(row['Référence'], 'TF-001')
        self.assertEqual(row['Sujet'], 'Problème « été »; urgent')
        self.assertEqual(row['Créé par'], self.customer.email)
        self.assertEqual(row['Assigné à'], '')

    def test_export_uses_the_filters_of_the_list(self):
        self.create_ticket(priority='LOW')
        self.create_ticket(priority='HIGH')

        self.assertEqual([row['Référence'] for row in self.rows(priority='HIGH')], ['TF-002'])

    def test_export_is_not_limited_to_one_page(self):
        for _ in range(25):
            self.create_ticket()

        self.assertEqual(len(self.rows()), 25)

    def test_dates_use_the_timezone_of_the_organization(self):
        ticket = self.create_ticket()
        Ticket.objects.filter(pk=ticket.pk).update(created_at=datetime(2026, 7, 1, 23, 30, tzinfo=UTC))

        for timezone, expected in (
            ('Africa/Lagos', '2026-07-02 00:30'), ('America/New_York', '2026-07-01 19:30'),
        ):
            with self.subTest(timezone=timezone):
                self.acme.timezone = timezone
                self.acme.save()
                self.assertEqual(self.rows()[0]['Créé le'], expected)

    def test_formulas_are_neutralized(self):
        for start in '=+-@\t':
            with self.subTest(start=start):
                self.create_ticket(subject=f'{start}HYPERLINK("http://example.com")')
                self.assertTrue(self.rows()[0]['Sujet'].startswith("'"))

    def test_only_staff_can_export(self):
        for user, expected in ((self.customer, 403), (self.stranger, 404)):
            with self.subTest(user=user):
                self.assertEqual(self.export(user).status_code, expected)
