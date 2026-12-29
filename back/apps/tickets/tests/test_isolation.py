from .base import TicketAPITestCase


class TicketIsolationTests(TicketAPITestCase):
    """Un utilisateur ne voit et ne modifie jamais les tickets d'une autre organisation."""

    def setUp(self):
        super().setUp()
        self.ticket = self.create_ticket()
        self.other = self.create_ticket(
            organization=self.globex, created_by=self.stranger, subject='Secret Globex'
        )
        comment = self.ticket.comments.create(author=self.customer, body='Bonjour')
        self.comment_url = self.url(self.ticket, f'comments/{comment.pk}/')

    def requests(self):
        detail = self.url(self.ticket)
        return (
            ('get', self.url()), ('post', self.url()),
            ('get', detail), ('patch', detail), ('delete', detail),
            ('patch', detail + 'status/'), ('patch', detail + 'assign/'),
            ('get', detail + 'comments/'), ('post', detail + 'comments/'), ('get', detail + 'history/'),
            ('patch', self.comment_url), ('delete', self.comment_url),
        )

    def test_other_organizations_get_a_404_everywhere(self):
        for method, url in self.requests():
            with self.subTest(method=method, url=url):
                response = getattr(self.as_user(self.stranger), method)(url)
                self.assertEqual(response.status_code, 404)

    def test_anonymous_users_get_a_401_everywhere(self):
        for method, url in self.requests():
            with self.subTest(method=method, url=url):
                response = getattr(self.as_user(None), method)(url)
                self.assertEqual(response.status_code, 401)

    def test_same_number_never_leads_to_the_ticket_of_the_other_organization(self):
        self.assertEqual(self.ticket.number, self.other.number)

        response = self.as_user(self.admin).get(self.url(self.ticket))

        self.assertEqual(response.json()['id'], str(self.ticket.pk))

    def test_lists_and_searches_stay_inside_the_organization(self):
        for params in ({}, {'search': 'Secret'}, {'assigned_to': str(self.stranger.pk)}):
            with self.subTest(params=params):
                response = self.as_user(self.admin).get(self.url(), params)
                self.assertNotContains(response, 'Secret Globex')
