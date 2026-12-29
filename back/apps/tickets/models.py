import uuid

from django.conf import settings
from django.db import models

from apps.organizations.models import Membership, Organization


class ActiveManager(models.Manager):
    """Masque les objets supprimés logiquement."""

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class TicketQuerySet(models.QuerySet):
    def visible_to(self, user, role):
        """Tickets qu'un membre peut voir selon son rôle : un client ne voit que les siens."""
        return self.filter(created_by=user) if role == Membership.Role.CLIENT else self


class Ticket(models.Model):
    class Status(models.TextChoices):
        NEW = 'NEW', 'Nouveau'
        OPEN = 'OPEN', 'Ouvert'
        PENDING = 'PENDING', 'En attente du client'
        RESOLVED = 'RESOLVED', 'Résolu'
        CLOSED = 'CLOSED', 'Fermé'

    class Priority(models.TextChoices):
        LOW = 'LOW', 'Basse'
        MEDIUM = 'MEDIUM', 'Moyenne'
        HIGH = 'HIGH', 'Haute'
        URGENT = 'URGENT', 'Urgente'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name='tickets', verbose_name='organisation'
    )
    number = models.PositiveIntegerField('numéro', editable=False)
    subject = models.CharField('sujet', max_length=255)
    description = models.TextField()
    status = models.CharField('statut', max_length=10, choices=Status, default=Status.NEW)
    priority = models.CharField('priorité', max_length=10, choices=Priority, default=Priority.MEDIUM)
    # Vide quand le ticket vient du formulaire public : guest_name et guest_email le remplacent.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='created_tickets',
        verbose_name='créé par',
    )
    guest_name = models.CharField('nom du client sans compte', max_length=150, blank=True)
    guest_email = models.EmailField('email du client sans compte', blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
        verbose_name='assigné à',
    )
    created_at = models.DateTimeField('créé le', auto_now_add=True)
    updated_at = models.DateTimeField('modifié le', auto_now=True)
    # Sert à la fermeture automatique et au temps moyen de résolution. Vidé à la réouverture.
    resolved_at = models.DateTimeField('résolu le', null=True, blank=True, editable=False)
    is_deleted = models.BooleanField('supprimé', default=False)

    objects = ActiveManager.from_queryset(TicketQuerySet)()
    all_objects = models.Manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('organization', 'number'), name='ticket_unique_organization_number'
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=('NEW', 'OPEN', 'PENDING', 'RESOLVED', 'CLOSED')),
                name='ticket_status_valid',
            ),
            models.CheckConstraint(
                condition=models.Q(priority__in=('LOW', 'MEDIUM', 'HIGH', 'URGENT')),
                name='ticket_priority_valid',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(created_by__isnull=False, guest_email='')
                    | (models.Q(created_by__isnull=True) & ~models.Q(guest_email=''))
                ),
                name='ticket_account_or_guest',
            ),
        ]
        # Toutes les requêtes filtrent d'abord par organisation.
        indexes = [
            models.Index(fields=('organization', 'status'), name='ticket_org_status_idx'),
            models.Index(fields=('organization', 'priority'), name='ticket_org_priority_idx'),
            models.Index(fields=('organization', '-created_at'), name='ticket_org_created_idx'),
        ]

    def __str__(self):
        return f'{self.reference} – {self.subject}'

    @property
    def reference(self) -> str:
        return f'TF-{self.number:03d}'

    @property
    def requester_email(self):
        return self.created_by.email if self.created_by else self.guest_email


class CommentQuerySet(models.QuerySet):
    def visible_to(self, role):
        """Un client ne voit pas les commentaires internes."""
        return self.filter(is_internal=False) if role == Membership.Role.CLIENT else self


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, on_delete=models.PROTECT, related_name='comments')
    # Vide quand le client répond sans compte, par le lien de suivi du ticket.
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='comments',
        verbose_name='auteur',
    )
    body = models.TextField('texte')
    is_internal = models.BooleanField('interne', default=False)
    created_at = models.DateTimeField('créé le', auto_now_add=True)
    updated_at = models.DateTimeField('modifié le', auto_now=True)
    is_deleted = models.BooleanField('supprimé', default=False)

    objects = ActiveManager.from_queryset(CommentQuerySet)()
    all_objects = models.Manager()

    class Meta:
        verbose_name = 'commentaire'
        indexes = [models.Index(fields=('ticket', 'created_at'), name='comment_ticket_created_idx')]

    def __str__(self):
        return f'{self.author_email} sur {self.ticket}'

    @property
    def by_guest(self):
        return self.author_id is None

    @property
    def author_email(self):
        return self.ticket.guest_email if self.by_guest else self.author.email


class TicketHistory(models.Model):
    """Trace d'un changement de statut, de priorité ou d'assignation."""

    class Field(models.TextChoices):
        STATUS = 'status', 'Statut'
        PRIORITY = 'priority', 'Priorité'
        ASSIGNED_TO = 'assigned_to', 'Assignation'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, on_delete=models.PROTECT, related_name='history')
    # Vide quand le système agit seul (fermeture automatique), ou un client sans compte.
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        related_name='+',
        verbose_name='modifié par',
    )
    by_guest = models.BooleanField('par un client sans compte', default=False)
    field = models.CharField('champ', max_length=50, choices=Field)
    old_value = models.CharField('ancienne valeur', max_length=255, null=True)
    # Vide quand un ticket est désassigné.
    new_value = models.CharField('nouvelle valeur', max_length=255, null=True)
    created_at = models.DateTimeField('date', auto_now_add=True)

    class Meta:
        verbose_name = 'historique'
        verbose_name_plural = 'historique'
        indexes = [models.Index(fields=('ticket', 'created_at'), name='history_ticket_created_idx')]

    def __str__(self):
        return f'{self.ticket} : {self.field} {self.old_value} → {self.new_value}'
