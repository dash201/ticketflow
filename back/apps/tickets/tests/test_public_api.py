"""Accès sans compte : formulaire public, lien de suivi, rattachement à un compte."""

import re

from django.core import mail
from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied

from apps.organizations.tests.base import detail_url
from apps.tickets import guests, services
from apps.tickets.models import Comment, Ticket, TicketHistory

from .base import Role, TicketAPITestCase, User

FORM_URL = '/api/v1/public/organizations/acme/'
S = Ticket.Status

REQUEST = {
    'name': 'Zoé Martin',
    'email': 'zoe@example.com',
    'subject': 'Colis perdu',
    'description': 'Je n’ai rien reçu.',
}


class PublicAPITestCase(TicketAPITestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(None)

    def send_request(self, **data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f'{FORM_URL}tickets/', REQUEST | data, format='json')

    def sent_token(self, recipient='zoe@example.com'):
        """Token contenu dans le lien du dernier email envoyé à cette personne."""
        bodies = [message.body for message in mail.outbox if message.to == [recipient]]
        return re.findall(r'/suivi/(\S+)', '\n'.join(bodies))[-1]

    def open_ticket(self, **data):
        """Envoie une demande et retourne le ticket avec l'adresse publique qui le suit."""
        self.assertEqual(self.send_request(**data).status_code, 201)
        ticket = Ticket.objects.latest('created_at')
        return ticket, f'/api/v1/public/tickets/{self.sent_token(ticket.guest_email)}/'

    def as_guest(self):
        self.client.force_authenticate(None)
        return self.client

    def set_status(self, ticket, *statuses):
        for status in statuses:
            response = self.as_user(self.agent).patch(
                self.url(ticket, 'status/'), {'status': status}, format='json'
            )
            self.assertEqual(response.status_code, 200, response.content)

    def recipients(self, send):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            response = send()
        self.assertLess(response.status_code, 300, response.content)
        return sorted(message.to[0] for message in mail.outbox)


class FormTests(PublicAPITestCase):
    def test_form_shows_only_the_public_identity_of_the_organization(self):
        response = self.client.get(FORM_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'name': 'Acme', 'logo_url': ''})

    def test_request_creates_a_ticket_without_creating_an_account(self):
        response = self.send_request(email='Zoe@Example.com')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'reference': 'TF-001'})
        ticket = Ticket.objects.get()
        self.assertEqual(ticket.organization, self.acme)
        self.assertIsNone(ticket.created_by)
        self.assertEqual((ticket.guest_name, ticket.guest_email), ('Zoé Martin', 'zoe@example.com'))
        self.assertEqual((ticket.status, ticket.priority), (S.NEW, Ticket.Priority.MEDIUM))
        self.assertTrue(ticket.history.get().by_guest)
        self.assertFalse(User.objects.filter(email='zoe@example.com').exists())

    def test_agents_are_told_and_the_guest_receives_a_link(self):
        self.send_request()

        self.assertEqual(
            sorted(message.to[0] for message in mail.outbox), ['agent@example.com', 'zoe@example.com']
        )

    def test_confirmation_repeats_nothing_typed_in_the_form(self):
        """Sinon, le formulaire servirait à envoyer du spam à n'importe qui."""
        self.send_request(name='PUB-NOM', subject='PUB-SUJET', description='PUB-TEXTE')

        [message] = [message for message in mail.outbox if message.to == ['zoe@example.com']]
        self.assertNotIn('PUB', message.subject + message.body)

    def test_response_never_contains_the_link(self):
        """Seul le propriétaire de l'adresse email doit l'obtenir."""
        response = self.send_request()
        self.assertNotIn(self.sent_token(), response.content.decode())

    def test_all_fields_are_required(self):
        for field in REQUEST:
            with self.subTest(field=field):
                response = self.send_request(**{field: ' '})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.json()), [field])

    def test_guest_cannot_choose_the_priority(self):
        self.send_request(priority='URGENT')
        self.assertEqual(Ticket.objects.get().priority, Ticket.Priority.MEDIUM)

    def test_closed_form_looks_like_an_unknown_organization(self):
        self.acme.public_form = False
        self.acme.save()

        self.assertEqual(self.client.get(FORM_URL).status_code, 404)
        self.assertEqual(self.send_request().status_code, 404)
        self.assertEqual(self.client.get(FORM_URL.replace('acme', 'inconnue')).status_code, 404)
        self.assertFalse(Ticket.objects.exists())

    def test_expired_session_does_not_block_the_form(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer expire')
        self.assertEqual(self.client.get(FORM_URL).status_code, 200)
        self.assertEqual(self.send_request().status_code, 201)

    def test_requests_are_limited_against_spam(self):
        accepted = [self.send_request().status_code for _ in range(12)]
        self.assertEqual(accepted, [201] * 10 + [429] * 2)

    def test_only_admins_can_close_the_form(self):
        for user, expected in ((self.agent, 403), (self.customer, 403), (self.admin, 200)):
            with self.subTest(user=user.email):
                response = self.as_user(user).patch(
                    detail_url('acme'), {'public_form': False}, format='json'
                )
                self.assertEqual(response.status_code, expected)
        self.acme.refresh_from_db()
        self.assertFalse(self.acme.public_form)


class FollowTests(PublicAPITestCase):
    def test_link_opens_the_ticket(self):
        _, url = self.open_ticket()

        data = self.client.get(url).json()

        self.assertEqual(data['organization'], 'Acme')
        self.assertEqual((data['reference'], data['status']), ('TF-001', 'NEW'))
        self.assertEqual((data['subject'], data['guest_name']), ('Colis perdu', 'Zoé Martin'))

    def test_pages_left_open_are_not_blocked(self):
        """Chaque page relit le ticket toutes les 5 secondes, et une entreprise partage une adresse IP."""
        _, url = self.open_ticket()
        answers = {self.client.get(url).status_code for _ in range(120)}  # 10 pages pendant une minute
        self.assertEqual(answers, {200})

    def test_wrong_link_is_refused(self):
        ticket, url = self.open_ticket()
        other = self.create_ticket()

        for token in ('inconnu', str(ticket.pk), url.split('/')[-2][:-1], f'{other.pk}.abc'):
            with self.subTest(token=token):
                response = self.client.get(f'/api/v1/public/tickets/{token}/')
                self.assertEqual(response.status_code, 404)

    def test_link_of_a_deleted_ticket_is_refused(self):
        ticket, url = self.open_ticket()
        ticket.is_deleted = True
        ticket.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_link_still_works_once_the_form_is_closed(self):
        _, url = self.open_ticket()
        self.acme.public_form = False
        self.acme.save()
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_guest_sees_neither_internal_notes_nor_staff_emails(self):
        ticket, url = self.open_ticket()
        self.agent.first_name = 'Bruno'
        self.agent.save()
        self.set_status(ticket, S.OPEN)  # assigne aussi le ticket à l'agent
        comments = self.url(ticket, 'comments/')
        self.as_user(self.agent).post(comments, {'body': 'Note secrète', 'is_internal': True})
        self.as_user(self.agent).post(comments, {'body': 'On regarde.'})
        self.as_user(self.admin).post(comments, {'body': 'Je confirme.'})  # n'a pas de prénom

        response = self.as_guest().get(url)

        self.assertNotIn('secrète', response.content.decode())
        self.assertNotIn('agent@example.com', response.content.decode())
        self.assertNotIn('alice@example.com', response.content.decode())
        self.assertEqual(
            [(entry['type'], entry['author'], entry['by_guest']) for entry in response.json()['timeline']],
            [
                ('status', 'Zoé Martin', True),
                ('status', 'Bruno', False),
                ('comment', 'Bruno', False),
                ('comment', 'Le support', False),
            ],
        )

    def test_guest_reply_reopens_a_pending_ticket_and_tells_the_agent(self):
        ticket, url = self.open_ticket()
        self.set_status(ticket, S.OPEN, S.PENDING)

        sent = self.recipients(
            lambda: self.as_guest().post(f'{url}comments/', {'body': 'Voici le numéro.'}, format='json')
        )

        self.assertEqual(sent, ['agent@example.com'])
        self.assertIn('zoe@example.com', mail.outbox[0].body)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, S.OPEN)
        comment = Comment.objects.get()
        self.assertIsNone(comment.author)
        self.assertFalse(comment.is_internal)
        self.assertTrue(ticket.history.latest('created_at').by_guest)

    def test_guest_cannot_write_an_internal_note(self):
        _, url = self.open_ticket()
        self.client.post(f'{url}comments/', {'body': 'Bonjour', 'is_internal': True}, format='json')
        self.assertFalse(Comment.objects.get().is_internal)

    def test_guest_is_told_about_answers_and_status_with_the_same_link(self):
        ticket, url = self.open_ticket()
        token = self.sent_token()
        comments = self.url(ticket, 'comments/')
        as_agent = self.as_user(self.agent)

        opened = self.recipients(
            lambda: as_agent.patch(self.url(ticket, 'status/'), {'status': S.OPEN}, format='json')
        )
        self.assertEqual(opened, ['zoe@example.com'])
        self.assertEqual(self.sent_token(), token)

        answered = self.recipients(lambda: as_agent.post(comments, {'body': 'On regarde.'}))
        self.assertEqual(answered, ['zoe@example.com'])
        self.assertIn('On regarde.', mail.outbox[0].body)
        self.assertNotIn('agent@example.com', mail.outbox[0].body)

        internal = self.recipients(lambda: as_agent.post(comments, {'body': 'Note', 'is_internal': True}))
        self.assertEqual(internal, [])

    def test_guest_can_reopen_but_not_resolve(self):
        ticket, url = self.open_ticket()
        self.set_status(ticket, S.OPEN)

        response = self.as_guest().patch(f'{url}status/', {'status': S.RESOLVED}, format='json')
        self.assertEqual(response.status_code, 403)

        self.set_status(ticket, S.RESOLVED)
        response = self.as_guest().patch(f'{url}status/', {'status': S.OPEN}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], S.OPEN)


