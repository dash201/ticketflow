from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from apps.organizations.models import Membership, Organization

User = get_user_model()
Role = Membership.Role

LIST_URL = '/api/v1/organizations/'


def detail_url(slug):
    return f'{LIST_URL}{slug}/'


class OrganizationAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()  # remet à zéro les compteurs de throttling
        self.alice = User.objects.create_user(email='alice@example.com')
        self.client.force_authenticate(self.alice)

    def create_organization(self, slug, **members):
        """Crée une organisation ; `members` associe un rôle à un utilisateur : ADMIN=alice."""
        owner = User.objects.create_user(email=f'owner@{slug}.example.com')
        organization = Organization.objects.create(name=slug.title(), slug=slug, owner=owner)
        members = [(owner, Role.ADMIN)] + [(user, role) for role, user in members.items()]
        for user, role in members:
            Membership.objects.create(user=user, organization=organization, role=role)
        return organization
