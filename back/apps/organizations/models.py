import uuid
from zoneinfo import available_timezones

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def validate_timezone(value):
    if value not in available_timezones():
        raise ValidationError('Fuseau horaire inconnu. Exemple : Africa/Lagos.')


def validate_https(value):
    # Une fonction, car DRF ignore les URLValidator déclarés sur un modèle.
    if not value.startswith('https://'):
        raise ValidationError("L'adresse doit commencer par https://.")


class OrganizationQuerySet(models.QuerySet):
    def for_user(self, user):
        """Organisations dont l'utilisateur est membre, avec son rôle dans `role`."""
        return self.filter(memberships__user=user).annotate(role=models.F('memberships__role'))


class Organization(models.Model):
    """Espace isolé d'un client de la plateforme : toutes ses données y sont rattachées."""

    class Plan(models.TextChoices):
        FREE = 'FREE', 'Free'
        PRO = 'PRO', 'Pro'
        ENTERPRISE = 'ENTERPRISE', 'Enterprise'

    class Language(models.TextChoices):
        FRENCH = 'fr', 'Français'
        ENGLISH = 'en', 'Anglais'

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
    # Change seulement depuis l'admin Django : une organisation ne choisit pas son plan elle-même.
    plan = models.CharField(max_length=10, choices=Plan, default=Plan.FREE)
    auto_assign = models.BooleanField('assignation automatique', default=False)
    public_form = models.BooleanField(
        'formulaire public',
        default=True,
        help_text='Permet à un client de créer un ticket sans compte ni invitation.',
    )
    logo_url = models.URLField('logo', max_length=500, blank=True, validators=[validate_https])
    timezone = models.CharField(
        'fuseau horaire',
        max_length=50,
        default='Africa/Lagos',
        validators=[validate_timezone],
        help_text="Utilisé pour les dates de l'export CSV.",
    )
    language = models.CharField(
        'langue par défaut',
        max_length=2,
        choices=Language,
        default=Language.FRENCH,
        help_text="Langue à afficher par le frontend. Les messages de l'API restent en français.",
    )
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
    """Invitation en attente, envoyée par email. Supprimée une fois utilisée."""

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
