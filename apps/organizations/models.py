import uuid

from django.conf import settings
from django.db import models


class OrganizationQuerySet(models.QuerySet):
    def for_user(self, user):
        """Organisations dont l'utilisateur est membre, avec son rôle dans `role`."""
        return self.filter(memberships__user=user).annotate(role=models.F('memberships__role'))


class Organization(models.Model):
    """Espace isolé d'un client de la plateforme : toutes ses données y sont rattachées."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('nom', max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    # PROTECT : supprimer un compte ne doit jamais effacer une organisation et ses tickets.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='owned_organizations',
        verbose_name='propriétaire',
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through='Membership',
        related_name='organizations',
        verbose_name='membres',
    )
    auto_assign = models.BooleanField('assignation automatique', default=False)
    created_at = models.DateTimeField('créée le', auto_now_add=True)
    updated_at = models.DateTimeField('modifiée le', auto_now=True)

    objects = OrganizationQuerySet.as_manager()

    class Meta:
        verbose_name = 'organisation'
        ordering = ('name',)

    def __str__(self):
        return self.name


class Membership(models.Model):
    """Rattache un utilisateur à une organisation, avec un seul rôle."""

    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        AGENT = 'AGENT', 'Agent'
        CLIENT = 'CLIENT', 'Client'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='memberships',
        verbose_name='utilisateur',
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='memberships',
        verbose_name='organisation',
    )
    role = models.CharField('rôle', max_length=10, choices=Role)
    joined_at = models.DateTimeField('membre depuis', auto_now_add=True)

    class Meta:
        verbose_name = 'membre'
        constraints = [
            models.UniqueConstraint(
                fields=('user', 'organization'), name='membership_unique_user_organization'
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=('ADMIN', 'AGENT', 'CLIENT')),
                name='membership_role_valid',
            ),
        ]
        indexes = [
            models.Index(fields=('organization', 'role'), name='membership_org_role_idx'),
        ]

    def __str__(self):
        return f'{self.user} – {self.organization} ({self.role})'


class Invitation(models.Model):
    """Invitation en attente, envoyée à un email sans compte. Supprimée une fois utilisée."""

    class Role(models.TextChoices):
        AGENT = 'AGENT', 'Agent'
        CLIENT = 'CLIENT', 'Client'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='invitations',
        verbose_name='organisation',
    )
    email = models.EmailField('adresse email')
    role = models.CharField('rôle', max_length=10, choices=Role)
    # Seule l'empreinte est stockée : une fuite de la base ne permet pas d'utiliser les liens.
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='+',
        verbose_name='invité par',
    )
    created_at = models.DateTimeField('créée le', auto_now_add=True)
    expires_at = models.DateTimeField('expire le')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('organization', 'email'), name='invitation_unique_organization_email'
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=('AGENT', 'CLIENT')), name='invitation_role_valid'
            ),
        ]

    def __str__(self):
        return f'{self.email} – {self.organization} ({self.role})'
