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
