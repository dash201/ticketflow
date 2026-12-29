import re
from datetime import timedelta

from django.core import mail
from django.utils import timezone
from rest_framework import status

from apps.organizations.models import Invitation

from .base import OrganizationAPITestCase, Role, User, detail_url

INVITE_URL = detail_url('acme') + 'invite/'
INVITATIONS_URL = detail_url('acme') + 'invitations/'
ACCEPT_URL = '/api/v1/invitations/accept/'


class InvitationAPITestCase(OrganizationAPITestCase):
    def setUp(self):
        super().setUp()
        self.acme = self.create_organization('acme', ADMIN=self.alice)

    def invite(self, email='bob@example.com', role='AGENT'):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(INVITE_URL, {'email': email, 'role': role})

    def sent_token(self):
        """Token contenu dans le lien du dernier email envoyé."""
        return re.search(r'/invitations/([\w-]+)', mail.outbox[-1].body).group(1)

    def accept(self, token, user):
        self.client.force_authenticate(user)
        return self.client.post(ACCEPT_URL, {'token': token})


class InviteTests(InvitationAPITestCase):
    def test_existing_user_must_accept_before_becoming_a_member(self):
        bob = User.objects.create_user(email='bob@example.com')

        response = self.invite('Bob@Example.com')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(mail.outbox[0].to, ['bob@example.com'])
        self.assertIsNone(bob.get_role(self.acme))

        self.accept(self.sent_token(), bob)
        self.assertEqual(bob.get_role(self.acme), Role.AGENT)

    def test_response_does_not_reveal_whether_the_email_has_an_account(self):
        User.objects.create_user(email='bob@example.com')

        with_account = self.invite('bob@example.com')
        without_account = self.invite('eve@example.com')

        self.assertEqual(with_account.status_code, without_account.status_code)
        self.assertEqual(set(with_account.json()), set(without_account.json()))

    def test_unknown_email_receives_an_invitation(self):
        response = self.invite('Bob@Example.com', 'CLIENT')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual((data['email'], data['role']), ('bob@example.com', 'CLIENT'))
        self.assertEqual(mail.outbox[0].to, ['bob@example.com'])
        self.assertIn('Acme', mail.outbox[0].subject)

    def test_token_is_only_known_by_the_recipient(self):
        response = self.invite()

        token = self.sent_token()
        self.assertNotIn(token, response.content.decode())
        self.assertNotIn(token, str(Invitation.objects.values().get()))

    def test_inviting_again_replaces_the_previous_invitation(self):
        self.invite(role='AGENT')
        old_token = self.sent_token()

        self.assertEqual(self.invite(role='CLIENT').status_code, status.HTTP_201_CREATED)

        self.assertEqual(Invitation.objects.get().role, Role.CLIENT)
        bob = User.objects.create_user(email='bob@example.com')
        self.assertEqual(self.accept(old_token, bob).status_code, status.HTTP_400_BAD_REQUEST)

    def test_existing_member_cannot_be_invited(self):
        response = self.invite('owner@acme.example.com', 'CLIENT')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.acme.owner.get_role(self.acme), Role.ADMIN)

    def test_admin_role_cannot_be_given_by_invitation(self):
        response = self.invite(role='ADMIN')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('role', response.json())

    def test_organization_name_on_several_lines_does_not_break_the_email(self):
        self.acme.name = 'Acme\nBcc: tous@example.com'
        self.acme.save()

        self.assertEqual(self.invite().status_code, status.HTTP_201_CREATED)
        self.assertEqual(mail.outbox[0].recipients(), ['bob@example.com'])


class InvitationPermissionTests(InvitationAPITestCase):
    def test_only_admins_manage_invitations(self):
        self.invite()
        invitation_url = f'{INVITATIONS_URL}{Invitation.objects.get().pk}/'
        agent = User.objects.create_user(email='agent@example.com')
        client = User.objects.create_user(email='client@example.com')
        self.acme.memberships.create(user=agent, role=Role.AGENT)
        self.acme.memberships.create(user=client, role=Role.CLIENT)
        stranger = User.objects.create_user(email='stranger@example.com')

        for user, expected in ((agent, 403), (client, 403), (stranger, 404), (None, 401)):
            for method, url in (('post', INVITE_URL), ('get', INVITATIONS_URL), ('delete', invitation_url)):
                with self.subTest(user=user, method=method):
                    self.client.force_authenticate(user)
                    self.assertEqual(getattr(self.client, method)(url).status_code, expected)


class ManageInvitationsTests(InvitationAPITestCase):
    def test_admin_sees_only_the_invitations_of_the_organization(self):
        self.invite()
        globex = self.create_organization('globex')
        Invitation.objects.create(
            organization=globex, email='eve@example.com', role=Role.CLIENT, token_hash='x',
            invited_by=globex.owner, expires_at=timezone.now(),
        )

        response = self.client.get(INVITATIONS_URL)

        self.assertEqual([item['email'] for item in response.json()['results']], ['bob@example.com'])

    def test_cancelled_invitation_no_longer_works(self):
        self.invite()

        response = self.client.delete(f'{INVITATIONS_URL}{Invitation.objects.get().pk}/')

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        bob = User.objects.create_user(email='bob@example.com')
        self.assertEqual(self.accept(self.sent_token(), bob).status_code, status.HTTP_400_BAD_REQUEST)


class AcceptInvitationTests(InvitationAPITestCase):
    def setUp(self):
        super().setUp()
        self.invite(role='AGENT')
        self.bob = User.objects.create_user(email='bob@example.com')

    def test_new_user_joins_with_the_invited_role(self):
        response = self.accept(self.sent_token(), self.bob)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual((response.json()['slug'], response.json()['role']), ('acme', 'AGENT'))
        self.assertEqual(self.bob.get_role(self.acme), Role.AGENT)

    def test_invitation_works_only_once(self):
        self.accept(self.sent_token(), self.bob)

        response = self.accept(self.sent_token(), self.bob)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_invitation_is_rejected(self):
        Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

        response = self.accept(self.sent_token(), self.bob)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIsNone(self.bob.get_role(self.acme))

    def test_invitation_for_another_email_is_rejected(self):
        eve = User.objects.create_user(email='eve@example.com')

        response = self.accept(self.sent_token(), eve)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIsNone(eve.get_role(self.acme))
        self.assertTrue(Invitation.objects.exists())

    def test_accepting_does_not_change_the_role_of_a_member(self):
        self.acme.memberships.create(user=self.bob, role=Role.ADMIN)

        response = self.accept(self.sent_token(), self.bob)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.bob.get_role(self.acme), Role.ADMIN)

    def test_accepting_requires_authentication(self):
        response = self.accept(self.sent_token(), None)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