class StaffTests(PublicAPITestCase):
    def test_agents_see_who_asked(self):
        ticket, url = self.open_ticket()
        self.client.post(f'{url}comments/', {'body': 'Alors ?'}, format='json')

        data = self.as_user(self.agent).get(self.url(ticket)).json()

        self.assertIsNone(data['created_by'])
        self.assertEqual((data['guest_name'], data['guest_email']), ('Zoé Martin', 'zoe@example.com'))
        self.assertEqual([entry['by_guest'] for entry in data['timeline']], [True, True])

    def test_export_contains_the_guest_email(self):
        self.open_ticket()
        response = self.as_user(self.agent).get(self.url() + 'export/')
        self.assertIn('zoe@example.com', response.content.decode())

    def test_other_clients_and_organizations_do_not_see_the_ticket(self):
        ticket, _ = self.open_ticket()
        for user in (self.customer, self.stranger):
            with self.subTest(user=user.email):
                self.assertEqual(self.as_user(user).get(self.url(ticket)).status_code, 404)

    def test_ticket_has_either_an_account_or_a_guest(self):
        ticket, _ = self.open_ticket()
        for changes in ({'guest_email': ''}, {'created_by': self.customer}):
            with self.subTest(changes=changes), self.assertRaises(IntegrityError), transaction.atomic():
                Ticket.objects.filter(pk=ticket.pk).update(**changes)


