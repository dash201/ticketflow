import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Crée des utilisateurs identifiés par leur email, sans username."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        # Tout en minuscules : un seul compte par email, quelle que soit la casse.
        return super().normalize_email(email).strip().lower()

    def get_by_natural_key(self, email):
        return super().get_by_natural_key(self.normalize_email(email))

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("L'adresse email est obligatoire.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if not (extra_fields['is_staff'] and extra_fields['is_superuser']):
            raise ValueError('Un superutilisateur doit avoir is_staff=True et is_superuser=True.')
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Utilisateur de la plateforme. Ses rôles sont portés par Membership, pas ici."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField('adresse email', unique=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    objects = UserManager()

    def get_role(self, organization):
        """Rôle de l'utilisateur dans l'organisation, ou None s'il n'en est pas membre."""
        return self.memberships.filter(organization=organization).values_list('role', flat=True).first()
