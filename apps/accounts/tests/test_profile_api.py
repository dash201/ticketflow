from rest_framework import status

from .base import LOGIN_URL, ME_URL, PASSWORD, REFRESH_URL, AuthAPITestCase

CHANGE_PASSWORD_URL = '/api/v1/auth/change-password/'
NEW_PASSWORD = 'Un-autre-mot-de-passe-73'


class UpdateProfileTests(AuthAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user(first_name='Alice', last_name='Martin')
        self.authenticate(self.login()['access'])

    def test_user_changes_only_the_fields_sent(self):
        response = self.client.patch(ME_URL, {'first_name': 'Alicia'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {
            'id': str(self.user.pk),
            'email': 'alice@example.com',
            'first_name': 'Alicia',
            'last_name': 'Martin',
        })
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Alicia')

    def test_new_email_is_saved_in_lowercase(self):
        response = self.client.patch(
            ME_URL, {'email': 'Alicia@Example.com', 'current_password': PASSWORD}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'alicia@example.com')

    def test_changing_the_email_requires_the_current_password(self):
        # Sinon un token volé suffirait : changer l'email, puis réinitialiser le mot de passe.
        for data in ({}, {'current_password': 'faux'}):
            with self.subTest(data=data):
                response = self.client.patch(ME_URL, {'email': 'eve@example.com', **data})

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('current_password', response.json())
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'alice@example.com')

    def test_user_can_resend_their_own_email(self):
        response = self.client.patch(ME_URL, {'email': 'ALICE@example.com'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_email_of_another_user_is_rejected(self):
        self.create_user('bob@example.com')

        response = self.client.patch(
            ME_URL, {'email': 'Bob@example.com', 'current_password': PASSWORD}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.json())

    def test_protected_fields_cannot_be_changed(self):
        response = self.client.patch(ME_URL, {
            'id': '00000000-0000-0000-0000-000000000000',
            'is_staff': True,
            'is_superuser': True,
            'password': NEW_PASSWORD,
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()  # échouerait si l'id avait changé
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_update_requires_authentication(self):
        self.client.credentials()

        response = self.client.patch(ME_URL, {'first_name': 'Eve'})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ChangePasswordTests(AuthAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.tokens = self.login()
        self.authenticate(self.tokens['access'])

    def change_password(self, old=PASSWORD, new=NEW_PASSWORD):
        return self.client.post(CHANGE_PASSWORD_URL, {'old_password': old, 'new_password': new})

    def assert_password_unchanged(self):
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_only_the_new_password_works_afterwards(self):
        self.assertEqual(self.change_password().status_code, status.HTTP_200_OK)

        for password, expected in ((PASSWORD, 401), (NEW_PASSWORD, 200)):
            with self.subTest(password=password):
                response = self.client.post(
                    LOGIN_URL, {'email': 'alice@example.com', 'password': password}
                )
                self.assertEqual(response.status_code, expected)

    def test_every_open_session_is_closed(self):
        other_device = self.client.post(REFRESH_URL, {'refresh': self.login()['refresh']}).json()

        self.change_password()

        for refresh in (self.tokens['refresh'], other_device['refresh']):
            response = self.client.post(REFRESH_URL, {'refresh': refresh})
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_new_tokens_keep_the_user_connected(self):
        tokens = self.change_password().json()

        self.authenticate(tokens['access'])
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_200_OK)
        response = self.client.post(REFRESH_URL, {'refresh': tokens['refresh']})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_sessions_of_other_users_stay_open(self):
        self.create_user('bob@example.com')
        bob_refresh = self.login('bob@example.com')['refresh']

        self.change_password()

        response = self.client.post(REFRESH_URL, {'refresh': bob_refresh})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_wrong_old_password_is_rejected(self):
        response = self.change_password(old='faux')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('old_password', response.json())
        self.assert_password_unchanged()

    def test_weak_new_password_is_rejected(self):
        for password in ('aB3$x', '82736451928', 'alice@example'):
            with self.subTest(password=password):
                response = self.change_password(new=password)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('new_password', response.json())
        self.assert_password_unchanged()

    def test_change_requires_authentication(self):
        self.client.credentials()

        self.assertEqual(self.change_password().status_code, status.HTTP_401_UNAUTHORIZED)
