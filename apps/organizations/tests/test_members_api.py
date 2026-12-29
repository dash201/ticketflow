from rest_framework import status

from apps.organizations.models import Membership

from .base import OrganizationAPITestCase, Role, User, detail_url

MEMBERS_URL = detail_url('acme') + 'members/'


class MembersAPITestCase(OrganizationAPITestCase):
    def setUp(self):
        super().setUp()
        self.bob = User.objects.create_user(email='bob@example.com', first_name='Bob')

    def membership(self, user):
        return Membership.objects.get(user=user, organization=self.acme)

    def url(self, user):
        return f'{MEMBERS_URL}{self.membership(user).pk}/'


class ListMembersTests(MembersAPITestCase):
    def test_admins_and_agents_see_the_members(self):
        self.acme = self.create_organization('acme', AGENT=self.alice, CLIENT=self.bob)
        self.create_organization('globex', AGENT=self.bob)

        for user in (self.acme.owner, self.alice):
            with self.subTest(user=user):
                self.client.force_authenticate(user)
                response = self.client.get(MEMBERS_URL)

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(
                    [(item['user']['email'], item['role']) for item in response.json()['results']],
                    [
                        ('owner@acme.example.com', 'ADMIN'),
                        ('alice@example.com', 'AGENT'),
                        ('bob@example.com', 'CLIENT'),
                    ],
                )

    def test_members_can_be_filtered_by_role(self):
        self.acme = self.create_organization('acme', AGENT=self.alice, CLIENT=self.bob)

        response = self.client.get(MEMBERS_URL, {'role': 'CLIENT'})

        self.assertEqual([i['user']['email'] for i in response.json()['results']], ['bob@example.com'])

    def test_clients_cannot_see_the_members(self):
        self.create_organization('acme', CLIENT=self.alice)

        self.assertEqual(self.client.get(MEMBERS_URL).status_code, status.HTTP_403_FORBIDDEN)

    def test_members_are_hidden_from_non_members(self):
        self.create_organization('acme')

        self.assertEqual(self.client.get(MEMBERS_URL).status_code, status.HTTP_404_NOT_FOUND)


class ChangeRoleTests(MembersAPITestCase):
    def test_admin_changes_a_role(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice, CLIENT=self.bob)

        response = self.client.patch(self.url(self.bob), {'role': 'AGENT'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['role'], 'AGENT')
        self.assertEqual(self.bob.get_role(self.acme), Role.AGENT)

    def test_unknown_role_is_rejected(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice, CLIENT=self.bob)

        response = self.client.patch(self.url(self.bob), {'role': 'BOSS'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_always_stays_admin(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice)

        response = self.client.patch(self.url(self.acme.owner), {'role': 'CLIENT'})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.acme.owner.get_role(self.acme), Role.ADMIN)

    def test_agent_cannot_promote_themselves(self):
        self.acme = self.create_organization('acme', AGENT=self.alice)

        response = self.client.patch(self.url(self.alice), {'role': 'ADMIN'})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.alice.get_role(self.acme), Role.AGENT)


class RemoveMemberTests(MembersAPITestCase):
    def test_admin_removes_a_member_without_deleting_the_account(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice, CLIENT=self.bob)

        response = self.client.delete(self.url(self.bob))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertIsNone(self.bob.get_role(self.acme))
        self.assertTrue(User.objects.filter(pk=self.bob.pk).exists())

    def test_admin_cannot_remove_themselves(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice)

        response = self.client.delete(self.url(self.alice))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.alice.get_role(self.acme), Role.ADMIN)

    def test_owner_cannot_be_removed(self):
        self.acme = self.create_organization('acme', ADMIN=self.alice)

        response = self.client.delete(self.url(self.acme.owner))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_agent_cannot_remove_a_member(self):
        self.acme = self.create_organization('acme', AGENT=self.alice, CLIENT=self.bob)

        response = self.client.delete(self.url(self.bob))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.bob.get_role(self.acme), Role.CLIENT)

    def test_admin_cannot_reach_a_member_of_another_organization(self):
        self.create_organization('acme', ADMIN=self.alice)
        globex = self.create_organization('globex', CLIENT=self.bob)
        membership = Membership.objects.get(user=self.bob, organization=globex)

        for method in ('patch', 'delete'):
            with self.subTest(method=method):
                response = getattr(self.client, method)(f'{MEMBERS_URL}{membership.pk}/', {'role': 'ADMIN'})
                self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.bob.get_role(globex), Role.CLIENT)
