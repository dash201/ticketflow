from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


@transaction.atomic
def register(*, email: str, password: str, first_name: str = '', last_name: str = '') -> tuple[User, RefreshToken]:
    """Crée un compte et ouvre directement une session pour son propriétaire."""
    user = User.objects.create_user(
        email=email, password=password, first_name=first_name, last_name=last_name
    )
    return user, RefreshToken.for_user(user)
