from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenRefreshView

from . import services
from .serializers import (
    ChangePasswordSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    ProfileSerializer,
    RefreshSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    TokenPairSerializer,
    UserSerializer,
)


class RegisterView(generics.GenericAPIView):
    """Crée un compte et retourne l'utilisateur avec ses tokens."""

    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    serializer_class = RegisterSerializer

    @extend_schema(responses={201: RegisterResponseSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, refresh = services.register(**serializer.validated_data)
        return Response(
            {
                'user': UserSerializer(user).data,
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class RefreshView(TokenRefreshView):
    """Renouvelle les tokens. Le refresh token reçu ne peut plus servir ensuite."""

    serializer_class = RefreshSerializer
    # Une limite à part : une équipe entière peut partager la même adresse IP.
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'refresh'


class LogoutView(generics.GenericAPIView):
    """Invalide le refresh token. L'access token reste valable jusqu'à son expiration."""

    serializer_class = LogoutSerializer

    @extend_schema(responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.validated_data['refresh'].blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(generics.GenericAPIView):
    """Change le mot de passe, ferme les autres sessions et retourne de nouveaux tokens."""

    serializer_class = ChangePasswordSerializer

    @extend_schema(responses=TokenPairSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh = services.change_password(
            user=request.user, new_password=serializer.validated_data['new_password']
        )
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


class PasswordResetView(generics.GenericAPIView):
    """Envoie un lien de réinitialisation. La réponse est la même si l'email est inconnu."""

    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'password_reset'
    serializer_class = PasswordResetSerializer

    @extend_schema(responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.send_password_reset(**serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(generics.GenericAPIView):
    """Choisit un nouveau mot de passe avec le lien reçu par email."""

    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    serializer_class = PasswordResetConfirmSerializer

    @extend_schema(responses={204: None})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.reset_password(**serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    """Affiche ou modifie le profil de l'utilisateur connecté."""

    serializer_class = ProfileSerializer
    http_method_names = ('get', 'patch', 'head', 'options')

    def get_object(self):
        return self.request.user
