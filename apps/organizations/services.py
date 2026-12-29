from itertools import count

from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import User

from .models import Membership, Organization

SLUG_MAX_LENGTH = Organization._meta.get_field('slug').max_length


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
