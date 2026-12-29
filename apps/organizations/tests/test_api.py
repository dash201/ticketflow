from rest_framework import status

from apps.organizations.models import Organization

from .base import LIST_URL, OrganizationAPITestCase, Role, detail_url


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


class SettingsTests(OrganizationAPITestCase):
    def test_default_settings(self):
        data = self.client.post(LIST_URL, {'name': 'Acme'}).json()

        self.assertEqual(
            {field: data[field] for field in ('plan', 'logo_url', 'timezone', 'language')},
            {'plan': 'FREE', 'logo_url': '', 'timezone': 'Africa/Lagos', 'language': 'fr'},
        )

    def test_admin_chooses_the_settings(self):
        settings = {
            'logo_url': 'https://example.com/logo.png', 'timezone': 'Europe/Paris', 'language': 'en',
        }
        created = self.client.post(LIST_URL, {'name': 'Acme', **settings})
        self.create_organization('globex', ADMIN=self.alice)
        updated = self.client.patch(detail_url('globex'), settings)

        for response, expected in ((created, 201), (updated, 200)):
            self.assertEqual(response.status_code, expected)
            self.assertEqual(settings, {field: response.json()[field] for field in settings})

    def test_invalid_settings_are_rejected(self):
        self.create_organization('acme', ADMIN=self.alice)

        for field, value in (
            ('timezone', 'Mars/Olympus'), ('timezone', '../etc/passwd'), ('timezone', ''),
            ('language', 'xx'), ('logo_url', 'http://example.com/logo.png'), ('logo_url', 'javascript:x'),
        ):
            with self.subTest(field=field, value=value):
                response = self.client.patch(detail_url('acme'), {field: value}, format='json')

                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json())

    def test_admins_cannot_upgrade_their_own_plan(self):
        created = self.client.post(LIST_URL, {'name': 'Acme', 'plan': 'ENTERPRISE'})
        updated = self.client.patch(detail_url('acme'), {'plan': 'ENTERPRISE'})

        self.assertEqual((created.json()['plan'], updated.json()['plan']), ('FREE', 'FREE'))
