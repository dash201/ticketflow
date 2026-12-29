from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()

PASSWORD = 'Un-mot-de-passe-solide-42'

REGISTER_URL = '/api/v1/auth/register/'
LOGIN_URL = '/api/v1/auth/login/'
REFRESH_URL = '/api/v1/auth/refresh/'
LOGOUT_URL = '/api/v1/auth/logout/'
ME_URL = '/api/v1/auth/me/'


class AuthAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()  # remet à zéro les compteurs de throttling

    def create_user(self, email='alice@example.com', **extra):
        return User.objects.create_user(email=email, password=PASSWORD, **extra)

    def login(self, email='alice@example.com'):
        """Connecte l'utilisateur via l'API et retourne {access, refresh}."""
        response = self.client.post(LOGIN_URL, {'email': email, 'password': PASSWORD})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        return response.json()

    def authenticate(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')


class RegisterTests(AuthAPITestCase):
    def register(self, **overrides):
        data = {
            'email': 'alice@example.com',
            'password': PASSWORD,
            'first_name': 'Alice',
            'last_name': 'Martin',
        }
        return self.client.post(REGISTER_URL, data | overrides)

    def test_register_returns_the_user_without_password(self):
        response = self.register()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get()
        self.assertEqual(response.json()['user'], {
            'id': str(user.pk),
            'email': 'alice@example.com',
            'first_name': 'Alice',
            'last_name': 'Martin',
        })
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_returns_usable_tokens(self):
        tokens = self.register().json()

        self.authenticate(tokens['access'])
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_200_OK)
        response = self.client.post(REFRESH_URL, {'refresh': tokens['refresh']})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_register_rejects_an_email_already_used_in_another_case(self):
        self.create_user()

        response = self.register(email='ALICE@example.com')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.json())

    def test_register_rejects_weak_passwords(self):
        weak = {'trop court': 'aB3$x', 'numérique': '82736451928', 'proche de l\'email': 'alice@example'}
        for reason, password in weak.items():
            with self.subTest(reason=reason):
                response = self.register(password=password)

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('password', response.json())
        self.assertFalse(User.objects.exists())

    def test_register_cannot_grant_admin_rights(self):
        self.register(is_staff=True, is_superuser=True)

        user = User.objects.get()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)


class LoginTests(AuthAPITestCase):
    def test_login_returns_access_and_refresh_tokens(self):
        self.create_user()

        self.assertEqual(set(self.login('Alice@Example.com')), {'access', 'refresh'})

    def test_login_rejects_a_wrong_password(self):
        self.create_user()

        response = self.client.post(LOGIN_URL, {'email': 'alice@example.com', 'password': 'faux'})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_rejects_an_inactive_user(self):
        self.create_user(is_active=False)

        response = self.client.post(LOGIN_URL, {'email': 'alice@example.com', 'password': PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class RefreshTests(AuthAPITestCase):
    def test_refresh_token_is_rotated_and_works_only_once(self):
        self.create_user()
        old = self.login()['refresh']

        response = self.client.post(REFRESH_URL, {'refresh': old})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.json()['refresh'], old)

        response = self.client.post(REFRESH_URL, {'refresh': old})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_is_rejected_when_the_user_no_longer_exists(self):
        user = self.create_user()
        refresh = self.login()['refresh']
        user.delete()

        response = self.client.post(REFRESH_URL, {'refresh': refresh})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class LogoutTests(AuthAPITestCase):
    def test_logout_invalidates_the_refresh_token(self):
        self.create_user()
        tokens = self.login()
        self.authenticate(tokens['access'])

        response = self.client.post(LOGOUT_URL, {'refresh': tokens['refresh']})
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        response = self.client.post(REFRESH_URL, {'refresh': tokens['refresh']})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_authentication(self):
        self.create_user()
        refresh = self.login()['refresh']

        response = self.client.post(LOGOUT_URL, {'refresh': refresh})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_rejects_an_invalid_token(self):
        self.create_user()
        self.authenticate(self.login()['access'])

        response = self.client.post(LOGOUT_URL, {'refresh': 'pas-un-token'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('refresh', response.json())

    def test_logout_cannot_invalidate_the_token_of_another_user(self):
        self.create_user()
        self.create_user('bob@example.com')
        bob_refresh = self.login('bob@example.com')['refresh']
        self.authenticate(self.login()['access'])

        response = self.client.post(LOGOUT_URL, {'refresh': bob_refresh})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post(REFRESH_URL, {'refresh': bob_refresh})
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class MeTests(AuthAPITestCase):
    def test_me_returns_the_current_user(self):
        user = self.create_user(first_name='Alice')
        self.create_user('bob@example.com')
        self.authenticate(self.login()['access'])

        response = self.client.get(ME_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {
            'id': str(user.pk),
            'email': 'alice@example.com',
            'first_name': 'Alice',
            'last_name': '',
        })

    def test_me_requires_authentication(self):
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_401_UNAUTHORIZED)
