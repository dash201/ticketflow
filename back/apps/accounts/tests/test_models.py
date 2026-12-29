import uuid

from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

PASSWORD = 'Un-mot-de-passe-solide-42'


class CreateUserTests(TestCase):
    def test_user_is_created_with_email_and_no_username(self):
        user = User.objects.create_user(email='alice@example.com', password=PASSWORD)

        self.assertEqual(user.email, 'alice@example.com')
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_primary_key_is_a_uuid(self):
        user = User.objects.create_user(email='alice@example.com', password=PASSWORD)

        self.assertIsInstance(user.pk, uuid.UUID)

    def test_email_is_required(self):
        with self.assertRaisesMessage(ValueError, "L'adresse email est obligatoire."):
            User.objects.create_user(email='', password=PASSWORD)

    def test_email_is_unique_regardless_of_case(self):
        User.objects.create_user(email='alice@example.com', password=PASSWORD)

        with self.assertRaises(IntegrityError):
            User.objects.create_user(email='Alice@Example.com', password=PASSWORD)


class CreateSuperuserTests(TestCase):
    def test_superuser_has_admin_rights(self):
        admin = User.objects.create_superuser(email='admin@example.com', password=PASSWORD)

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_superuser_cannot_be_created_without_admin_rights(self):
        for flag in ('is_staff', 'is_superuser'):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                User.objects.create_superuser(
                    email='admin@example.com', password=PASSWORD, **{flag: False}
                )


class LoginTests(TestCase):
    def test_user_logs_in_with_email_in_any_case(self):
        user = User.objects.create_user(email='alice@example.com', password=PASSWORD)

        self.assertEqual(authenticate(username='ALICE@example.com', password=PASSWORD), user)


class UserAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(email='admin@example.com', password=PASSWORD)
        self.client.force_login(self.admin)

    def test_admin_can_search_users_by_email(self):
        response = self.client.get(reverse('admin:accounts_user_changelist'), {'q': 'admin@'})

        self.assertContains(response, 'admin@example.com')

    def test_admin_can_open_a_user(self):
        response = self.client.get(reverse('admin:accounts_user_change', args=[self.admin.pk]))

        self.assertEqual(response.status_code, 200)

    def test_admin_can_add_a_user(self):
        self.client.post(reverse('admin:accounts_user_add'), {
            'email': 'Bob@Example.com',
            'usable_password': 'true',
            'password1': PASSWORD,
            'password2': PASSWORD,
        })

        self.assertTrue(User.objects.get(email='bob@example.com').check_password(PASSWORD))