class ClaimTests(PublicAPITestCase):
    def test_same_email_alone_gives_no_access(self):
        """L'inscription ne vérifie pas l'adresse : n'importe qui peut prendre celle d'un autre."""
        zoe = User.objects.create_user(email='zoe@example.com')
        ticket, _ = self.open_ticket()

        self.assertIsNone(zoe.get_role(self.acme))
        self.assertEqual(self.as_user(zoe).get(self.url(ticket)).status_code, 404)

    def test_link_moves_all_the_requests_to_the_account(self):
        first, url = self.open_ticket()
        self.client.post(f'{url}comments/', {'body': 'Alors ?'}, format='json')
        second, second_url = self.open_ticket(subject='Autre souci')
        zoe = User.objects.create_user(email='zoe@example.com')

        response = self.as_user(zoe).post(f'{second_url}claim/')

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), {'organization': 'acme', 'number': second.number})
        self.assertEqual(zoe.get_role(self.acme), Role.CLIENT)
        self.assertEqual(self.client.get(self.url()).json()['count'], 2)
        first.refresh_from_db()
        self.assertEqual((first.created_by, first.guest_name, first.guest_email), (zoe, '', ''))
        self.assertEqual(Comment.objects.get().author, zoe)
        self.assertFalse(TicketHistory.objects.filter(by_guest=True).exists())
        self.assertEqual(TicketHistory.objects.filter(changed_by=zoe).count(), 2)
        # Le compte protège maintenant le ticket : le lien ne suffit plus.
        self.assertEqual(self.as_guest().get(url).status_code, 404)

    def test_requests_of_other_people_are_not_moved(self):
        other, _ = self.open_ticket(email='yann@example.com')
        _, url = self.open_ticket()
        zoe = User.objects.create_user(email='zoe@example.com')

        self.as_user(zoe).post(f'{url}claim/')

        other.refresh_from_db()
        self.assertEqual(other.guest_email, 'yann@example.com')

    def test_requests_in_other_organizations_follow(self):
        _, url = self.open_ticket()
        self.client.post(
            '/api/v1/public/organizations/globex/tickets/', REQUEST, format='json'
        )
        zoe = User.objects.create_user(email='zoe@example.com')

        self.as_user(zoe).post(f'{url}claim/')

        self.assertEqual(zoe.get_role(self.globex), Role.CLIENT)
        self.assertFalse(Ticket.objects.filter(created_by=None).exists())

    def test_role_of_an_existing_member_does_not_change(self):
        _, url = self.open_ticket(email='agent@example.com')
        self.as_user(self.agent).post(f'{url}claim/')
        self.assertEqual(self.agent.get_role(self.acme), Role.AGENT)

    def test_reply_sent_while_the_ticket_moves_to_an_account_is_refused(self):
        ticket, _ = self.open_ticket()
        zoe = User.objects.create_user(email='zoe@example.com')
        guests.claim_tickets(ticket=ticket, user=zoe)

        with self.assertRaises(PermissionDenied):  # `ticket` a été lu avant le rattachement
            services.add_comment(ticket=ticket, author=None, body='Alors ?')

    def test_another_email_or_no_session_is_refused(self):
        ticket, url = self.open_ticket()

        self.assertEqual(self.client.post(f'{url}claim/').status_code, 401)
        self.assertEqual(self.as_user(self.customer).post(f'{url}claim/').status_code, 400)

        ticket.refresh_from_db()
        self.assertIsNone(ticket.created_by)
