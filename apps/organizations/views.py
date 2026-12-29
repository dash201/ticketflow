from rest_framework import generics, permissions, status
from rest_framework.response import Response

from . import services
from .models import Organization
from .permissions import IsOrgAdmin
from .serializers import CreateOrganizationSerializer, OrganizationSerializer


class OrganizationListCreateView(generics.ListCreateAPIView):
    """Liste les organisations de l'utilisateur connecté, ou en crée une."""

    search_fields = ('name', 'slug')
    ordering_fields = ('name', 'created_at')

    def get_queryset(self):
        return Organization.objects.for_user(self.request.user)

    def get_serializer_class(self):
        return CreateOrganizationSerializer if self.request.method == 'POST' else OrganizationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = services.create_organization(owner=request.user, **serializer.validated_data)
        # Relue via get_queryset pour inclure le rôle du créateur.
        data = OrganizationSerializer(self.get_queryset().get(pk=organization.pk)).data
        return Response(data, status=status.HTTP_201_CREATED)


class OrganizationDetailView(generics.RetrieveUpdateAPIView):
    """Affiche une organisation à ses membres. Seuls ses admins peuvent la modifier."""

    serializer_class = OrganizationSerializer
    http_method_names = ('get', 'patch', 'head', 'options')
    lookup_field = 'slug'

    def get_queryset(self):
        # Un non-membre reçoit une 404 : l'existence de l'organisation reste cachée.
        return Organization.objects.for_user(self.request.user)

    def get_permissions(self):
        if self.request.method == 'PATCH':
            return [permissions.IsAuthenticated(), IsOrgAdmin()]
        return super().get_permissions()
