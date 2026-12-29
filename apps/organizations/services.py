import hashlib
import secrets
from datetime import timedelta
from itertools import count

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.tickets.services import STAFF_ROLES, release_tickets

from .models import Invitation, Membership, Organization

SLUG_MAX_LENGTH = Organization._meta.get_field('slug').max_length
INVITATION_LIFETIME = timedelta(days=7)


def generate_slug(name: str) -> str:
    """Slug libre construit depuis le nom : acme, puis acme-2, acme-3..."""
    base = slugify(name) or 'organisation'
    for number in count(1):
        suffix = '' if number == 1 else f'-{number}'
        slug = base[:SLUG_MAX_LENGTH - len(suffix)] + suffix
        if not Organization.objects.filter(slug=slug).exists():
            return slug


@transaction.atomic
def create_organization(*, owner: User, name: str, slug: str = '', auto_assign: bool = False) -> Organization:
    """Crée une organisation dont le créateur est propriétaire et ADMIN."""
    organization = Organization.objects.create(
        name=name, slug=slug or generate_slug(name), owner=owner, auto_assign=auto_assign
    )
    Membership.objects.create(user=owner, organization=organization, role=Membership.Role.ADMIN)
    return organization


@transaction.atomic
def change_role(*, membership: Membership, role: str, changed_by: User) -> Membership:
    if membership.user_id == membership.organization.owner_id and role != Membership.Role.ADMIN:
        raise ValidationError({'role': "Le propriétaire de l'organisation reste toujours admin."})
    membership.role = role
    membership.save(update_fields=['role'])
    if role not in STAFF_ROLES:
        release_tickets(
            organization=membership.organization, agent=membership.user, changed_by=changed_by
        )
    return membership


@transaction.atomic
def remove_member(*, membership: Membership, removed_by: User) -> None:
    """Retire un membre de l'organisation. Son compte n'est pas supprimé."""
    if membership.user_id == removed_by.pk:
        raise ValidationError({'detail': 'Vous ne pouvez pas vous retirer vous-même.'})
    if membership.user_id == membership.organization.owner_id:
        raise ValidationError({'detail': "Le propriétaire de l'organisation ne peut pas être retiré."})
    release_tickets(
        organization=membership.organization, agent=membership.user, changed_by=removed_by
    )
    membership.delete()


@transaction.atomic
def invite_member(*, organization: Organization, email: str, role: str, invited_by: User) -> Invitation:
    """Envoie une invitation par email, que la personne ait déjà un compte ou non.

    Les emails ne sont pas vérifiés à l'inscription : seul le lien reçu prouve que
    le compte appartient bien à la personne invitée.
    """
    if organization.members.filter(email=email).exists():
        raise ValidationError({'email': "Cette personne est déjà membre de l'organisation."})

    token = secrets.token_urlsafe(32)
    # Réinviter le même email remplace l'invitation : l'ancien lien ne marche plus.
    invitation, _ = Invitation.objects.update_or_create(
        organization=organization,
        email=email,
        defaults={
            'role': role,
            'token_hash': _hash_token(token),
            'invited_by': invited_by,
            'expires_at': timezone.now() + INVITATION_LIFETIME,
        },
    )
    organization_name = ' '.join(organization.name.split())  # un sujet d'email tient sur une ligne
    transaction.on_commit(lambda: send_mail(
        subject=f'Invitation à rejoindre {organization_name}',
        message=(
            f"Vous êtes invité à rejoindre l'organisation {organization_name} sur TicketFlow.\n\n"
            f'Connectez-vous ou créez un compte avec cette adresse email, puis ouvrez ce lien :\n'
            f'{settings.FRONTEND_URL}/invitations/{token}\n\n'
            f'Ce lien expire dans {INVITATION_LIFETIME.days} jours.'
        ),
        from_email=None,  # DEFAULT_FROM_EMAIL
        recipient_list=[email],
    ))
    return invitation


@transaction.atomic
def accept_invitation(*, token: str, user: User) -> Organization:
    """Fait entrer l'utilisateur dans l'organisation, puis supprime l'invitation."""
    invitation = (
        Invitation.objects.select_related('organization')
        .filter(token_hash=_hash_token(token), expires_at__gt=timezone.now())
        .first()
    )
    if invitation is None:
        raise ValidationError({'token': 'Invitation invalide ou expirée.'})
    if invitation.email != user.email:
        raise ValidationError({'token': 'Cette invitation est destinée à une autre adresse email.'})
    Membership.objects.get_or_create(
        user=user, organization=invitation.organization, defaults={'role': invitation.role}
    )
    invitation.delete()
    return invitation.organization


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
