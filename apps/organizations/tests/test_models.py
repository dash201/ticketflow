import uuid

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from apps.organizations.models import Membership, Organization

User = get_user_model()


class OrganizationTestCase(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(email='alice@example.com')
        self.acme = Organization.objects.create(name='Acme', slug='acme', owner=self.alice)


class OrganizationTests(OrganizationTestCase):
    def test_defaults(self):
        self.assertIsInstance(self.acme.pk, uuid.UUID)
        self.assertFalse(self.acme.auto_assign)
        self.assertEqual(str(self.acme), 'Acme')

    def test_slug_is_unique(self):
        with self.assertRaises(IntegrityError):
            Organization.objects.create(name='Autre', slug='acme', owner=self.alice)

    def test_owner_cannot_be_deleted_while_the_organization_exists(self):
        with self.assertRaises(ProtectedError):
            self.alice.delete()


class MembershipTests(OrganizationTestCase):
    def test_user_has_a_single_role_per_organization(self):
        Membership.objects.create(user=self.alice, organization=self.acme, role=Membership.Role.ADMIN)

        with self.assertRaises(IntegrityError):
            Membership.objects.create(
                user=self.alice, organization=self.acme, role=Membership.Role.AGENT
            )

    def test_user_can_have_a_different_role_in_each_organization(self):
        globex = Organization.objects.create(name='Globex', slug='globex', owner=self.alice)
        Membership.objects.create(user=self.alice, organization=self.acme, role=Membership.Role.ADMIN)
        Membership.objects.create(user=self.alice, organization=globex, role=Membership.Role.CLIENT)

        self.assertCountEqual(self.alice.organizations.all(), [self.acme, globex])
        self.assertEqual(self.alice.get_role(self.acme), Membership.Role.ADMIN)
        self.assertEqual(self.alice.get_role(globex), Membership.Role.CLIENT)

    def test_user_has_no_role_in_an_organization_they_do_not_belong_to(self):
        bob = User.objects.create_user(email='bob@example.com')

        self.assertIsNone(bob.get_role(self.acme))

    def test_database_rejects_unknown_or_missing_roles(self):
        for role in ('BOSS', ''):
            with self.subTest(role=role), self.assertRaises(IntegrityError), transaction.atomic():
                Membership.objects.create(user=self.alice, organization=self.acme, role=role)


class OrganizationAdminTests(OrganizationTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_superuser(email='admin@example.com'))

    def test_admin_can_search_organizations(self):
        response = self.client.get(
            reverse('admin:organizations_organization_changelist'), {'q': 'acme'}
        )

        self.assertContains(response, 'Acme')

    def test_admin_sees_the_members_of_an_organization(self):
        bob = User.objects.create_user(email='bob@example.com')
        Membership.objects.create(user=bob, organization=self.acme, role=Membership.Role.AGENT)

        response = self.client.get(
            reverse('admin:organizations_organization_change', args=[self.acme.pk])
        )

        self.assertContains(response, 'bob@example.com')
