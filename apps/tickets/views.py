from django.db.models import Case, IntegerField, Value, When
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions, status
from rest_framework.response import Response

from apps.organizations.permissions import IsOrgAdmin, IsOrgStaff
from apps.organizations.views import OrganizationScopedMixin

from . import services
from .filters import TicketFilter
from .models import Ticket
from .permissions import CanEditTicket
from .serializers import AssignSerializer, ChangeStatusSerializer, TicketSerializer


class TicketScopedMixin(OrganizationScopedMixin):
    """Limite la vue aux tickets de l'organisation que l'utilisateur a le droit de voir."""

    lookup_field = 'number'

    def get_queryset(self):
        return (
            Ticket.objects.filter(organization=self.organization)
            .visible_to(self.request.user, self.organization.role)
            .select_related('organization', 'created_by', 'assigned_to')
        )


class TicketListCreateView(TicketScopedMixin, generics.ListCreateAPIView):
    """Liste les tickets visibles, ou en crée un."""

    serializer_class = TicketSerializer
    filter_backends = (DjangoFilterBackend, filters.SearchFilter)
    filterset_class = TicketFilter
    search_fields = ('subject', 'description')

    def get_queryset(self):
        # Triée comme du texte, la priorité donnerait HIGH, LOW, MEDIUM, URGENT.
        rank = Case(
            *(When(priority=value, then=Value(i)) for i, value in enumerate(Ticket.Priority.values)),
            output_field=IntegerField(),
        )
        return super().get_queryset().annotate(priority_rank=rank).order_by('-created_at', '-number')

    def perform_create(self, serializer):
        serializer.instance = services.create_ticket(
            organization=self.organization, created_by=self.request.user, **serializer.validated_data
        )


class TicketDetailView(TicketScopedMixin, generics.RetrieveUpdateDestroyAPIView):
    """Affiche, modifie ou supprime un ticket."""

    serializer_class = TicketSerializer
    http_method_names = ('get', 'patch', 'delete', 'head', 'options')

    def get_permissions(self):
        extra = {'PATCH': [CanEditTicket()], 'DELETE': [IsOrgAdmin()]}
        return [permissions.IsAuthenticated(), *extra.get(self.request.method, [])]

    def perform_update(self, serializer):
        serializer.instance = services.update_ticket(
            ticket=serializer.instance, changed_by=self.request.user, **serializer.validated_data
        )

    def perform_destroy(self, instance):
        services.delete_ticket(ticket=instance)


class TicketStatusView(TicketScopedMixin, generics.GenericAPIView):
    """Change le statut. Le workflow décide de qui peut faire quelle transition."""

    serializer_class = ChangeStatusSerializer

    def patch(self, request, *args, **kwargs):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.change_status(
            ticket=ticket, new_status=serializer.validated_data['status'], changed_by=request.user
        )
        return Response(TicketSerializer(ticket).data, status=status.HTTP_200_OK)


class TicketAssignView(TicketScopedMixin, generics.GenericAPIView):
    """Assigne le ticket à un agent ou admin, ou le désassigne avec `agent_id: null`."""

    permission_classes = (permissions.IsAuthenticated, IsOrgStaff)
    serializer_class = AssignSerializer

    def patch(self, request, *args, **kwargs):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.assign_ticket(
            ticket=ticket, agent_id=serializer.validated_data['agent_id'], changed_by=request.user
        )
        return Response(TicketSerializer(ticket).data)
