from datetime import timedelta

from django.utils import timezone

from apps.tickets.models import Comment, Ticket

from .base import TicketAPITestCase


class CommentAPITestCase(TicketAPITestCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.create_ticket()
        self.comments_url = self.url(self.ticket, 'comments/')

    def comment(self, user, body='Bonjour', **data):
        return self.as_user(user).post(self.comments_url, {'body': body, **data})

    def comment_url(self, response):
        return f"{self.comments_url}{response.json()['id']}/"


class CreateCommentTests(CommentAPITestCase):
    def test_client_and_staff_comment_a_ticket(self):
        for user in (self.customer, self.agent, self.admin):
            with self.subTest(user=user):
                response = self.comment(user)

                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.json()['author']['email'], user.email)
                self.assertIs(response.json()['is_internal'], False)

    def test_client_cannot_write_an_internal_comment(self):
        self.assertEqual(self.comment(self.customer, is_internal=True).status_code, 403)
        self.assertFalse(Comment.objects.exists())

    def test_client_cannot_comment_the_ticket_of_another_client(self):
        self.ticket = self.create_ticket(created_by=self.agent)
        self.comments_url = self.url(self.ticket, 'comments/')

        self.assertEqual(self.comment(self.customer).status_code, 404)

    def test_answer_from_the_client_puts_a_pending_ticket_back_to_open(self):
        Ticket.objects.update(status='PENDING')

        self.comment(self.agent)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, 'PENDING')

        self.comment(self.customer)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, 'OPEN')

    def test_comment_does_not_reopen_a_resolved_ticket(self):
        Ticket.objects.update(status='RESOLVED')

        self.comment(self.customer, 'Merci !')

        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, 'RESOLVED')


class ListCommentsTests(CommentAPITestCase):
    def bodies(self, user):
        return [c['body'] for c in self.as_user(user).get(self.comments_url).json()['results']]

    def test_internal_comments_are_hidden_from_clients(self):
        self.comment(self.customer, 'Question')
        self.comment(self.agent, 'Client difficile', is_internal=True)
        self.comment(self.agent, 'Réponse')

        self.assertEqual(self.bodies(self.customer), ['Question', 'Réponse'])
        self.assertEqual(self.bodies(self.agent), ['Question', 'Client difficile', 'Réponse'])


class EditCommentTests(CommentAPITestCase):
    def test_author_edits_a_recent_comment(self):
        url = self.comment_url(self.comment(self.customer))

        response = self.client.patch(url, {'body': 'Corrigé', 'is_internal': True})

        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()['body'], response.json()['is_internal']), ('Corrigé', False))

    def test_comment_can_no_longer_be_edited_after_15_minutes(self):
        url = self.comment_url(self.comment(self.customer))
        Comment.objects.update(created_at=timezone.now() - timedelta(minutes=15, seconds=1))

        self.assertEqual(self.client.patch(url, {'body': 'Trop tard'}).status_code, 403)

    def test_nobody_else_can_edit_a_comment(self):
        url = self.comment_url(self.comment(self.customer))

        for user in (self.agent, self.admin):
            with self.subTest(user=user):
                self.assertEqual(self.as_user(user).patch(url, {'body': 'x'}).status_code, 403)

    def test_client_cannot_reach_an_internal_comment(self):
        url = self.comment_url(self.comment(self.agent, is_internal=True))

        for method in ('patch', 'delete'):
            with self.subTest(method=method):
                self.assertEqual(getattr(self.as_user(self.customer), method)(url).status_code, 404)


class DeleteCommentTests(CommentAPITestCase):
    def test_author_and_admin_delete_and_the_comment_stays_in_the_database(self):
        for user in (self.customer, self.admin):
            with self.subTest(user=user):
                url = self.comment_url(self.comment(self.customer))
                self.assertEqual(self.as_user(user).delete(url).status_code, 204)
        self.assertFalse(Comment.objects.exists())
        self.assertEqual(Comment.all_objects.count(), 2)

    def test_agent_cannot_delete_the_comment_of_someone_else(self):
        url = self.comment_url(self.comment(self.customer))

        self.assertEqual(self.as_user(self.agent).delete(url).status_code, 403)


class TimelineTests(CommentAPITestCase):
    def setUp(self):
        super().setUp()
        self.comment(self.customer, 'Question')
        self.as_user(self.agent).patch(self.url(self.ticket, 'status/'), {'status': 'OPEN'})
        self.comment(self.agent, 'Note', is_internal=True)

    def timeline(self, user):
        return self.as_user(user).get(self.url(self.ticket, 'history/')).json()

    def test_comments_and_changes_are_merged_in_order(self):
        entries = [(e['type'], e.get('body') or e.get('new_value')) for e in self.timeline(self.agent)]

        self.assertEqual(entries, [
            ('status', 'NEW'),
            ('comment', 'Question'),
            ('status', 'OPEN'),
            ('assigned_to', 'agent@example.com'),
            ('comment', 'Note'),
        ])

    def test_internal_comments_are_hidden_from_clients(self):
        self.assertNotIn('Note', [entry.get('body') for entry in self.timeline(self.customer)])

    def test_deleted_comments_are_hidden(self):
        Comment.objects.filter(body='Question').update(is_deleted=True)

        self.assertNotIn('Question', [entry.get('body') for entry in self.timeline(self.agent)])

    def test_ticket_detail_contains_the_timeline(self):
        for user in (self.customer, self.agent):
            with self.subTest(user=user):
                detail = self.as_user(user).get(self.url(self.ticket)).json()
                self.assertEqual(detail['timeline'], self.timeline(user))
