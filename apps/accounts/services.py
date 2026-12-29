from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


@transaction.atomic
def register(*, email: str, password: str, first_name: str = '', last_name: str = '') -> tuple[User, RefreshToken]:
    """Crée un compte et ouvre directement une session pour son propriétaire."""
    user = User.objects.create_user(
        email=email, password=password, first_name=first_name, last_name=last_name
    )
    return user, RefreshToken.for_user(user)


@transaction.atomic
def change_password(*, user: User, new_password: str) -> RefreshToken:
    """Change le mot de passe, ferme toutes les sessions et en rouvre une nouvelle."""
    user.set_password(new_password)
    user.save(update_fields=['password'])
    open_sessions = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in open_sessions],
        ignore_conflicts=True,  # un token peut être invalidé en parallèle par un refresh
    )
    return RefreshToken.for_user(user)
