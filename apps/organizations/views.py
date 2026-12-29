from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, permissions, status
from rest_framework.response import Response

from . import services
from .models import Invitation, Membership, Organization
from .permissions import IsOrgAdmin, IsOrgStaff
from .serializers import (
    AcceptInvitationSerializer,
    CreateOrganizationSerializer,
    InvitationSerializer,
    InviteSerializer,
    MembershipSerializer,
    OrganizationSerializer,
)


class OrganizationScopedMixin:
    """Charge dans `self.organization` l'organisation de l'URL et y vérifie les permissions.

    Toute vue située sous /organizations/{slug}/ doit l'utiliser et filtrer ses données
    par `self.organization`. Un non-membre reçoit une 404.
    """

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.organization = get_object_or_404(
            Organization.objects.for_user(request.user), slug=kwargs['slug']
        )
        self.check_object_permissions(request, self.organization)


class OrganizationListCreateView(generics.ListCreateAPIView):
    """Liste les organisations de l'utilisateur connecté, ou en crée une."""

    queryset = Organization.objects.none()  # pour la documentation OpenAPI
    search_fields = ('name', 'slug')
    ordering_fields = ('name', 'created_at')

    def get_queryset(self):
        return Organization.objects.for_user(self.request.user)

    def get_serializer_class(self):
        return CreateOrganizationSerializer if self.request.method == 'POST' else OrganizationSerializer

    @extend_schema(responses={201: OrganizationSerializer})
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = services.create_organization(owner=request.user, **serializer.validated_data)
        # Relue via get_queryset pour inclure le rôle du créateur.
        data = OrganizationSerializer(self.get_queryset().get(pk=organization.pk)).data
        return Response(data, status=status.HTTP_201_CREATED)


class OrganizationDetailView(generics.RetrieveUpdateAPIView):
    """Affiche une organisation à ses membres. Seuls ses admins peuvent la modifier."""

    queryset = Organization.objects.none()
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


class MemberListView(OrganizationScopedMixin, generics.ListAPIView):
    """Liste les membres de l'organisation."""

    permission_classes = (permissions.IsAuthenticated, IsOrgStaff)
    queryset = Membership.objects.none()
    serializer_class = MembershipSerializer
    filterset_fields = ('role',)
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    ordering_fields = ('joined_at', 'role')

    def get_queryset(self):
        return self.organization.memberships.select_related('user').order_by('joined_at', 'pk')


class MemberDetailView(
    OrganizationScopedMixin, mixins.UpdateModelMixin, generics.DestroyAPIView
):
    """Change le rôle d'un membre, ou le retire de l'organisation."""

    queryset = Membership.objects.none()
    permission_classes = (permissions.IsAuthenticated, IsOrgAdmin)
    serializer_class = MembershipSerializer

    def get_queryset(self):
        return Membership.objects.filter(organization=self.organization).select_related(
            'user', 'organization'
        )

    def patch(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        role = serializer.validated_data.get('role', serializer.instance.role)
        services.change_role(
            membership=serializer.instance, role=role, changed_by=self.request.user
        )

    def perform_destroy(self, instance):
        services.remove_member(membership=instance, removed_by=self.request.user)


class InviteView(OrganizationScopedMixin, generics.GenericAPIView):
    """Envoie une invitation par email."""

    permission_classes = (permissions.IsAuthenticated, IsOrgAdmin)
    serializer_class = InviteSerializer

    @extend_schema(responses={201: InvitationSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = services.invite_member(
            organization=self.organization, invited_by=request.user, **serializer.validated_data
        )
        return Response(InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)


class InvitationListView(OrganizationScopedMixin, generics.ListAPIView):
    """Liste les invitations en attente, y compris celles qui ont expiré."""

    queryset = Invitation.objects.none()
    permission_classes = (permissions.IsAuthenticated, IsOrgAdmin)
    serializer_class = InvitationSerializer

    def get_queryset(self):
        return self.organization.invitations.order_by('-created_at', 'pk')


class InvitationDetailView(OrganizationScopedMixin, generics.DestroyAPIView):
    """Annule une invitation en attente."""

    queryset = Invitation.objects.none()
    permission_classes = (permissions.IsAuthenticated, IsOrgAdmin)
    serializer_class = InvitationSerializer

    def get_queryset(self):
        return self.organization.invitations.select_related('organization')


class AcceptInvitationView(generics.GenericAPIView):
    """Fait entrer l'utilisateur connecté dans l'organisation qui l'a invité."""

    serializer_class = AcceptInvitationSerializer

    @extend_schema(responses=OrganizationSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = services.accept_invitation(
            token=serializer.validated_data['token'], user=request.user
        )
        # Relue via for_user pour inclure le rôle obtenu.
        organization = Organization.objects.for_user(request.user).get(pk=organization.pk)
        return Response(OrganizationSerializer(organization).data)
