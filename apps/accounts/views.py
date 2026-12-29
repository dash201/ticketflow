from rest_framework import generics, permissions, status
from rest_framework.response import Response

from . import services
from .serializers import (
    ChangePasswordSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserSerializer,
)


class RegisterView(generics.GenericAPIView):
    """Crée un compte et retourne l'utilisateur avec ses tokens."""

    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    serializer_class = RegisterSerializer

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


class LogoutView(generics.GenericAPIView):
    """Invalide le refresh token. L'access token reste valable jusqu'à son expiration."""

    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.validated_data['refresh'].blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(generics.GenericAPIView):
    """Change le mot de passe, ferme les autres sessions et retourne de nouveaux tokens."""

    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh = services.change_password(
            user=request.user, new_password=serializer.validated_data['new_password']
        )
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


class MeView(generics.RetrieveUpdateAPIView):
    """Affiche ou modifie le profil de l'utilisateur connecté."""

    serializer_class = UserSerializer
    http_method_names = ('get', 'patch', 'head', 'options')

    def get_object(self):
        return self.request.user
