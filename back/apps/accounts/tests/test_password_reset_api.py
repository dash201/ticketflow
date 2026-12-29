import re
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.utils import timezone

from .base import LOGIN_URL, PASSWORD, REFRESH_URL, AuthAPITestCase

RESET_URL = '/api/v1/auth/password-reset/'
CONFIRM_URL = '/api/v1/auth/password-reset/confirm/'
NEW_PASSWORD = 'Un-autre-mot-de-passe-73'


class PasswordResetTestCase(AuthAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()

    def ask(self, email='alice@example.com'):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(RESET_URL, {'email': email})

    def confirm(self, password=NEW_PASSWORD, **overrides):
        uid, token = re.search(r'/reset-password/([\w-]+)/([\w-]+)', mail.outbox[-1].body).groups()
        data = {'uid': uid, 'token': token, 'new_password': password} | overrides
        return self.client.post(CONFIRM_URL, data)


class AskResetTests(PasswordResetTestCase):
    def test_link_is_sent_to_the_user(self):
        self.assertEqual(self.ask('Alice@Example.com').status_code, 204)

        self.assertEqual(mail.outbox[0].to, ['alice@example.com'])

    def test_response_does_not_reveal_unknown_or_inactive_accounts(self):
        self.create_user('inactive@example.com', is_active=False)

        for email in ('inconnu@example.com', 'inactive@example.com'):
            with self.subTest(email=email):
                self.assertEqual(self.ask(email).status_code, 204)
        self.assertEqual(mail.outbox, [])

    def test_number_of_requests_is_limited(self):
        statuses = [self.ask().status_code for _ in range(6)]

        self.assertEqual(statuses, [204] * 5 + [429])


class ConfirmResetTests(PasswordResetTestCase):
    def setUp(self):
        super().setUp()
        self.refresh = self.login()['refresh']
        self.ask()

    def test_new_password_replaces_the_old_one_and_closes_every_session(self):
        self.assertEqual(self.confirm().status_code, 204)

        for password, expected in ((PASSWORD, 401), (NEW_PASSWORD, 200)):
            response = self.client.post(
                LOGIN_URL, {'email': 'alice@example.com', 'password': password}
            )
            self.assertEqual(response.status_code, expected)
        self.assertEqual(self.client.post(REFRESH_URL, {'refresh': self.refresh}).status_code, 401)

    def test_link_works_only_once(self):
        self.confirm()

        self.assertEqual(self.confirm(PASSWORD).status_code, 400)

    def test_link_expires_after_an_hour(self):
        later = (timezone.localtime() + timedelta(minutes=61)).replace(tzinfo=None)
        with mock.patch(
            'django.contrib.auth.tokens.PasswordResetTokenGenerator._now', return_value=later
        ):
            self.assertEqual(self.confirm().status_code, 400)

    def test_invalid_links_are_rejected(self):
        for overrides in ({'token': 'faux'}, {'uid': 'faux'}, {'uid': 'AAAA'}, {'uid': 'é'}):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.confirm(**overrides).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_weak_password_is_rejected(self):
        response = self.confirm('12345678')

        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.json())
