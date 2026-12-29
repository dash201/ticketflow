from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'first_name', 'last_name')
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    # Déclaré ici car l'unicité doit être vérifiée après la mise en minuscules.
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ('email', 'password', 'first_name', 'last_name')

    def validate_email(self, value):
        email = User.objects.normalize_email(value)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError('Un compte existe déjà avec cet email.')
        return email

    def validate(self, attrs):
        # L'utilisateur non enregistré sert à refuser un mot de passe proche de l'email ou du nom.
        password = attrs['password']
        user = User(**{key: value for key, value in attrs.items() if key != 'password'})
        try:
            validate_password(password, user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({'password': error.messages}) from error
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
