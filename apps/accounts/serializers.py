from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


def check_password_strength(password: str, *, user: User, field: str) -> None:
    """Applique les règles Django et rattache les erreurs au champ indiqué."""
    try:
        validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from error


class UserSerializer(serializers.ModelSerializer):
    # Déclaré ici car l'unicité doit être vérifiée après la mise en minuscules.
    email = serializers.EmailField(max_length=254)

    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'last_name')

    def validate_email(self, value):
        email = User.objects.normalize_email(value)
        others = User.objects.filter(email=email)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError('Un compte existe déjà avec cet email.')
        return email


class RegisterSerializer(UserSerializer):
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name')

    def validate(self, attrs):
        # L'utilisateur non enregistré sert à refuser un mot de passe proche de l'email ou du nom.
        password = attrs['password']
        user = User(**{key: value for key, value in attrs.items() if key != 'password'})
        check_password_strength(password, user=user, field='password')
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    new_password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    def validate_old_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('Mot de passe actuel incorrect.')
        return value

    def validate(self, attrs):
        user = self.context['request'].user
        check_password_strength(attrs['new_password'], user=user, field='new_password')
        return attrs


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        # Sans cela, le token d'un compte supprimé provoque une erreur 500.
        try:
            return super().validate(attrs)
        except User.DoesNotExist as error:
            raise InvalidToken() from error


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def validate_refresh(self, value):
        """Retourne le token décodé, à condition qu'il appartienne à l'utilisateur connecté."""
        try:
            token = RefreshToken(value)
        except TokenError as error:
            raise serializers.ValidationError('Token invalide ou expiré.') from error
        if token.get(jwt_settings.USER_ID_CLAIM) != str(self.context['request'].user.pk):
            raise serializers.ValidationError('Token invalide ou expiré.')
        return token
