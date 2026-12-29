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


class CreateOrganizationTests(OrganizationAPITestCase):
    def test_creator_becomes_owner_and_admin(self):
        response = self.client.post(LIST_URL, {'name': 'Acme Corp'})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        organization = Organization.objects.get()
        data = response.json()
        self.assertEqual(data['id'], str(organization.pk))
        self.assertEqual(data['name'], 'Acme Corp')
        self.assertEqual(data['slug'], 'acme-corp')
        self.assertEqual(data['role'], 'ADMIN')
        self.assertIs(data['auto_assign'], False)
        self.assertEqual(organization.owner, self.alice)
        self.assertEqual(self.alice.get_role(organization), Role.ADMIN)

    def test_generated_slug_gets_a_number_when_taken(self):
        slugs = [self.client.post(LIST_URL, {'name': 'Acme'}).json()['slug'] for _ in range(3)]

        self.assertEqual(slugs, ['acme', 'acme-2', 'acme-3'])

    def test_generated_slug_fits_in_the_column_even_with_a_number(self):
        name = 'a' * 100
        self.client.post(LIST_URL, {'name': name})

        slug = self.client.post(LIST_URL, {'name': name}).json()['slug']

        self.assertEqual(slug, 'a' * 98 + '-2')

    def test_name_without_latin_letters_still_gets_a_slug(self):
        response = self.client.post(LIST_URL, {'name': '北京'})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.json()['slug'], 'organisation')

    def test_custom_slug_is_saved_in_lowercase(self):
        response = self.client.post(LIST_URL, {'name': 'Acme', 'slug': 'Support-ACME'})

        self.assertEqual(response.json()['slug'], 'support-acme')

    def test_custom_slug_already_taken_is_rejected(self):
        self.create_organization('acme')

        response = self.client.post(LIST_URL, {'name': 'Autre', 'slug': 'ACME'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('slug', response.json())

    def test_name_is_required(self):
        response = self.client.post(LIST_URL, {'name': '  '})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('name', response.json())


class ListOrganizationsTests(OrganizationAPITestCase):
    def test_user_sees_only_their_organizations_with_their_own_role(self):
        self.create_organization('acme', AGENT=self.alice)
        self.create_organization('globex', CLIENT=self.alice)
        self.create_organization('initech')

        response = self.client.get(LIST_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [(item['slug'], item['role']) for item in response.json()['results']],
            [('acme', 'AGENT'), ('globex', 'CLIENT')],
        )


class RetrieveOrganizationTests(OrganizationAPITestCase):
    def test_every_member_can_see_the_organization(self):
        for role in Role.values:
            with self.subTest(role=role):
                slug = f'org-{role.lower()}'
                self.create_organization(slug, **{role: self.alice})

                response = self.client.get(detail_url(slug))

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.json()['role'], role)

    def test_organization_is_hidden_from_non_members(self):
        self.create_organization('acme')

        response = self.client.get(detail_url('acme'))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class UpdateOrganizationTests(OrganizationAPITestCase):
    def test_admin_changes_the_settings(self):
        organization = self.create_organization('acme', ADMIN=self.alice)

        response = self.client.patch(detail_url('acme'), {'name': 'Acme SAS', 'auto_assign': True})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['name'], 'Acme SAS')
        organization.refresh_from_db()
        self.assertEqual(organization.name, 'Acme SAS')
        self.assertTrue(organization.auto_assign)

    def test_slug_and_owner_cannot_be_changed(self):
        organization = self.create_organization('acme', ADMIN=self.alice)
        owner = organization.owner

        self.client.patch(detail_url('acme'), {'slug': 'autre', 'owner': str(self.alice.pk)})

        organization.refresh_from_db()
        self.assertEqual(organization.slug, 'acme')
        self.assertEqual(organization.owner, owner)

    def test_agents_and_clients_cannot_change_the_settings(self):
        for role in (Role.AGENT, Role.CLIENT):
            with self.subTest(role=role):
                slug = f'org-{role.lower()}'
                organization = self.create_organization(slug, **{role: self.alice})

                response = self.client.patch(detail_url(slug), {'name': 'Pirate'})

                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
                organization.refresh_from_db()
                self.assertNotEqual(organization.name, 'Pirate')

    def test_admin_of_another_organization_cannot_change_the_settings(self):
        self.create_organization('globex', ADMIN=self.alice)
        organization = self.create_organization('acme')

        response = self.client.patch(detail_url('acme'), {'name': 'Pirate'})

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        organization.refresh_from_db()
        self.assertEqual(organization.name, 'Acme')


class AuthenticationTests(OrganizationAPITestCase):
    def test_every_endpoint_requires_authentication(self):
        self.create_organization('acme')
        self.client.force_authenticate(None)

        for method, url in (
            ('get', LIST_URL), ('post', LIST_URL), ('get', detail_url('acme')), ('patch', detail_url('acme')),
        ):
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
