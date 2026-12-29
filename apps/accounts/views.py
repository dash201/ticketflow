from rest_framework import generics, permissions, status
from rest_framework.response import Response

from . import services
from .serializers import LogoutSerializer, RegisterSerializer, UserSerializer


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


class MeView(generics.RetrieveAPIView):
    """Retourne le profil de l'utilisateur connecté."""

    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
