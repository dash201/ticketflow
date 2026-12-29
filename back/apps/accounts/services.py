from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .emails import queue_email
from .models import User


@transaction.atomic
def register(
    *, email: str, password: str, first_name: str = '', last_name: str = ''
) -> tuple[User, RefreshToken]:
    """Crée un compte et ouvre directement une session pour son propriétaire."""
    user = User.objects.create_user(
        email=email, password=password, first_name=first_name, last_name=last_name
    )
    return user, RefreshToken.for_user(user)


@transaction.atomic
def change_password(*, user: User, new_password: str) -> RefreshToken:
    """Change le mot de passe, ferme toutes les sessions et en rouvre une nouvelle."""
    reset_password(user=user, new_password=new_password)
    return RefreshToken.for_user(user)


def send_password_reset(*, email: str) -> None:
    """Envoie un lien de réinitialisation si un compte actif utilise cet email."""
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    queue_email(
        subject='Réinitialisation de votre mot de passe TicketFlow',
        message=(
            'Pour choisir un nouveau mot de passe, ouvrez ce lien :\n'
            f'{settings.FRONTEND_URL}/reset-password/{uid}/{token}\n\n'
            "Ce lien expire dans une heure. Si vous n'avez rien demandé, ignorez cet email."
        ),
        recipient=user.email,
    )


@transaction.atomic
def reset_password(*, user: User, new_password: str) -> None:
    """Change le mot de passe et ferme toutes les sessions."""
    user.set_password(new_password)
    user.save(update_fields=['password'])
    open_sessions = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in open_sessions],
        ignore_conflicts=True,  # un token peut être invalidé en parallèle par un refresh
    )
